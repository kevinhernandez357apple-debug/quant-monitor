"""Independent event-driven wallet and sampled tick sequencing; no upstream fill quantity enters it."""
from collections import defaultdict
from datetime import datetime,timezone,date
import gzip,json,math
import numpy as np
from .gold_data import PUBLIC,CACHE,save,sha
from .gold_accounts import calendar_for,tape,FEES,path_groups
from .gold_signals import ARMS,Q,DAY,MS15
from lean.audit05.passive import book as old_passive


def tape_slice(venue,left,right):
    ends,paths=tape(venue);slices=[]
    for i in range(int(ends.searchsorted(left)),len(paths)):
        q=np.memmap(paths[i],Q,'r')
        if q['time'][0]>=right:break
        a,b=q['time'].searchsorted([left,right]);slices.append(q[a:b])
    return np.concatenate(slices)


def sample_sequences(venue):
    answer=[];bar=np.load(CACHE/f'{venue}-M15.npy',mmap_mode='r')
    for cost,(slip,comm,rate) in FEES.items():
        lag=1000 if cost=='base' else 3000
        for arm,lookup in path_groups(venue,cost).items():
            used=set()
            for day,rows in lookup.items():
                for r in rows:
                    clock,side,distance=int(r[1]),int(r[2]),r[3]
                    dt=datetime.fromtimestamp(clock/1000,timezone.utc)
                    qkey=dt.year,(dt.month-1)//3
                    if not 2020<=dt.year<=2025 or qkey in used:continue
                    used.add(qkey)
                    idx=bar[:,0].searchsorted(clock-MS15)
                    if bar[idx,0]!=clock-MS15:raise ValueError('Signal timestamp')
                    highs=bar[idx-19:idx+1,4];lows=bar[idx-19:idx+1,5];old=bar[idx-20:idx,6]
                    atr=(np.maximum(highs,old)-np.minimum(lows,old)).mean()
                    if abs(distance-1.5*atr)>1e-9:raise ValueError('Independent risk formula')
                    if arm=='BO':
                        level=np.max(bar[idx-20:idx,4]) if side>0 else np.min(bar[idx-20:idx,5])
                        if not side*(bar[idx,6]-level)>0:raise ValueError('Future/inconsistent breakout')
                    q=tape_slice(venue,clock,int(r[5])+1);times=q['time'];ix=times.searchsorted(clock+lag)
                    entry=float(q['ask' if side==1 else 'bid'][ix])*1.e-5+side*slip
                    tradable=q['bid' if side==1 else 'ask']*1.e-5
                    due=times[ix]+4*3600_000
                    end=times.searchsorted(due)
                    movement=side*(tradable[ix+1:end]-entry)
                    matches=np.flatnonzero((movement<=-distance)|(movement>=2*distance))
                    if len(matches):
                        j=int(matches[0]);trigger=times[ix+1+j];reason=-1 if movement[j]<0 else 1
                    else:trigger=due;reason=0
                    x=times.searchsorted(trigger+lag);price=tradable[x]-side*slip
                    dif=max(abs(r[6]-entry),abs(r[7]-price))
                    if dif>1e-9 or times[ix]!=r[4] or times[x]!=r[5] or reason!=r[8]:raise ValueError(('Wrong temporal ordering',venue,arm,dt))
                    answer.append(dict(venue=venue,rule=arm,cost=cost,year=qkey[0],quarter=qkey[1]+1,price_delta=dif))
    return answer


def replay_book(cal,orders,starting,monthly,cost):
    slip,commission,rate=FEES[cost]
    events=[]
    for day,d,flow,_,marks,roll,days,settle,*_ in cal:
        if flow:events.append((day*DAY,0,'deposit',monthly))
        if days and settle:events.append((roll,1,'financing',days*settle*rate/365))
        for r in orders.get(day,()):
            events.append((int(r[4]),2,'enter',r))
            if r[5]<(cal[-1][0]+1)*DAY:events.append((int(r[5]),-1,'exit',r))
        events.append(((day+1)*DAY-1,4,'mark',marks))
    cash=float(starting);open_id=-1;position=0;cost_basis=0.;nav=[];ledger=[];last_price=0.;financing=0
    for tm,_,kind,v in sorted(events,key=lambda x:(x[0],x[1])):
        if kind=='deposit':cash+=v
        elif kind=='financing':
            funding=abs(position)*v;cash-=funding;financing+=funding
        elif kind=='enter' and not position:
            size=min(math.floor(cash/(.05*v[6]+commission)),math.floor(2*cash/v[6]),math.floor(.01*cash/(v[3]+2*commission+slip)))
            if size>0:
                position=int(v[2])*size;cost_basis=v[6];cash-=commission*size;open_id=v[4]
                ledger.append((int(v[4]),size))
        elif kind=='exit' and position and v[4]==open_id:
            cash+=position*(v[7]-cost_basis)-abs(position)*commission;position=0;open_id=-1
        elif kind=='mark':
            if v and position:last_price=(v['last_bid']-slip if position>0 else v['last_ask']+slip)
            nav.append(cash+position*(last_price-cost_basis)-abs(position)*commission)
    return nav,ledger,financing


def main():
    answer=[];sequences=[];reference=[]
    for venue in ('HistData','Exness','HistData-EU'):
        cases=json.loads(gzip.decompress((CACHE/f'accounts-{venue}.json.gz').read_bytes()))
        sequences.extend(sample_sequences(venue))
        for r in cases:
            if r['period']!='dual':continue
            if r['is_passive']:
                if venue=='HistData' and r['initial']==10000:
                    base=old_passive('XAUUSD',date.fromisoformat(r['start']),date.fromisoformat(r['end']),r['cost'],r['monthly'])
                    reference.append(dict(cost=r['cost'],monthly=r['monthly'],own_final=r['final'],h1_final=base['final'],own_financing=r['financing'],h1_financing=base['carry']))
                continue
            rule=r['rule'].split()[0];cal=calendar_for(venue,r['start'],r['end'])
            nav,ledger,fund=replay_book(cal,path_groups(venue,r['cost'])[rule],r['initial'],r['monthly'],r['cost'])
            prior=json.loads(gzip.decompress((CACHE/'ledgers'/f"{r['id']}.json.gz").read_bytes()))
            if ledger!=[(x[1],x[4]) for x in prior]:raise ValueError('Sizing/order differences')
            diff=abs(nav[-1]-r['final'])
            if diff>1e-6 or abs(fund-r['financing'])>1e-6:raise ValueError('NAV/funding differences')
            answer.append(dict(id=r['id'],entries=len(ledger),max_final_delta=diff,carry_delta=abs(fund-r['financing'])))
    save(PUBLIC/'verifica.json',dict(ledgers=answer,entries_matched=sum(r['entries'] for r in answer),cases=len(answer),max_nav_usd=max(r['max_final_delta'] for r in answer),
        checked_quote_paths=len(sequences),max_fill_price_difference=max(r['price_delta'] for r in sequences),quote_samples=sequences,
        separate_H1_passive_comparison=reference,shared='Same original quote tape, proposed entry clock/side/ATR and published contract assumptions; independent price/exit sequencing on samples and independently reconstructed event admission, quantity, balances and financing for all 2023-24 active accounts.'))


if __name__=='__main__':main()
