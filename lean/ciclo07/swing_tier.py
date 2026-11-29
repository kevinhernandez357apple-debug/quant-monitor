"""A second, independent daily ledger; full replay with volume-qualified taker rates."""
import ctypes
from datetime import date,datetime,timezone
from functools import lru_cache
import hashlib,json,subprocess
from pathlib import Path
import numpy as np
from bs4 import BeautifulSoup
from lean.ciclo06.eth_audit_fees import schedule
from lean.ciclo06.eth_audit_data import LEGACY
from lean.multi03.core import recovery,save
from .swing_data import OUT,CACHE,digest,minute,bars_from_minute
from .swing_run import OUTCACHE,pack,stamps,DAY,EPOCH,signals,PLAN,xirr


def freeze():
    path=OUT/'fee-protocollo.json'
    if path.exists():raise FileExistsError(path)
    rankings={}
    for asset in ('ETH','BTC'):
        rows=[r for tf in ('D1','H4') for r in pack(OUTCACHE/(asset+'-'+tf+'-2020-accounts.json.gz'))
            if r['initial']==10000 and r['cap']==.0025 and not r['monthly'] and r['cost']=='base' and not r['is_passive']]
        winner=max(rows,key=lambda r:r['cagr'])
        rankings[asset]={'timeframe':winner['timeframe'],'strategy':winner['rule'],'id':winner['id'],'cagr':winner['cagr']}
    save(path,dict(created=datetime.now(timezone.utc).isoformat(),parent=digest(OUT/'prereg.json'),leaders=rankings,
        tariff_hash=digest(LEGACY/'fees.html'),tariff_url='https://www.kraken.com/pro/fees',
        method='Reprice child orders from scratch at tiers based only on own preceding 30*86400 seconds of executed USD volume; re-size with actual cash and selected taker fee. Current 17 exchange tiers are a what-if for historical periods; exclude assets-on-platform and unrelated trading. Same child volume limit, minimums, fees on trading notional, and base/stress execution-allowance plus minute fill prices as prior replay. Terminal reserves use the fee based on own volume available then. Independent flat-fee run must first reproduce the complete frozen daily NAV for the reference scenario and final for every book. Also re-rate available base archived child fills without changing quantities; this is explicitly separate.',
        periods=PLAN['periods'],initial=PLAN['initial'],monthly=[0,500],cost=['base','stress'],caps='0.25% all capital, 0.10% and 1.0% also at 10,000',selection='Highest active CAGR each market, base common 10k zero flow; compare to same product PAC at same fees. No additional search.'))


@lru_cache
def native():
    src=Path(__file__).with_suffix('.cpp');so=CACHE/('fees-'+digest(src)[:16]+'.so')
    if not so.exists():subprocess.run(['g++','-std=c++17','-O3','-fPIC','-shared',str(src),'-o',str(so)],check=True)
    fun=ctypes.CDLL(str(so)).tier
    arr=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    idx=np.ctypeslib.ndpointer(dtype=np.int64,flags='C_CONTIGUOUS')
    fun.argtypes=[arr,idx,arr,arr,ctypes.c_int]+[ctypes.c_double]*4+[ctypes.c_int,arr,arr,ctypes.c_int,arr,arr,arr]
    fun.restype=ctypes.c_int;return fun


def fixed_fills(fills,levels,rates,fee):
    from collections import deque
    kept=deque();rolling=0.;paid=0.;total=0.;share=np.zeros(len(levels))
    for t,q,px,*other in fills:
        while kept and kept[0][0]<t-30*DAY:rolling-=kept.popleft()[1]
        k=np.searchsorted(levels,max(rolling,0.),side='right')-1
        n=abs(q)*px;paid+=rates[k]*n;share[k]+=n;total+=n
        kept.append((t,n));rolling+=n
    return dict(old_usd=total*fee,new_usd=paid,fee_delta_usd=paid-total*fee,tier_notional=share.tolist())


def run():
    s=json.loads((OUT/'fee-protocollo.json').read_bytes());raw=LEGACY/'fees.html'
    if digest(raw)!=s['tariff_hash']:raise ValueError('Fee schedule drift')
    table,=[t for t in BeautifulSoup(raw.read_bytes(),'html.parser').find_all('table') if t.find('tr') and 'SPOTTAKER' in t.find('tr').get_text('').replace(' ','').upper() and len(t.find_all('tr'))==18]
    levels,rates=[np.asarray(v,float) for v in schedule(table)]
    rows=[];fixed=[];traces={}
    for a,winner in s['leaders'].items():
        if winner['timeframe']!='D1':raise ValueError('D1 implementation is required here')
        m=minute(a);bars,indices=bars_from_minute(m,DAY)
        rawweights=signals(bars,'D1',a)
        for lo_str,hi_str in s['periods']:
            lo,hi=map(date.fromisoformat,[lo_str,hi_str]);dates=stamps(lo,hi);n=len(dates)
            daynums=np.array([(d-EPOCH).days for d in dates]);idx=np.searchsorted(m[:,0],np.r_[daynums,daynums[-1]+1]*DAY)
            k=np.searchsorted(bars[:,0],daynums*DAY,side='left')-1
            archive={r['id']:r for r in pack(OUTCACHE/f'{a}-D1-{lo.year}-accounts.json.gz')}
            primary=pack(OUTCACHE/f'{a}-D1-{lo.year}-curves.json.gz')
            for selected in (winner['strategy'],'PAC'):
                goal=np.asarray(rawweights[selected][k],float)
                for initial in s['initial']:
                    for monthly in s['monthly']:
                        flow=np.array([(monthly if d.day==1 and i else 0.) for i,d in enumerate(dates)])
                        for cap in ([.001,.0025,.01] if initial==10000 else [.0025]):
                            for cost in s['cost']:
                                f,drag=(.004,.001) if cost=='base' else (.008,.0025)
                                from .swing_run import key
                                ident=key(a,'D1',selected,lo,hi,initial,monthly,cost,cap)
                                ref=archive[ident];oldgap=None
                                for mode,threshold,fees in [('constant',np.array([0.]),np.array([f])),('tier',levels,rates)]:
                                    out=np.zeros((n,8));stats=np.zeros(6);amounts=np.zeros(len(threshold))
                                    rc=native()(m,idx,goal,flow,n,initial,.001 if a=='BTC' else .01,cap,drag,int(cost=='stress'),
                                        threshold,fees,len(threshold),out,stats,amounts)
                                    if rc:raise ValueError(('Fee wallet',rc,ident))
                                    if mode=='constant':
                                        oldgap=abs(out[-1,0]-ref['final'])
                                        if oldgap>1e-6*max(ref['final'],1) or int(stats[0])!=ref['orders']:raise ValueError(('Independent flat mismatch',ident,oldgap,stats[0],ref['orders']))
                                        if ident in primary and np.max(np.abs(out[:,0]-primary[ident]['nav']))>1e-6*max(ref['final'],1):raise ValueError('Daily NAV discrepancy')
                                        continue
                                    if np.max(np.abs(out[:,0]-initial-np.cumsum(flow)-out[:,4]-out[:,5]))>1e-7*np.max(out[:,0]):raise ValueError('Tier P&L reconciliation')
                                    cagr=out[-1,1]**(365.25/n)-1
                                    row=dict(parent=ident,asset=a,rule=selected,start=lo_str,end=hi_str,initial=initial,monthly=monthly,cap=cap,cost=cost,
                                        fixed_nav=ref['final'],tier_nav=out[-1,0],delta_usd=out[-1,0]-ref['final'],fixed_cagr=ref['cagr'],tier_cagr=cagr,delta_pp=100*(cagr-ref['cagr']),
                                        dd=recovery(out[:,1])[0],xirr=xirr(dates,flow,initial,out[-1,0]),fixed_fee=ref['fees'],tier_fee=stats[1],execution_allowance=stats[2],orders=int(stats[0]),fixed_orders=ref['orders'],
                                        turnover=stats[3],max_prior30d=stats[4],highest_applied_tier=int(stats[5]+1),tier_notional=amounts.tolist(),effective_fee_bps=10000*stats[1]/stats[3] if stats[3] else None,
                                        fixed_crosscheck_gap=oldgap,realized=out[-1,4],unrealized=out[-1,5])
                                    if ident in primary:
                                        traces[ident]=dict(dates=list(map(str,dates)),nav=out[:,0].tolist(),fixed_nav=primary[ident]['nav'])
                                        log=CACHE/'fills'/(hashlib.sha256(ident.encode()).hexdigest()+'.json.gz')
                                        fixed.append(dict(parent=ident,**fixed_fills(pack(log),levels,rates,f)))
                                    rows.append(row)
    save(OUT/'fasce.json.gz',dict(prereg=digest(OUT/'fee-protocollo.json'),levels_usd=levels.tolist(),taker_rates=rates.tolist(),accounts=rows,fixed_fills_only=fixed))
    save(OUT/'fasce-curve.json.gz',traces)
    print(len(rows),len(fixed))

if __name__=='__main__':
    import sys
    if sys.argv[1:] == ['freeze']:freeze()
    else:run()
