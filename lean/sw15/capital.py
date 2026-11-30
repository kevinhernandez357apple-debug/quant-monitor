"""Identical external flows and dates for the two candidates and both passives."""
from datetime import timedelta
from lean.ciclo07.swing_run import xirr
from .model import *

def main():
    out=[]
    for a,tf,k in [('ETH','H4','BREAK7-CHANNEL'),('BTC','D1','MOM12')]:
        for lo,hi in PERIODS:
            w,_=rules(a,tf,lo,hi);n=(epoch(hi)-epoch(lo))//DAY+1
            dates=[date.fromisoformat(lo)+timedelta(days=j) for j in range(n)]
            for capital in ([100,1000,10000] if (lo,hi)==PERIODS[0] else [10000]):
                for monthly in [0,500]:
                    flow=np.array([float(monthly if i and day.day==1 else 0.) for i,day in enumerate(dates)])
                    for stress in [False,True]:
                        cost='stress' if stress else 'base'
                        v=equity_data('VT')[0];_,vt,_,_=equity('VT',v,np.ones(len(v)),dates[0],dates[-1],capital,flow,cost,False)
                        for cap in ([.001,.0025] if capital==10000 else [.0025]):
                            defs=[replay(a,tf,w[rule],lo,hi,cap=cap,drag=.0025 if stress else .001,stress=stress,capital=capital,flow=flow)[0] for rule in [k,'PAC']]
                            r,p=defs
                            paid=capital+flow.sum()
                            out.append(dict(asset=a,rule=k,lo=lo,hi=hi,capital=capital,monthly=monthly,paid=paid,adverse=stress,participation=cap,
                                final=r['final'],net=r['final']-paid,twr_ann=r['cagr'],xirr=xirr(dates,flow,capital,r['final']),dd=r['dd_close'],realized=r['realized'],open_mark=r['marked'],
                                own_pac=p['final'],own_twr=p['cagr'],vt_final=vt[-1,0],vt_twr=vt[-1,1]**(365.25/n)-1))
    table('capitali-versamenti.csv',out)
if __name__=='__main__':main()
