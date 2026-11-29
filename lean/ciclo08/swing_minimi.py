"""Isolation of venue order minima from conservative slicing, with common inference blocks."""
import argparse, ctypes
from datetime import date,datetime,timezone
from pathlib import Path
import numpy as np
from lean.ciclo08.swing_plan import OUT,HERE,sha
from lean.ciclo08.swing_rules import target,features,RULES
from lean.ciclo08.swing_run import read,summarize_book,gold_replay
from lean.ciclo08.swing_export import save
from lean.ciclo08.swing_second import weights as relative
from lean.ciclo08.swing_trace import trace_kernel,crypto_replay,STORAGE
from lean.ciclo07.swing_books import EPOCH,DAY,equity_data
from lean.ciclo07.swing_data import minute,bars_from_minute,CACHE
from lean.ciclo07.swing_run import regimes,stamps

TAG='SWING08-VENUE'


def freeze():
    p=OUT/'minimi-protocollo.json'
    if p.exists():raise FileExistsError(p)
    path=CACHE/'assetpairs.json';data=read(path)['result']
    limits={a:float(data[k]['ordermin']) for a,k in [('BTC','XXBTZUSD'),('ETH','XETHZUSD')]}
    if not all(int(line['lot_decimals'])==8 and float(line['costmin'])==.5 for line in data.values()):raise ValueError('Product drift')
    save(p,dict(created=datetime.now(timezone.utc).isoformat(),sha=sha(HERE/'swing_minimi.py'),market_data=sha(path),limits=limits,
        parent=sha(OUT/'accounts.json.gz'),relative_parent=sha(OUT/'lotto-B-accounts.json.gz'),origin='https://api.kraken.com/0/public/AssetPairs?pair=XBTUSD,ETHUSD',
        change='Modello di esecuzione: unico cambio, minimo per child market order da 0,001 BTC/0,01 ETH ai valori attuali AssetPairs. Limiti storici non acquisiti. Parametri, rischio, segnali, esecuzione, tariffa e capitale identici. Soglie basate su precedente volume; altre agevolazioni di conto non comprese.',
        scope='Tutti i conti inclusi nei lotti A/B crypto, con benchmark allo stesso minimo; nessuna nuova strategia. ETC invariato. Ricalcolo parallelo al minimo conservativo, confrontato contro ciascun conto congelato.',
        blocks='Finestra UTC di 14 giorni da 1970-01-01, con conteggio calendario ed eleggibili, somma diff(NAV)/initial (net economic P&L), somma diff(NAV)/NAV precedente (simple returns) e somma log(NAV/NAV precedente) per entrambi i conti.'))


def official_replay(asset,m,b,g,w,lo,hi,initial,cost,cap,rates,limits,minqty):
    ds=(lo-EPOCH).days;de=(hi-EPOCH).days+1;n=de-ds
    a,z=np.searchsorted(b[:,0],[ds*DAY,de*DAY]);d=np.zeros((n,14));t=np.zeros(12)
    pnl=np.zeros(z-a+1);dates=np.zeros((z-a+1,2));vol=np.zeros(len(rates));stress=cost=='stress'
    rc=trace_kernel()(m,b,g,w,np.zeros(n),int(a),int(z),ds,n,initial,minqty,cap,0.,.0025 if stress else .001,stress,
                      d,t,pnl,limits,rates,len(rates),vol,dates)
    if rc:raise ValueError(('Venue book',rc))
    count=int(t[0])
    info=dict(min_child_quantity=minqty,min_quote_usd=.50,tier_basis='rolling spot volume',
         max_actual_volume_participation=t[5],canceled_targets=int(t[6]),clipped_minutes=int(t[3]),
         missed_minimum_child_minutes=int(t[4]),target_transitions=int(t[7]),pending_at_end=bool(t[8]),
         turnover=t[9],max_prior_volume_30d=t[10],highest_tier=int(t[11])+1,effective_fee_bp=d[-1,7]*10000/t[9] if t[9] else None,
         fx_cost=0.,financing=0.,fees=d[-1,7],spread=d[-1,8],slippage=d[-1,9])
    return d,pnl[:count],dates[:count],info


def grouped(nav,pac,start,initial,mask):
    days=np.arange(start,start+len(nav))
    band=days//14
    cut=np.r_[0,np.flatnonzero(np.diff(band))+1]
    columns=[band[cut],np.diff(np.r_[cut,len(days)]),np.add.reduceat(mask.astype(int),cut)]
    for v in [nav,pac]:
        previous=np.r_[initial,v[:-1]]
        for observations in [(v-previous)/initial,(v-previous)/previous,np.log(v/previous)]:
            columns.append(np.add.reduceat(observations,cut))
    return np.column_stack(columns).round(12).tolist()


def run(asset):
    cfg=read(OUT/'minimi-protocollo.json');p=read(OUT/'prereg.json')
    if cfg['sha']!=sha(HERE/'swing_minimi.py') or cfg['market_data']!=sha(CACHE/'assetpairs.json'):raise ValueError('Stale minimum')
    raw=sum([read(OUT/n) for n in ('accounts.json.gz','lotto-B-accounts.json.gz')],[]);old={r['id']:r for r in raw}
    alt=asset!='GOLD_ETC'
    if alt:
        m=minute(asset);daily=bars_from_minute(m,DAY)[0]
        peer=bars_from_minute(minute('ETH' if asset=='BTC' else 'BTC'),DAY)[0]
    else:daily=equity_data(asset)[0]
    thresholds=np.asarray(p['tariff']['thresholds']);rates=np.asarray(p['tariff']['taker'])
    rows=[];curves={};ledger={};blocks={};maxgap=0.
    for tf in p['markets'][asset]:
        if alt:
            b,idx=bars_from_minute(m,DAY if tf=='D1' else DAY//6);g=np.r_[idx,len(m)].astype('int64')
        else:b=daily
        ft=features(b,tf)
        for j,(l,h) in enumerate(p['periods']):
            lo,hi=map(date.fromisoformat,(l,h));dates=stamps(lo,hi);names=list(map(str,dates))
            first=(lo-EPOCH).days;end=((hi-EPOCH).days+1)*DAY;eligible=np.isin(np.arange(first,end//DAY),np.unique(b[:,0]//DAY))
            reg=regimes(daily,dates);targets={r:target(b,tf,r,first*DAY,end,ft) for r in RULES}
            if alt and tf=='D1':targets['REL21CLOCK7']=relative(b,peer,first*DAY,end)
            for initial in p['initial']:
                for cost in p['costs']:
                    caps=[.0025] if alt else [None]
                    if alt and initial==10000 and not j and cost=='base':caps+=[.001,.01]
                    for cap in caps:
                        old_paths={};new_paths={};new_rows={}
                        for rule,w in targets.items():
                            prev='|'.join(map(str,('SWING08',asset,tf,rule,l,h,initial,cost,cap)))
                            if prev not in old:continue
                            ref=old[prev]
                            if alt:
                                dd,_,_,_=crypto_replay(asset,m,b,g,w,lo,hi,initial,cost,cap,rates,thresholds,False)
                                d,pnl,ts,extra=official_replay(asset,m,b,g,w,lo,hi,initial,cost,cap,rates,thresholds,cfg['limits'][asset])
                            else:dd,_,_,_=gold_replay(b,w,lo,hi,initial,cost)
                            gap=abs(dd[-1,0]-ref['final']);maxgap=max(maxgap,gap)
                            if gap>1e-6:raise ValueError('Prior account drift')
                            old_paths[rule]=dd[:,0].copy()
                            if not alt:continue
                            r,tr=summarize_book(rule,asset,tf,dates,b,d,pnl,ts,extra,initial,cost,cap,reg,eligible)
                            r.update(id=prev.replace('SWING08|',TAG+'|',1),conservative_id=prev,conservative_final=ref['final'],cash_final=initial)
                            new_paths[rule]=d[:,0].copy();new_rows[rule]=r;ledger[r['id']]=tr
                        for rule,values in old_paths.items():
                            prev='|'.join(map(str,('SWING08',asset,tf,rule,l,h,initial,cost,cap)))
                            blocks[prev]=grouped(values,old_paths['PAC'],first,initial,eligible)
                        for rule,r in new_rows.items():
                            pac=new_rows['PAC']
                            r.update(own_id=pac['id'],own_final=pac['final'],own_cagr=pac['cagr'])
                            previous=old[r['conservative_id']]
                            if 'parent' in previous:
                                par=old[previous['parent']]['rule']
                                r.update(parent=new_rows[par]['id'],parent_final=new_rows[par]['final'])
                            r['excess_annual']={y:v-pac['annual'][y] for y,v in r['annual'].items()}
                            full=[y for y in r['annual'] if date(int(y),1,1)>=lo and date(int(y),12,31)<=hi]
                            r['years_won']=sum(r['excess_annual'][y]>1e-10 for y in full);r['years_lost']=sum(r['excess_annual'][y]< -1e-10 for y in full)
                            rows.append(r);blocks[r['id']]=grouped(new_paths[rule],new_paths['PAC'],first,initial,eligible)
                            if j==0:
                                curves[r['id']]=dict(dates=names,eligible=eligible.tolist(),nav=new_paths[rule].round(8).tolist(),own_nav=new_paths['PAC'].round(8).tolist())
    for nm,obj in [('accounts',rows),('curves',curves),('cicli',ledger),('blocchi',blocks)]:save(STORAGE/f'min-{asset}-{nm}.json.gz',obj)
    print('Minimum verification',asset,len(rows),len(blocks),'max reference gap',maxgap,flush=True)


def join():
    labels=['block_14d_since_unix_epoch','calendar_days','eligible_days','sum_pnl_over_initial','sum_daily_simple','sum_daily_log',
            'own_sum_pnl_over_initial','own_sum_daily_simple','own_sum_daily_log']
    for fn in ('accounts','curves','cicli','blocchi'):
        x=[] if fn=='accounts' else {}
        for asset in ('BTC','ETH','GOLD_ETC'):
            p=read(STORAGE/f'min-{asset}-{fn}.json.gz')
            if isinstance(x,list):x.extend(p)
            else:x.update(p)
        save(OUT/('blocchi14.json.gz' if fn=='blocchi' else f'minimi-{fn}.json.gz'),dict(columns=labels,rows=x) if fn=='blocchi' else x)
    save(OUT/'minimi-ricevuta.json',dict(completed=datetime.now(timezone.utc).isoformat(),freeze=sha(OUT/'minimi-protocollo.json'),
        files={p.name:sha(p) for p in list(OUT.glob('minimi-*.gz'))+[OUT/'blocchi14.json.gz']}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','join','BTC','ETH','GOLD_ETC'])
    a=p.parse_args().action
    if a=='freeze':freeze()
    elif a=='join':join()
    else:run(a)
