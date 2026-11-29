"""Independent replication of the phase-B trend gate and midpoint pressure."""
from collections import deque
from datetime import date
import gzip
import json
import numpy as np
from . import scalp
from .scalp_data import cached_exness, compile_tool, extract, QDIR
from .venues import PUBLIC, STORE, sha


def warmup(venue,symbol):
    tool=compile_tool()
    records=[]
    for month in ('202211','202212'):
        if venue=='Exness':
            path,url=cached_exness(symbol,month)
        else:
            folder='gold' if symbol=='XAUUSD' else 'forex'
            path=STORE/folder/'archives'/f'DAT_ASCII_{symbol}_T_{month}.zip'
            url=None
        rec=extract(tool,path,venue,symbol,month)
        records.append(dict(url=url,**rec))
    return records


def preceding_closes(receipts):
    history=deque(maxlen=20)
    for info in receipts:
        name=f"{info['venue']}-{info['symbol']}-{info['month']}-{info['input_sha256'][:12]}-*.ticks"
        path,=QDIR.glob(name)
        if sha(path)!=info['stream_sha256']:raise ValueError('changed warmup')
        quotes=np.fromfile(path,dtype=scalp.RAW)
        dates=quotes['t']//scalp.MS
        slot=(quotes['t']%scalp.MS)//3600000
        for d in np.unique(dates[slot==14]):
            if (d+3)%7>=5:continue
            observed=quotes[(dates==d)&(slot==14)][-1]
            history.append(.5*(observed['bid']+observed['ask']))
    if len(history)!=20:raise ValueError('Insufficient starting warmup')
    return history


def candidates(day,q,history):
    t=q['t']; start=day*scalp.MS+14*3600000
    right=t.searchsorted(start+3600000)
    gate=int(history[-1]>history[0])-int(history[-1]<history[0])
    if right:
        history.append(.5*(q['bid'][right-1]+q['ask'][right-1]))
    i,j,k=t.searchsorted([start+240000,start+300000,start+1500000])
    mid=(q['bid']+q['ask'])*.5
    if j==0 or len(set((t[:j]-start)//60000))!=5:return {}
    lo,hi=float(mid[:j].min()),float(mid[:j].max())
    if hi<=lo:return {}
    entries={}
    hits=np.flatnonzero((mid[j:k]>hi)|(mid[j:k]<lo))
    if len(hits):
        idx=j+hits[0]
        sign=1 if mid[idx]>hi else -1
        if sign==gate:entries['BO5T']=(int(t[idx]),sign,hi-lo)
    changes=np.diff(mid[i:j])
    up=int((changes>0).sum());down=int((changes<0).sum())
    if up+down>=10 and 5*abs(up-down)>=2*(up+down):
        entries['QI5']=(start+300000,1 if up>down else -1,hi-lo)
    return entries


def execute(q,clock,side,span,slip,delay):
    t=q['t']; start=t.searchsorted(clock+delay)
    if start>=len(t) or t[start]>clock+delay+30000:return None
    instant=int(t[start]);entry=float(q['ask' if side>0 else 'bid'][start])+side*slip
    liquidation=q['bid' if side>0 else 'ask']
    expiry=instant+300000
    deadline=t.searchsorted(expiry)
    diffs=side*(liquidation[start+1:deadline]-entry)
    hit=np.flatnonzero((diffs<=-span)|(diffs>=span))
    if len(hit):
        r=int(hit[0]);event=int(t[start+1+r]);reason='stop' if diffs[r]<0 else 'target'
    else:
        event=expiry;reason='time'
    exit_at=t.searchsorted(event+delay)
    if exit_at>=len(q):raise ValueError('Extend original quote archive to exit')
    seen=liquidation[start:exit_at+1]
    adverse=(seen.min() if side>0 else seen.max())-side*slip
    return clock,instant,int(t[exit_at]),side,entry,float(liquidation[exit_at])-side*slip,reason,float(adverse)


def compare(rows,primary,book):
    money=quantity=prices=0.
    if len(rows)!=len(primary['rows']):raise ValueError(('Order count differs',len(rows),len(primary['rows'])))
    for row,z in zip(rows,primary['rows']):
        tm,xtm,side,qty,px,ex,cash,why=row
        if (tm,xtm,side,'clock' if why=='time' else why)!=(z['entry'],z['exit'],z['direction'],z['reason']):
            raise ValueError((row,z))
        money=max(money,abs(cash-z['cash_after']))
        quantity=max(quantity,abs(qty-z['qty']))
        prices=max(prices,abs(px-z['entry_price']),abs(ex-z['exit_price']))
    counterpart=primary['summary']
    return dict(fills_matched=2*len(rows),max_cash_diff=money,max_quantity_diff=quantity,max_price_diff=prices,
                final_nav_diff_usd=book['final']-counterpart['final'],total_fees_diff=book['fees']-counterpart['fees'],
                drawdown_diff=book['drawdown']-counterpart['dd'])


def run():
    out=[];files=[]
    for venue in ('HistData','Exness'):
        for sym in scalp.SYMBOLS:
            warm=warmup(venue,sym);files.extend(warm)
            history=preceding_closes(warm)
            by_cost={c:{} for c in scalp.TARIFFS[sym]}
            for day,q in scalp.sessions(venue,sym):
                if (day+3)%7>=5:continue
                setups=candidates(day,q,history)
                for tariff,(slip,_,__,latency) in scalp.TARIFFS[sym].items():
                    answers={}
                    for rule,setup in setups.items():
                        order=execute(q,*setup,slip,latency)
                        if order:answers[rule]=order
                    by_cost[tariff][day]=answers
            for cost,trades in by_cost.items():
                for rule in ('BO5T','QI5'):
                    for dep in (0,500):
                        book,ledger=scalp.account(sorted(trades),trades,rule,sym,cost,dep)
                        rec=dict(venue=venue,asset=sym,rule=rule,cost=cost,deposit=dep,book=book)
                        if venue=='HistData':
                            path=STORE/f'scalp05/livres/{sym}_{rule}_{cost}_{dep}_audit23.json.gz'
                            rec['compare']=compare(ledger,json.loads(gzip.decompress(path.read_bytes())),book)
                        out.append(rec)
    (PUBLIC/'scalp-b.json.gz').write_bytes(gzip.compress(json.dumps(dict(rows=out,warmup=files),separators=(',',':')).encode(),mtime=0))
    print('wallets',len(out),'fills',sum(v.get('compare',{}).get('fills_matched',0) for v in out))


if __name__=='__main__':
    run()
