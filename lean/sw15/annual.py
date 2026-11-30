"""Annual attribution on the continuously compounded 2020–25 account."""
from .model import *
def main():
    lines=[];lo,hi=PERIODS[0]
    for asset,tf,cand in [('ETH','H4','BREAK7-CHANNEL'),('BTC','D1','MOM12'),('ETH','D1','EMAVOL')]:
        w,_=rules(asset,tf,lo,hi)
        for label in ('base','stress'):
            opt=dict(stress=label=='stress',drag=.001 if label=='base' else .0025)
            _,d,*_=replay(asset,tf,w[cand],lo,hi,**opt);_,p,*_=replay(asset,tf,w['PAC'],lo,hi,**opt)
            first=epoch(lo)//DAY
            prev=own=10000.;fee=allow=turn=0.
            for y in range(2020,2026):
                k=epoch(str(y)+'-12-31')//DAY-first;x=d[k];q=p[k]
                lines.append(dict(asset=asset,rule=cand,cost=label,year=y,active_return=x[0]/prev-1,passive_return=q[0]/own-1,year_end=x[0],fees=x[7]-fee,allowance=x[8]-allow,turnover=x[13]-turn))
                prev,own,fee,allow,turn=x[0],q[0],x[7],x[8],x[13]
    table('anni.csv',lines)
if __name__=='__main__':main()
