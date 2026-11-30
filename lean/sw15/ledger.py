"""Link every entry invitation to wallet state and independently priced fixed tickets."""
from datetime import datetime, timezone
import math
from collections import Counter
from .model import *

def iso(t): return datetime.fromtimestamp(int(t),timezone.utc).isoformat()
def ratio(pnl,den):
    ret=pnl/den
    w=ret[ret>0];l=ret[ret<0]
    return dict(win=len(w),loss=len(l),mean_win_pct=100*w.mean(),mean_loss_pct=100*l.mean(),ratio=w.mean()/-l.mean(),mean_pct=100*ret.mean())

def ticket(tape,eligible,room,start,end,exit_start,stop,lot):
    # Frozen SW14 event ticket: first eligible child only on entry, sell the same units until complete.
    scale=10**8;unit=lot/scale
    left,right=eligible.searchsorted([start,end]);buy=None
    for k in eligible[left:right]:
        q=min(math.floor(500*scale/(tape[k-1,4]*1.009)),math.floor(500*scale/(tape[k,4]*1.009)),int(room[k]))
        if q>=lot and q/scale*tape[k,4]>=.5:
            buy=k;break
    if buy is None:return None
    paid=q/scale*tape[buy,4]*1.009;held=q;sales=0.
    left,right=eligible.searchsorted([exit_start,stop]);last=None
    for k in eligible[left:right]:
        size=min(held,int(room[k]))
        if size<held and held-size<lot:size=max(0,held-lot)
        if size<lot or size/scale*tape[k,4]<.5:continue
        held-=size;sales+=size/scale*tape[k,4]*.991;last=k
        if not held:break
    assert held==0
    return dict(ticket_qty=q/scale,ticket_paid=paid,ticket_net=sales-paid,ticket_entry=int(tape[buy,0]+60),ticket_exit=int(tape[last,0]+60))

def main():
    cycles=[];events=[];sides=[];summary={}
    lo,hi=PERIODS[0]
    for asset,tf,cand in [('ETH','H4','BREAK7-CHANNEL'),('BTC','D1','MOM12')]:
        m,b,g,_=dataset(asset,tf);w,ep=rules(asset,tf,lo,hi);r,d,tr,log,state=replay(asset,tf,w[cand],lo,hi,record=True,marks=True)
        np.save(CACHE/(asset+'-fills.npy'),log)
        a,z=np.searchsorted(b[:,0],[epoch(lo),epoch(hi)+DAY]); times=log[:,1]
        assert np.all(np.diff(times)>0)
        assert abs(sum(log[:,5])-r['fee']-r['allowance'])<1e-5
        cumcash=10000-np.cumsum(log[:,2]*log[:,3]*log[:,4]+log[:,5])
        units=np.cumsum(log[:,2]*log[:,3]);assert np.max(abs(cumcash[:-1]-log[1:,10]))<1e-5 and np.max(abs(units[:-1]-log[1:,11]))<1e-6
        assert abs(cumcash[-1]+units[-1]*b[z-1,4]-d[-1,11]-r['final'])<1e-5
        p=tr[:,3]-tr[:,2];entry_nav=[]
        for idx,row in enumerate(tr,1):
            start,end,paid,proceeds,qty,n,maxp=row
            first,last=times.searchsorted([start,end]);children=log[first:last+1]
            assert len(children)==n and abs(sum(children[children[:,2]==1,3])-qty)<1e-7
            before=log[first,10];entry_nav.append(before)
            assert log[first,11]==0
            cycles.append(dict(asset=asset,cycle=idx,entry_utc=iso(start),exit_utc=iso(end),first_decision=iso(log[first,0]),exit_decision=iso(log[last,0]),
                capital_at_entry=before,quantity=qty,buy_cost=paid,sale_net=proceeds,pnl=proceeds-paid,return_on_invested=(proceeds-paid)/paid,
                return_on_initial_equity=(proceeds-paid)/before,children=int(n),first_delay_s=start-log[first,0],exit_completion_delay_s=end-log[last,0],peak_participation=maxp))
        summary[asset]=dict(round_trips=len(tr),closed_on_paid=ratio(p,tr[:,2]),closed_on_starting_equity=ratio(p,np.array(entry_nav)),absolute_payoff=p[p>0].mean()/-p[p<0].mean())
        for side,sign in [('buy',1),('sell',-1)]:
            s=log[log[:,2]==sign];nom=s[:,3]*s[:,4]
            decisions=np.unique(s[:,0]);starts=np.searchsorted(b[:,0],s[:,0]);arrival=b[starts-1,4]
            first=np.flatnonzero(np.r_[True,s[1:,0]!=s[:-1,0]])
            sides.append(dict(asset=asset,side=side,children=len(s),decisions_with_fill=len(decisions),notional_usd=nom.sum(),fees_usd=sum(nom*s[:,6]),allowance_usd=sum(nom*.001),
                paid_fee_bp=np.average(s[:,6],weights=nom)*1e4,fee_plus_allowance_bp=(s[:,5].sum()/nom.sum())*1e4,
                signed_move_prev_close_usd=sum(sign*s[:,3]*(s[:,4]-s[:,7])),signed_move_decision_close_usd=sum(sign*s[:,3]*(s[:,4]-arrival)),
                first_fill_delay_p50_s=np.median(s[first,1]-s[first,0]),first_fill_delay_p95_s=np.quantile(s[first,1]-s[first,0],.95),
                p50_qty=np.median(s[:,3]),p95_qty=np.quantile(s[:,3],.95),cap_share_max=np.max(s[:,3]/np.minimum(s[:,8],s[:,9]))))
        if asset!='ETH':continue
        room=np.floor(.0025*np.minimum(m[:,5],np.r_[0.,m[:-1,5]])*1e8).astype('int64')
        lot=round(minimum[asset]*1e8);eligible=np.flatnonzero((room>=lot)&np.r_[False,np.diff(m[:,0])==60])
        for i,end,active in ep:
            t=int(b[i,0]);cash,held,pending=state[i-a]
            tx=ticket(m,eligible,room,g[i],g[i+1],g[end],g[z],lot)
            accepted=i>active
            new=np.flatnonzero((log[:,0]==t)&(log[:,2]==1))
            cycle=None
            if len(new):
                k=new[0];cycle=int(tr[:,1].searchsorted(times[k]))+1
                status='new_cycle' if log[k,11]==0 else 'increased_existing_cycle'
            elif not accepted:
                status='exit_at_same_boundary' if i==active else 'earlier_signal_still_active'
                c=np.flatnonzero((tr[:,0]<=t)&(tr[:,1]>=t))
                cycle=int(c[0])+1 if len(c) else None
            else:
                status='accepted_without_buy'
            events.append(dict(invitation=len(events)+1,decision_utc=iso(t),channel_exit_decision_utc=iso(b[end,0]),accepted=accepted,status=status,cycle=cycle,
                    cash_at_decision=cash,coins_at_decision=held,pending_before_change=bool(pending),entry_child_count=len(new),
                    bought_qty=sum(log[new,3]),spent=sum(log[new,3]*log[new,4]+log[new,5]),**tx))
        assert len({t['cycle'] for t in events if t['status']=='new_cycle'})==len(tr)
        pn=np.array([t['ticket_net'] for t in events]);basis=np.array([t['ticket_paid'] for t in events])
        summary['ETH']['event_count']=len(events);summary['ETH']['event_counts']=dict(Counter(t['status'] for t in events))
        summary['ETH']['tickets_on_paid']=ratio(pn,basis)
    table('cicli.csv',cycles);table('inviti-eth.csv',events);table('costi-per-lato.csv',sides);save('riconciliazione.json',summary)
if __name__=='__main__':main()
