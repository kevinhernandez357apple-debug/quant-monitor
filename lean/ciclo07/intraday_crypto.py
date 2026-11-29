"""Causal 14 UTC spot signals and volume-constrained market-child simulation."""
import ctypes as ct
from collections import deque
import json,sys,subprocess
from datetime import date,timedelta
from pathlib import Path
import numpy as np
from lean.ciclo07.intraday_data import CACHE,PUBLIC,M1,digest
from lean.ciclo07.intraday_books import calendar_for,inflows,regimes,common_meta,SEED,EPOCH,save
from lean.ciclo07.intraday_quote import INTRADAY,signals


def bars(asset):
    fp=M1[asset];proof=json.loads((PUBLIC/'fonti.json').read_bytes())[asset]['sha256']
    if digest(fp)!=proof:raise ValueError('Spot data drift')
    cache=CACHE/(asset+'-'+proof[:12]+'.npy')
    if not cache.exists():
        if asset=='ETH':
            from lean.ciclo06.eth_audit_matrix import native
            return native()
        a=np.loadtxt(fp,delimiter=',',usecols=(0,1,2,3,4,5))
        if np.any(np.diff(a[:,0])<=0) or np.any(a[:,0]%60) or np.any(a[:,2]<a[:,3]):raise ValueError('M1 quality')
        np.save(cache,a[a[:,5]>0])
    return np.load(cache,mmap_mode='r')


def goals(tape,days):
    mem=deque(maxlen=20);hist={};strategies={r:[] for r in INTRADAY};quality={}
    t=tape[:,0]
    for n in range(-200,len(days)):
        day=days[0]+timedelta(days=n);start=(day-EPOCH).days*86400;opening=start+14*3600
        i,j,k,g=t.searchsorted([start,opening-3600,opening,start+86400])
        if g<=i:raise ValueError('No daily trades')
        hist[day]=tape[g-1,4]
        before=tape[j:k]
        hb=(float(before[0,1]),float(before[-1,4])) if len(before) and before[0,0]-(opening-3600)<=300 and opening-(before[-1,0]+60)<=300 else None
        current=tape[k:t.searchsorted(opening+15*60)]
        minutes=(current[:,0]-opening)//60
        op,hi,lo,cl=[dict(zip(minutes,current[:,z])) for z in (1,2,3,4)]
        direct=signals(day,opening,op,hi,lo,cl,hb,mem)
        if n<0:continue
        for r in INTRADAY:strategies[r].append(direct.get(r,0))
        if len(current)<15 or hb is None:quality[str(day)]={'first_15_print_minutes':len(current),'prior_hour_complete_edges':bool(hb)}
    return {r:np.ascontiguousarray(arr,dtype='i4') for r,arr in strategies.items()},hist,quality


def runner():
    src=Path(__file__).with_name('intraday_spot.cpp');so=CACHE/('wallet-'+digest(src)[:16]+'.so')
    if not so.exists():subprocess.run(['c++','-O3','-std=c++17','-fPIC','-shared',str(src),'-o',str(so)],check=True)
    f=ct.CDLL(str(so)).account
    double=np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS');integer=np.ctypeslib.ndpointer(dtype=np.int32,flags='C_CONTIGUOUS')
    f.argtypes=[double,ct.c_int,integer,double,ct.c_int,ct.c_int,*[ct.c_int]*4,*[ct.c_double]*4,ct.c_longlong,double,double,double]
    return f


def run(asset):
    tape=bars(asset);days=calendar_for('Kraken');sig,hist,qa=goals(tape,days)
    sig['PAC']=np.ones(len(days),dtype='i4');ts=tape[:,0];i,j=ts.searchsorted([(days[0]-EPOCH).days*86400,
                                                                              ((days[-1]-EPOCH).days+1)*86400])
    # Avoid scanning dormant hours for active strategies: keep all contiguous per-day minutes,
    # including overnight liquidation of partial fills and true volume/admissibility history.
    m=tape[i-1:j]
    states=regimes(days,hist);eligible=np.ones(len(days),bool);n=len(days)
    f=runner();out={'accounts':[],'curves':{},'transactions':{},'coverage':qa}
    for cap in (.001,.0025,.01):
        for cost,fee,impact,delay in [('base',.004,.001,0),('stress',.008,.0025,2)]:
            for initial in SEED:
                for monthly in (0,500):
                    flow=inflows(days,monthly);own=None
                    for rule in ('PAC',*INTRADAY):
                        enter,leave,tf=INTRADAY.get(rule,(0,0,'M1'))
                        daily=np.empty((n,6));stat=np.zeros(15);pnls=np.zeros(n+5)
                        rc=f(m,len(m),sig[rule],flow,(days[0]-EPOCH).days,n,840+enter,840+leave,int(rule=='PAC'),delay,
                             cap,fee,impact,float(initial),100000 if asset=='BTC' else 1000000,daily,stat,pnls)
                        if rc:raise ValueError((asset,rule,rc))
                        nav=daily[:,0]
                        if rule=='PAC':own=nav.copy();own_units=daily[:,1].copy()
                        gross=daily[-1,4];reserve=gross*(fee+impact)
                        unrl=gross-reserve-daily[-1,5]
                        if abs(stat[11]+unrl-(nav[-1]-initial-flow.sum()))>1.e-5:raise ValueError('Realized/unrealized discrepancy')
                        info=dict(fees=stat[1],spread=None,slippage=None,combined_spread_impact=stat[2],financing=0.,
                                  costs=stat[1]+stat[2]+reserve,orders=int(stat[3]),closed=int(stat[4]),exposure=stat[6],
                                  peak_margin=0.,realized_net=stat[11],unrealized_net=unrl,ending_reserve=reserve,
                                  intraday_dd_upper=stat[5],ending_quantity=daily[-1,3],max_realized_participation=stat[10],
                                  adverse_signals_flat=int(stat[7]),missing_previous_bar=int(stat[8]),cap_limited_minutes=int(stat[9]),
                                  subminimum_attempts=int(stat[12]),partial_children=int(stat[13]),overnight_exit_days=int(stat[14]))
                        row=common_meta(days,nav,flow,initial,own,cost,rule,tf,asset,'Kraken USD spot / long-cash','Kraken',cap,
                                        monthly,eligible,states,pnls[:int(stat[4])],info,daily[:,1],own_units)
                        out['accounts'].append(row)
                        if cap==.0025 and initial==10000 and not monthly and cost=='base':
                            out['curves'][row['id']]={'dates':list(map(str,days)),'nav':list(nav),'own_nav':list(own)}
    save(CACHE/('INTRADAY-01-Kraken-'+asset+'.json.gz'),out)
    print(asset,len(out['accounts']),flush=True)


if __name__=='__main__':run(sys.argv[1])
