"""Locate the first observed sign change; fee levels and quantity are recalculated at each point."""
from .model import *
def run(asset,tf,key):
    lo,hi=PERIODS[0];w,_=rules(asset,tf,lo,hi);out=[];brackets=[]
    for kind,first in [('tier_plus_execution',10.),('flat_all_in',0.)]:
        def evaluate(bp):
            pair=[]
            for name in [key,'PAC']:
                opts=dict(drag=bp/10000) if kind=='tier_plus_execution' else dict(flat=bp/10000,drag=0.)
                r,*_=replay(asset,tf,w[name],lo,hi,**opts);pair.append(r)
            s,p=pair
            diff=s['final']-p['final']
            out.append(dict(asset=asset,mode=kind,bp_per_side=bp,active=s['final'],passive=p['final'],delta_usd=diff,active_mean_fee_bp=s['fee_bp'],passive_mean_fee_bp=p['fee_bp']))
            return diff
        prev=first;d0=evaluate(prev);bracket=None
        for x in np.arange(first+1.,251.,1.):
            dx=evaluate(x)
            if dx<=0<d0:
                bracket=[prev,x];break
            prev=x;d0=dx
        if bracket is None:
            brackets.append(dict(asset=asset,mode=kind,observed='no positive-to-negative bracket to 250 bp/side'));continue
        left,right=bracket
        while right-left>.005:
            mid=(left+right)/2
            if evaluate(mid)>0:left=mid
            else:right=mid
        info=dict(asset=asset,mode=kind,positive_bp=left,nonpositive_bp=right,grid_step_bp=1.,roundtrip_convention='sum of rates on equal notionals on entry and exit')
        # Includes all fee tiers actually paid by each side, excludes observed price movement.
        for label,name in [('active',key),('passive','PAC')]:
            opts=dict(drag=right/10000) if kind=='tier_plus_execution' else dict(flat=right/10000,drag=0.)
            r,_,_,log,_=replay(asset,tf,w[name],lo,hi,record=True,**opts)
            for side,sign in [('buy',1),('sell',-1)]:
                fills=log[log[:,2]==sign];notional=sum(fills[:,3]*fills[:,4])
                info[label+'_'+side+'_fee_and_drag_bp']=sum(fills[:,5])/notional*10000 if notional else None
            info[label+'_final']=r['final'];info[label+'_fee_usd']=r['fee'];info[label+'_allowance_usd']=r['allowance']
        brackets.append(info)
    return out,brackets
if __name__=='__main__':
    # Main breakeven question concerns ETH; standard BTC stresses are in the independent scenario matrix.
    grid,summary=run('ETH','H4','BREAK7-CHANNEL')
    table('curva-costi.csv',grid);save('pareggio.json',summary)
