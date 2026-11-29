"""Preregistered long/cash transfer. Reuse frozen market paths before account admission."""
from collections import defaultdict
from datetime import datetime, timezone
from functools import lru_cache
import gzip
import json
import sys
from pathlib import Path

from .gold_accounts import active, ARMS, calendar_for, DAY, FEES, path_groups
from .gold_data import CACHE, PUBLIC as PARENT, save, sha

PUBLIC=PARENT.parent/'GOLD-DIREZIONI'
ROOT=Path(__file__).resolve().parents[2]
PRIVATE=CACHE/'long-only'
VENUES=('HistData','Exness','HistData-EU')


def load(path):
    return json.loads(gzip.decompress(path.read_bytes()))


@lru_cache(maxsize=8)
def paths(venue,cost,rule):
    groups=path_groups(venue,cost)
    original=groups[rule]
    long_key=rule+' buy only'
    # The wallet accepts an arbitrary named path group. Preserve its original groups.
    groups[long_key]={day:[r for r in rows if r[2]>0] for day,rows in original.items()}
    return {(int(r[1]),int(r[4])):r for rows in original.values() for r in rows}


def attribution(cal,log,lookup,cost):
    by_date={row[0]:row for row in cal}
    out={}
    slip,fee,rate=FEES[cost]
    for regime in ('bull','bear','sideways','unknown'):
        count=sum(day[8]==regime for day in cal)
        out[regime]=dict(calendar_days=count,long_entries=0,short_entries=0,
                         buy_oz=0,sell_oz=0,holding_seconds=0.,ounce_hours=0.,notional_usd_hours=0.,
                         fees=0.,slippage=0.,spread=0.,financing=0.)
    for decision,entry,exit,side,qty,px_in,px_out,reason,pnl,cash in log:
        row=lookup[(decision,entry)]
        first=entry//DAY;last=exit//DAY
        entry_group=out[by_date[first][8]]
        entry_group['long_entries' if side==1 else 'short_entries']+=1
        for day,order_side,halfspread in ((first,side,row[10]),(last,-side,row[11])):
            group=out[by_date[day][8]]
            group['buy_oz' if order_side>0 else 'sell_oz']+=qty
            group['fees']+=qty*fee;group['slippage']+=qty*slip;group['spread']+=qty*halfspread
        for day in range(first,last+1):
            item=by_date[day];group=out[item[8]]
            time_ms=min(exit,(day+1)*DAY)-max(entry,day*DAY)
            group['holding_seconds']+=time_ms/1000
            group['ounce_hours']+=qty*time_ms/3600000
            group['notional_usd_hours']+=qty*px_in*time_ms/3600000
            # Funding has priority over an entry and comes after settling exits at equal timestamps.
            _,_,_,_,_,roll,mult,mark,*_=item
            if entry<roll<exit and mult and mark:
                group['financing']+=qty*rate*mult*mark/365
    for g in out.values():
        days=g['calendar_days']
        g['fraction_of_regime_time_held']=g['holding_seconds']/(86400*days) if days else None
        g['calendar_mean_notional_usd']=g['notional_usd_hours']/(24*days) if days else None
    return out


def check(a,split):
    assert a['open_oz']==0
    for key in ('fees','spread','slippage','financing'):
        diff=abs(sum(row[key] for row in split.values())-a[key])
        if diff>1e-5:raise ValueError((a['id'],key,diff))
    if sum(r['long_entries']+r['short_entries'] for r in split.values())!=a['closed']:
        raise ValueError('Missing trade')
    return sum(r['buy_oz']+r['sell_oz'] for r in split.values())


def run(venue):
    PRIVATE.mkdir(exist_ok=True,mode=0o700)
    plan=json.loads((PUBLIC/'protocollo.json').read_bytes())
    if any(sha(ROOT/f)!=wanted for f,wanted in plan['inputs'].items()):
        raise ValueError('Frozen parent input hash changed')
    rows=load(PARENT/'accounts.json.gz');archived=load(PARENT/'curves.json.gz')
    parent_book=load(PARENT/f'ledgers-{venue}.json.gz')
    new=[];curve={};both={};log_hash={}
    for parent in rows:
        if parent['venue']!=venue or parent['is_passive']:continue
        capital,flow,tariff=(parent[x] for x in ('initial','monthly','cost'))
        rule=parent['rule'].split()[0];window=parent['period']
        cal=calendar_for(venue,parent['start'],parent['end'])
        lookup=paths(venue,tariff,rule)
        # A cache may have been evicted by an instrument/cost transition.
        groups=path_groups(venue,tariff)
        if rule+' buy only' not in groups:
            groups[rule+' buy only']={d:[r for r in v if r[2]>0] for d,v in groups[rule].items()}
        a,nav,units,log=active(venue,cal,capital,flow,tariff,rule+' buy only')
        label='G07L-'+':'.join(map(str,(venue,window,rule,capital,flow,tariff)))
        row={k:parent[k] for k in ('asset','timeframe','product','venue','start','end','initial','monthly','cost','cap','period','clock','independent_price_source','own_final','own_cagr','fee_currency','lot_step_oz')}
        row.update(a,id=label,rule=rule+' long/cash',is_passive=False,
                   parent=parent['rule'],parent_id=parent['id'],parent_cagr=parent['cagr'],
                   excess_parent_pp=100*(a['cagr']-parent['cagr']),excess_own_pp=100*(a['cagr']-parent['own_cagr']))
        file=PRIVATE/(label+'.json.gz');save(file,log)
        log_hash[label]={'sha256':sha(file),'roundtrips':len(log)}
        parent_path=CACHE/'ledgers'/(parent['id']+'.json.gz')
        if sha(parent_path)!=parent_book[parent['id']]['sha256']:raise ValueError('Frozen log drift')
        parent_log=load(parent_path)
        split=attribution(cal,log,lookup,tariff)
        row['turnover_oz']=check(row,split)
        parent_split=attribution(cal,parent_log,lookup,tariff)
        check(parent,parent_split)
        for r,g in split.items():row['regimes'][r].update(g)
        # Distinguish the real chronological result from merely deleting short P&L.
        naive=sum(r[8] for r in parent_log if r[3]>0)
        row['parent_accepted_longs']=sum(r[3]>0 for r in parent_log)
        row['parent_accepted_shorts']=sum(r[3]<0 for r in parent_log)
        row['parent_long_trades_net_at_old_quantities_usd']=naive
        row['resize_and_admissions_delta_usd']=row['realized_net']-naive
        both[parent['id']]=parent_split
        new.append(row)
        if parent['id'] in archived:
            orig=archived[parent['id']]
            curve[label]=dict(dates=orig['dates'],nav=nav.tolist(),own_nav=orig['own_nav'],eligible=orig['eligible'])
    for name,data in [('accounts',new),('curves',curve),('parent-regimes',both),('ledgers',log_hash)]:
        save(PRIVATE/(name+'-'+venue+'.json.gz'),data)
    print(venue,len(new),len(curve),flush=True)


def combine():
    for name in ('accounts','curves','parent-regimes','ledgers'):
        data=[] if name=='accounts' else {}
        for v in VENUES:
            part=load(PRIVATE/(name+'-'+v+'.json.gz'))
            if isinstance(data,list):data.extend(part)
            else:data.update(part)
        if len(data)!=(32 if name=='curves' else 512):raise ValueError(name)
        save(PUBLIC/(name+'.json.gz'),data)


if __name__=='__main__':
    if sys.argv[1]=='combine':combine()
    else:run(sys.argv[1])
