"""Diagnostica dei feed GOLD. I dati di quotazione restano solo nel deposito locale."""
import argparse
from calendar import monthrange
from collections import Counter, defaultdict
from datetime import UTC, date, datetime
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import urllib.request
import zipfile

import numpy as np

from .astra_controls import FrozenStudy
from .funding_check import ROOT, digest
from .run_job import json_bytes
from .signals import D,H,daily_view
from .astra_wave import _daily_orders

START, END = '2023-01-01','2024-12-31'
FIELDS = ['time','first_tick_utc','last_tick_utc','ticks',*[s+'_'+c for s in ('bid','ask') for c in ('open','high','low','close')]]
CACHE=ROOT.parent/'exness-xauusd'
MONTHS = [(2022,12)]+[(y,m) for y in (2023,2024) for m in range(1,13)]


def dump(path,obj):
    path.write_text(json.dumps(json.loads(json_bytes(obj)),ensure_ascii=False,indent=2,allow_nan=False)+'\n')


def read(path):
    return json.loads(path.read_text())


def build_feed(cache):
    raw, aggregate = cache/'raw',cache/'hourly'
    for folder in (raw,aggregate):
        folder.mkdir(parents=True,exist_ok=True)
    reducer = Path(__file__).with_name('exness_hourly.cpp')
    rows=[]
    sources=[]
    with tempfile.TemporaryDirectory() as tmp:
        executable=Path(tmp)/'reduce'
        subprocess.run(['g++','-std=c++17','-O2',str(reducer),'-o',str(executable)],check=True)
        for year,month in MONTHS:
            ym=f'{year}-{month:02d}'
            base=f'Exness_XAUUSD_{year}_{month:02d}'
            url=f'https://ticks.ex2archive.com/ticks/XAUUSD/{year}/{month:02d}/{base}.zip'
            archive=raw/(base+'.zip')
            if not archive.is_file():
                with urllib.request.urlopen(url,timeout=60) as response, tempfile.NamedTemporaryFile(dir=raw,delete=False) as output:
                    shutil.copyfileobj(response,output)
                Path(output.name).replace(archive)
            checksum=digest(archive)
            hourly=aggregate/(ym+'-'+checksum[:16]+'-'+digest(reducer)[:16]+'.csv')
            if not hourly.exists():
                with zipfile.ZipFile(archive) as z:
                    if z.namelist()!=[base+'.csv']:
                        raise ValueError('Unexpected archive contents '+ym)
                with subprocess.Popen(['unzip','-p',str(archive),base+'.csv'],stdout=subprocess.PIPE) as inp, tempfile.NamedTemporaryFile(dir=aggregate,delete=False) as out:
                    subprocess.run([str(executable),ym,str(int(datetime(year,month,1,tzinfo=UTC).timestamp())),str(monthrange(year,month)[1])],
                                   stdin=inp.stdout,stdout=out,check=True)
                    if inp.wait()!=0:raise IOError('Archive CRC failed '+ym)
                Path(out.name).replace(hourly)
            buf=np.loadtxt(hourly,delimiter=',',ndmin=2)
            sources.append(dict(month=ym,url=url,zip_sha256=checksum,hourly_sha256=digest(hourly),hours=len(buf),ticks=int(sum(buf[:,3]))))
            rows.append(buf)
    matrix=np.concatenate(rows)
    if np.any(np.diff(matrix[:,0])<=0):raise ValueError('Overlapping or unordered archive hours')
    bars={k:(matrix[:,i]/1000 if i in (1,2) else matrix[:,i].astype('int64') if i in (0,3) else matrix[:,i]) for i,k in enumerate(FIELDS)}
    return bars,sources


def epoch(day):
    return int(datetime.fromisoformat(day).replace(tzinfo=UTC).timestamp())


def year_of(timestamp):
    return str(datetime.fromtimestamp(int(timestamp),UTC).year)


def distribution(values):
    v=np.asarray(values,dtype=float)
    if not len(v):
        return dict(n=0,median=None,p95=None,max=None,mean=None)
    return dict(n=len(v),median=np.median(v),p95=np.quantile(v,.95),max=np.max(v),mean=np.mean(v))


def order_trace(plan,orders,engine):
    assigned={}
    years=defaultdict(Counter)
    lag=defaultdict(list)
    for key,sig in sorted(orders.items()):
        if not plan.start*D<=key<(plan.end+1)*D: continue
        y=year_of(key)
        years[y]['submitted']+=1
        d=sig['decision_time']
        i=max(int(np.searchsorted(plan.hours,key)),int(np.searchsorted(plan.first_ticks,d,'right')))
        if i>=len(plan.hours): years[y]['no_opportunity']+=1; continue
        if plan.first_ticks[i]>sig.get('valid_until',np.inf):
            years[y]['expired']+=1
            if i and plan.hours[i-1]==key and plan.first_ticks[i-1]==d:
                years[y]['expired_after_exact_clock_tick']+=1
            continue
        if i in assigned:
            previous=assigned[i]
            years[year_of(previous[0])]['overwritten']+=1
        assigned[i]=(key,sig)
    expected,rejected=engine._assign_orders(plan,orders)
    rebuilt={i:(float(s['decision_time']),float(s['target']),s.get('style','target'),s.get('stop_distance')) for i,(_,s) in assigned.items()}
    if rebuilt!=expected:raise ValueError('Calendario diverso dal motore')
    for i,(key,s) in assigned.items():
        y=year_of(key)
        years[y]['assigned']+=1
        if key%D==17*H:lag[y].append(plan.first_ticks[i]-key)
    totals=Counter()
    for y,counts in years.items():
        for name in ('submitted','assigned','expired','no_opportunity','overwritten','suppressed_quality_after_submission','other','expired_after_exact_clock_tick'):
            counts.setdefault(name,0)
        if counts['submitted']!=sum(counts[k] for k in ('assigned','expired','no_opportunity','overwritten')):raise ValueError('Unreconciled requests')
        totals.update(counts)
    if rejected!=totals['submitted']-totals['assigned']:raise ValueError('Unreconciled rejects')
    result=dict(total=totals,years=years,exit_slot_lag_seconds={y:distribution(v) for y,v in lag.items()},rejected_by_engine=rejected)
    return result,assigned


def quality_clock(bars,low,high,threshold):
    t=bars['time']; o=(bars['bid_open']+bars['ask_open'])/2; c=(bars['bid_close']+bars['ask_close'])/2
    years=defaultdict(Counter)
    for dn in range(epoch(low)//D,epoch(high)//D+1):
        if (dn+3)%7>=5: continue
        day=dn*D; y=year_of(day);a,b=np.searchsorted(t,[day+8*H,day+14*H]); z=years[y];z['weekday']+=1
        if b-a<6:
            z['morning_missing']+=1
            if b-a==0: z['no_morning_quote']+=1
            continue
        h=t[a:b]
        if np.any(bars['first_tick_utc'][a:b]-h>120) or np.any(h+H-bars['last_tick_utc'][a:b]>120):
            z['edge_stale']+=1;continue
        r=np.log(c[a:b]/o[a:b]);den=r@r
        direction=np.dot(np.sign(r),r*r)/den if den else 0.
        z['below_or_equal_threshold' if abs(direction)<=threshold else 'signal_days']+=1
    return dict(years)


def actual_exit_lag(plan,assigned,trades):
    fills={f['fill_time']:f for f in trades}
    res=defaultdict(list)
    for i,(key,order) in assigned.items():
        if key%D!=17*H:continue
        t=plan.first_ticks[i]
        f=fills.get(t)
        if f and f['position']==0 and f['reason']=='target':
            res[year_of(key)].append(float(t-key))
    return {y:distribution(v) for y,v in res.items()}


def activity_variant(bars,mode,window,threshold):
    t,mid,days,*_=daily_view(bars)
    fresh=(bars['first_tick_utc']-t<=120)&(t+H-bars['last_tick_utc']<=120)
    totals=defaultdict(Counter)
    rv=np.full(len(days),np.nan);jump=rv.copy()
    for j,d in enumerate(days):
        y=year_of(d*D);z=totals[y];z['admitted_days']+=1
        a,b=np.searchsorted(t,[d*D,(d+1)*D])
        i=np.arange(a,b)
        z['observed_hours']+=len(i)
        z['stale_hours']+=np.sum(~fresh[i])
        if mode!='accept_stale':i=i[fresh[i]]
        contiguous=np.diff(t[i])==H
        z['nonadjacent_pairs']+=np.sum(~contiguous)
        if mode=='adjacent_close_returns':
            # Each return ends in i[k]. Its start is the close of the preceding adjacent hour.
            a_idx,b_idx=i[:-1][contiguous],i[1:][contiguous]
            r=np.log(mid[3][b_idx]/mid[3][a_idx])
            pair=np.diff(t[b_idx])==H
        else:
            r=np.log(mid[3][i]/mid[0][i])
            pair=np.ones(max(len(r)-1,0),dtype=bool) if mode=='bridge_holes' else contiguous
        m=pair.sum()
        if len(r)<12 or m<10:
            z['unusable_days']+=1; continue
        rv[j]=r@r
        bv=np.pi/2*len(r)/m*(abs(r[1:]*r[:-1])[pair]).sum()
        jump[j]=max(0,rv[j]-bv) if r.sum()<0 else 0.
    targets=np.full(len(days),np.nan)
    for i in range(window-1,len(days)):
        s=slice(i-window+1,i+1)
        total=rv[s].sum()
        if np.isfinite(total):
            targets[i]=.5 if total>0 and jump[s].sum()/total>threshold else 1.
    return _daily_orders(t,days,targets),dict(totals)


def clipped(orders):
    return {int(k):v for k,v in orders.items() if epoch(START)<=k<epoch('2025-01-01')}


def signal_difference(left,right):
    a,b=set(left),set(right)
    return dict(left=len(a),right=len(b),both=len(a&b),only_left=len(a-b),only_right=len(b-a),
                different_target=sum(left[k]['target']!=right[k]['target'] for k in a&b),
                different_decision_or_expiry=sum((left[k]['decision_time'],left[k].get('valid_until'))!=(right[k]['decision_time'],right[k].get('valid_until')) for k in a&b))


def economics(run,driver):
    s=run['strategy'];p=run['pac']
    keys=('final','drawdown','turnover','exposure','costs','executions','rejections','invalid_nav','contributed')
    def summary(account):return {k:account['summary'][k] for k in keys}
    annual={str(r['year']):dict(active_twr=r['strategy_twr'],pac_twr=r['pac_twr'],excess_pp=r['excess_pp'],
                               active_final=r['strategy']['end_nav'],pac_final=r['pac']['end_nav'],
                               active_fills=r['strategy']['executions'],pac_fills=r['pac']['executions'],complete=r['complete']) for r in run['comparison']['annual']}
    return dict(strategy=summary(s),pac=summary(p),final_excess_usd=run['comparison']['end_delta_usd'],
                annual=annual,max_reconciliation_usd=max(driver.reconcile(v,run['scenario']) for v in (s,p)),
                strategy_trade_sha256=hashlib.sha256(json_bytes(s['trades'])).hexdigest(),
                pac_trade_sha256=hashlib.sha256(json_bytes(p['trades'])).hexdigest())


def grid_comparison(primary,alternate):
    out={}
    for year in (2023,2024):
        sets=[]
        for b in (primary,alternate):
            ix=np.flatnonzero((b['time']>=epoch(f'{year}-01-01'))&(b['time']<epoch(f'{year+1}-01-01')))
            sets.append(ix)
        p,a=sets; common,i,j=np.intersect1d(primary['time'][p],alternate['time'][a],return_indices=True)
        pshared,ashared=p[i],a[j]
        opx=lambda b,idx:(b['bid_open'][idx]+b['ask_open'][idx])/2
        spread=lambda b,idx:b['ask_open'][idx]-b['bid_open'][idx]
        out[str(year)]=dict(hist_hours=len(p),exness_hours=len(a),common=len(common),hist_only=len(p)-len(common),exness_only=len(a)-len(common),
            same_open_bid_ask=np.sum((primary['bid_open'][pshared]==alternate['bid_open'][ashared])&(primary['ask_open'][pshared]==alternate['ask_open'][ashared])),
            same_first_tick_timestamp=np.sum(primary['first_tick_utc'][pshared]==alternate['first_tick_utc'][ashared]),
            hist_minus_exness_mid_open=distribution(opx(primary,pshared)-opx(alternate,ashared)),hist_spread=distribution(spread(primary,pshared)),exness_spread=distribution(spread(alternate,ashared)))
    return out


def remove_missing_2023(bars,reference):
    ts=bars['time']
    keep=(ts<epoch(START))|(ts>=epoch('2024-01-01'))|np.isin(ts,reference['time'])
    return {k:v[keep] for k,v in bars.items()}


def clock_offsets(primary,ex):
    hp,ep=primary['time'],ex['time']
    po=(primary['ask_open']+primary['bid_open'])/2
    eo=(ex['ask_open']+ex['bid_open'])/2
    pr=np.log((primary['ask_close']+primary['bid_close'])/(2*po))
    er=np.log((ex['ask_close']+ex['bid_close'])/(2*eo))
    result={}
    for yr in (2023,2024):
        for m in range(1,13):
            start=epoch(f'{yr}-{m:02}-01')
            stop=start+D*monthrange(yr,m)[1]
            ix=np.flatnonzero((hp>=start)&(hp<stop))
            for lag in (-1,0,1):
                ix=ix[np.isin(hp[ix]+lag*H,ep)]
            key=f'{yr}-{m:02}'
            sample={}
            for lag in (-1,0,1):
                j=np.searchsorted(ep,hp[ix]+lag*H)
                a,b=pr[ix],er[j]
                corrs=[]
                for d in np.unique(hp[ix]//D):
                    w=hp[ix]//D==d
                    if sum(w)>=4 and np.std(a[w])>0 and np.std(b[w])>0: corrs.append(float(np.corrcoef(a[w],b[w])[0,1]))
                sample[str(lag)]=dict(n=len(ix),median_abs_mid_open=float(np.median(abs(po[ix]-eo[j]))),
                                      correlation_H1=float(np.corrcoef(a,b)[0,1]),median_daily_correlation=distribution(corrs)['median'])
            result[key]=sample
    return result


def initial_window(bars):
    from .wave_after_astra import _activity
    t,mid,days,*_=daily_view(bars)
    _,rv,_=_activity(bars,t,mid,days)
    mask=(days>=epoch('2022-12-01')//D)&(days<epoch(START)//D)
    keep=np.flatnonzero(mask)
    if len(keep)<10 or not np.isfinite(rv[keep[-10:]]).all():raise ValueError('Insufficient G114 warmup')
    return dict(admitted_december=len(keep),valid_december=np.isfinite(rv[keep]).sum(),valid_final_10=True)


def run_study(out,cache=CACHE,root=ROOT):
    prereg=read(out/'prereg.json')
    ex,sources=build_feed(cache)
    dump(out/'fonti.json',dict(source='Exness XAUUSD (Pro), orari UTC',reducer_sha256=digest(Path(__file__).with_name('exness_hourly.cpp')),archives=sources))
    study=FrozenStudy(root)
    clocks={}; sensitivity={}; all_econ={};metadata={};gaps={};warmup={};offsets={}
    for item in prereg['aliases']:
        alias=item['alias'];spec,archived,driver,engine,original=study.load(item['job'])
        if item['release']!=spec['freeze']['version']:raise ValueError('Release differente')
        primary=study.bars
        if not metadata:
            metadata=grid_comparison(primary,ex)
            offsets=clock_offsets(primary,ex)
            warmup={k:initial_window(v) for k,v in [('Exness',ex),('HistData',primary)]}
            masked=remove_missing_2023(ex,primary)
        alternate=driver.build_orders(ex,spec['config'])
        cfg=spec['config']; simple=alias.startswith('G124')
        pp=engine.prepare(primary,START,END);pa=engine.prepare(ex,START,END)
        common=clipped(original); second=clipped(alternate)
        match=signal_difference(common,second)
        tfirst=epoch(START)
        match['prior_decisions_in_window']={n:sum(v['decision_time']<tfirst for v in o.values()) for n,o in [('HistData',common),('Exness',second)]}
        alias_econ={}
        if simple:
            threshold=cfg['params']['threshold']
            detail={}
            for name,market,orders,plan,start,end in (
                ('Hist_full',primary,original,study.plan,spec['freeze']['start'],spec['freeze']['end']),
                ('Hist_2023_24',primary,common,pp,START,END),('Hist_to_Exness',None,common,pa,START,END),
                ('Exness_2023_24',ex,second,pa,START,END)):
                trace,mapping=order_trace(plan,orders,engine)
                if market is not None:
                    byyear=quality_clock(market,start,end,threshold)
                    trace['before_request']=byyear
                    for y,z in byyear.items():
                        if z.get('signal_days',0)*2!=trace['years'].get(y,{}).get('submitted',0):
                            raise ArithmeticError('Segnali del calendario non riconciliati '+name+y)
                if name=='Hist_full':
                    for tag,row in archived['scenarios'].items():
                        if row['strategy']['summary']['rejections']!=trace['rejected_by_engine']:raise ArithmeticError('Conteggio rigetti archiviato incoerente')
                        with gzip.open(root/'jobs'/item['job']/(tag+'.json.gz'),'rt') as fh:ledger=json.load(fh)
                        trace.setdefault('exit_fill_lag_seconds',{})[tag]=actual_exit_lag(plan,mapping,ledger['strategy']['trades'])
                detail[name]=trace
            clocks[alias]=detail
        for kind,grid,orders,plan in [('A_Hist_Hist',primary,common,pp),('B_Hist_Exness',ex,common,pa),('C_Exness_Exness',ex,second,pa)]:
            archive={}
            assigned=order_trace(plan,orders,engine)[1] if simple else None
            for scenario in ('base','adverse','neutral'):
                for monthly in (500,0):
                    run=engine.evaluate(grid,orders,START,END,[2023,2024],scenario=scenario,monthly=monthly,plan=plan)
                    tag=f'{scenario}-{monthly}'
                    archive[tag]=economics(run,driver)
                    if assigned is not None:archive[tag]['actual_exit_lag_seconds']=actual_exit_lag(plan,assigned,run['strategy']['trades'])
            alias_econ[kind]=archive
        if simple:
            if not (out/'prereg-lacune-orologio.json').is_file():raise ValueError('Addendum mancante')
            masked_orders=clipped(driver.build_orders(masked,cfg))
            gaps[alias]=dict(requests=signal_difference(second,masked_orders),paths={})
            for name,market,plan in [('D_mask_signal',ex,pa),('E_mask_both',masked,engine.prepare(masked,START,END))]:
                cases={}
                for scenario in ('base','adverse','neutral'):
                    for monthly in (500,0):
                        run=engine.evaluate(market,masked_orders,START,END,[2023,2024],monthly=monthly,scenario=scenario,plan=plan)
                        tag=f'{scenario}-{monthly}'
                        cases[tag]=economics(run,driver)
                        if name=='D_mask_signal' and cases[tag]['pac']!=alias_econ['C_Exness_Exness'][tag]['pac']:
                            raise ArithmeticError('PAC variato a parità di feed')
                gaps[alias]['paths'][name]=cases
        for tag,b in alias_econ['B_Hist_Exness'].items():
            c=alias_econ['C_Exness_Exness'][tag]
            if b['pac']!=c['pac'] or b['pac_trade_sha256']!=c['pac_trade_sha256']:raise ArithmeticError('PAC incoerente B/C')
        all_econ[alias]=dict(signal_comparison=match,paths=alias_econ)
        if not simple:
            for name,bars,ord0 in [('Hist_full',primary,original),('Exness',ex,alternate)]:
                s0,byyear=activity_variant(bars,'frozen_bodies',**{'window':cfg['params']['window'],'threshold':cfg['params']['jump_fraction']})
                if s0!=ord0:raise ArithmeticError('G114 ricostruzione diversa '+name)
                diagnostic={}
                for mode in ('adjacent_close_returns','bridge_holes','accept_stale'):
                    new,annual=activity_variant(bars,mode,cfg['params']['window'],cfg['params']['jump_fraction'])
                    annual_diffs={}
                    for y in byyear:
                        at=lambda oo:{k:v for k,v in oo.items() if year_of(k)==y}
                        annual_diffs[y]=signal_difference(at(ord0),at(new))
                    diagnostic[mode]=dict(all=signal_difference(ord0,new),same_2023_24=signal_difference(clipped(ord0),clipped(new)),annual=annual_diffs,coverage=annual)
                sensitivity[name]=dict(frozen=byyear,variants=diagnostic)
    dump(out/'lacune-orologio.json',dict(addendum_sha256=digest(out/'prereg-lacune-orologio.json'),clock=offsets,warmup=warmup,
        masked_hours_2023=len(ex['time'])-len(masked['time']),results=gaps))
    dump(out/'G124-qualita.json',clocks);dump(out/'G114-sensibilita.json',sensitivity)
    dump(out/'confronti.json',dict(prereg_sha256=digest(out/'prereg.json'),sources_sha256=digest(out/'fonti.json'),
        implementation_sha256=digest(Path(__file__)),coverage=metadata,account_window=[START,END],results=all_econ))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--cache',type=Path,default=CACHE)
    parser.add_argument('--root',type=Path,default=ROOT)
    args=parser.parse_args();run_study(args.out,args.cache,args.root)
