"""Canonical, rankable portfolios with Kraken volume tiers. Inputs and selected rules are frozen."""
import ctypes,gzip,hashlib,json,subprocess
from datetime import date,datetime,timezone
from functools import lru_cache
from pathlib import Path
import numpy as np
from bs4 import BeautifulSoup
from lean.ciclo06.eth_audit_data import LEGACY
from lean.ciclo06.eth_audit_fees import schedule
from lean.multi03.core import save,recovery
from .swing_data import OUT as BASE,CACHE,minute,bars_from_minute,digest
from .swing_run import stamps,key,DAY,EPOCH,xirr,pack,signals,regimes,phase_book,summarize,META
OUT=BASE.parent/'SWING-TIER'


@lru_cache
def kernel():
    src=Path(__file__).with_suffix('.cpp');so=CACHE/('tier-full-'+digest(src)[:16]+'.so')
    if not so.exists():subprocess.run(['c++','-std=c++17','-O3','-shared','-fPIC',str(src),'-o',str(so)],check=True)
    fn=ctypes.CDLL(str(so)).tier_full
    ar=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')
    ai=np.ctypeslib.ndpointer(dtype=np.int64,flags='C_CONTIGUOUS')
    fn.argtypes=[ar,ar,ai,ar,ar]+[ctypes.c_int]*4+[ctypes.c_double]*5+[ctypes.c_int]+[ar]*5+[ctypes.c_int,ar]
    fn.restype=ctypes.c_int;return fn


def replay(m,b,g,w,initial,f,lo,hi,cap,ccy,stress,tariffs,rates):
    ds=(lo-EPOCH).days;de=(hi-EPOCH).days+1;ia,ib=np.searchsorted(b[:,0],[ds*DAY,de*DAY])
    n=len(f);d=np.zeros((n,14));t=np.zeros(12);tr=np.empty(ib-ia+1);vol=np.zeros(len(rates))
    rc=kernel()(m,b,g,w,f,int(ia),int(ib),ds,n,initial,.001 if ccy=='BTC' else .01,cap,0.,.0025 if stress else .001,stress,
        d,t,tr,tariffs,rates,len(rates),vol)
    if rc:raise ValueError(('M1 tier execution failed',rc,ccy))
    return d,t,tr[:int(t[0])],vol


def run():
    p=json.loads((OUT/'prereg.json').read_bytes())
    if digest(BASE/'accounts.json.gz')!=p['parent_accounts_sha']:raise ValueError('Stale research')
    frozen={r['id']:r for r in pack(BASE/'accounts.json.gz')}
    primary={r['parent']:r for r in pack(BASE/'fasce.json.gz')['accounts']}
    earlier_curves=pack(BASE/'fasce-curve.json.gz')
    html=BeautifulSoup((LEGACY/'fees.html').read_bytes(),'html.parser')
    table,=[tb for tb in html.select('table') if tb.find('tr') and 'SPOTTAKER' in tb.find('tr').get_text('').replace(' ','').upper() and len(tb.find_all('tr'))==18]
    thresholds,rates=[np.asarray(v,float) for v in schedule(table)]
    rows=[];curves={};maxref=maxfixed=0.;tested=fixed_checks=0
    for pair,names in p['target'].items():
        a,tf=pair.split('|');m=minute(a);step=DAY if tf=='D1' else 14400
        bars,start_indices=bars_from_minute(m,step);g=np.r_[start_indices,len(m)].astype('int64')
        d1=bars if tf=='D1' else bars_from_minute(m,DAY)[0];w=signals(bars,tf,a)
        weights={r:np.r_[float(r=='PAC'),w[r][:-1]] for r in names}
        for l,h in p['periods']:
            lo,hi=map(date.fromisoformat,(l,h));dt=stamps(lo,hi);iso=list(map(str,dt));n=len(iso)
            y=np.array([d.year for d in dt]);cuts=np.r_[np.flatnonzero(np.diff(y)),n-1]
            times=np.array([(d-EPOCH).days for d in dt]);eligible=np.isin(times,np.unique(bars[:,0]//DAY));ph=regimes(d1,dt)
            for initial in p['initial']:
                for monthly in p['monthly']:
                    f=np.array([monthly if d.day==1 and j else 0. for j,d in enumerate(dt)])
                    for cap in ([.001,.0025,.01] if initial==10000 else [.0025]):
                        for cost in ('base','stress'):
                            snap={}; paths={}
                            for rule in names:
                                w=weights[rule];parent=key(a,tf,rule,lo,hi,initial,monthly,cost,cap)
                                old=frozen[parent];ident=parent.replace('SWING-01','SWING-TIER',1)
                                d,t,tr,vol=replay(m,bars,g,w,initial,f,lo,hi,cap,a,cost=='stress',thresholds,rates)
                                z,_,_,_=replay(m,bars,g,w,initial,f,lo,hi,cap,a,cost=='stress',np.array([0.]),np.array([.008 if cost=='stress' else .004]))
                                gap=abs(z[-1,0]-old['final']);maxfixed=max(maxfixed,gap);fixed_checks+=1
                                if gap>1e-7*old['final']:raise ValueError(('Fixed-fee regression',ident,gap))
                                if parent in primary:
                                    gap=abs(d[-1,0]-primary[parent]['tier_nav']);maxref=max(maxref,gap);tested+=1
                                    if gap>1e-7*primary[parent]['tier_nav']:raise ValueError(('Independent D1 tier mismatch',ident,gap))
                                if parent in earlier_curves and not np.allclose(d[:,0],earlier_curves[parent]['nav'],rtol=1e-9,atol=1e-7):raise ValueError('Independent D1 daily mismatch')
                                err=np.max(abs(d[:,0]-initial-np.cumsum(f)-d[:,4]-d[:,5]))
                                if err>max(1e-5,max(d[:,0])*1e-8):raise ValueError('Cashflow identity')
                                u=d[:,1];yr=u[cuts]/np.r_[1.,u[cuts[:-1]]]-1;dd,recover,opened,uw=recovery(u)
                                earned=d[-1,7];gross=t[9]
                                snap[rule]=dict(id=ident,asset=a,timeframe=tf,rule=rule,venue='Kraken',product=META[a],
                                    initial=initial,monthly=monthly,start=l,end=h,cap=cap,cost=cost,fee_model='current official taker 30D rolling',
                                    is_passive=rule=='PAC',parent_fixed=parent,fixed_final=old['final'],fixed_cagr=old['cagr'],
                                    final=d[-1,0],deposited=initial+f.sum(),cagr=u[-1]**(365.25/n)-1,twr=u[-1]-1,xirr=xirr(dt,f,initial,d[-1,0]),
                                    dd=dd,within_dd_upper=d[-1,12],dd_recovery_days=recover,unrecovered_at_end=opened,longest_underwater_days=uw,
                                    orders=int(t[1]),closed=int(t[0]),mean_hold_days=t[2]/t[0]/DAY if t[0] else None,realized_net=d[-1,4],unrealized_net=d[-1,5],
                                    peak_margin=0.,financing=0.,exposure=d[:,6].mean(),fees=earned,spread=d[-1,8],slippage=d[-1,9],reserve=d[-1,11],turnover=gross,
                                    max_prior30d=t[10],highest_tier=int(t[11]+1),tier_notional=vol.tolist(),effective_bp=earned*1e4/gross if gross else None,
                                    annual=dict(zip(map(str,y[cuts]),yr)),flow_dates=[iso[j] for j in np.flatnonzero(f)],max_reconciliation_usd=err,
                                    regimes=phase_book(d,ph,initial,f),daily=summarize(iso,d[:,0],f,initial,eligible,tr))
                                if initial==10000 and monthly==0 and cap==.0025:paths[rule]=d[:,0].tolist()
                            for rule,r in snap.items():
                                own=snap['PAC'];r.update(own_id=own['id'],own_cagr=own['cagr'],own_final=own['final'])
                                full=[str(v) for v in range(lo.year,hi.year+1) if lo<=date(v,1,1) and date(v,12,31)<=hi]
                                gaps=[r['annual'][v]-own['annual'][v] for v in full]
                                r.update(years_won=int(sum(z>1e-10 for z in gaps)),years_lost=int(sum(z< -1e-10 for z in gaps)),years_total=len(gaps),
                                    worst_annual_gap_pp=100*min(gaps))
                                rows.append(r)
                                if paths:curves[r['id']]=dict(dates=iso,nav=paths[rule],own_nav=paths['PAC'])
    save(OUT/'accounts.json.gz',rows);save(OUT/'curves.json.gz',curves)
    save(OUT/'ricevuta.json',dict(completed=datetime.now(timezone.utc).isoformat(),code=digest(Path(__file__)),kernel=digest(Path(__file__).with_suffix('.cpp')),
        counts=len(rows),curves=len(curves),independent_D1_books=tested,max_D1_gap_usd=maxref,constant_regression=fixed_checks,max_fixed_gap_usd=maxfixed,
        tariff_sha=digest(LEGACY/'fees.html'),thresholds_usd=thresholds.tolist(),taker=rates.tolist()))
    print(len(rows),len(curves),maxref,maxfixed,flush=True)

if __name__=='__main__':run()
