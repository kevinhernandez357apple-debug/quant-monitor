"""Run independent wallets at each registered capital, cap, fee and cash flow."""
import argparse,gzip,hashlib,json,os
from datetime import date,timedelta,datetime,timezone
from pathlib import Path
from functools import lru_cache
import numpy as np
from scipy.optimize import brentq
from lean.multi03.core import recovery,save
from .metrics import summarize
from .swing_data import CACHE,OUT,digest,minute,bars_from_minute,source_receipts
from .swing_rules import RULES,PARENT,signals
from .swing_books import DAY,EPOCH,crypto,equity,equity_data

PROJECT='SWING-01'
PLAN=json.loads((OUT/'prereg.json').read_bytes())
META={'ETH':'Kraken ETH/USD spot','BTC':'Kraken BTC/USD spot','QQQ':'Invesco QQQ ETF','SPY':'SPDR SPY ETF','VT':'Vanguard Total World Stock ETF','GOLD_ETC':'Xetra-Gold 4GLD.DE ETC'}
OUTCACHE=CACHE/'books';OUTCACHE.mkdir(exist_ok=True)
LOGS=CACHE/'fills';LOGS.mkdir(exist_ok=True)
RUN_HASH=hashlib.sha256(''.join(digest(Path(__file__).with_name(n)) for n in ('swing_rules.py','swing_books.py','swing_wallet.cpp','swing_run.py','swing_data.py','metrics.py')).encode()).hexdigest()


def pack(p):return json.loads(gzip.decompress(p.read_bytes()))


def stamps(lo,hi):
    n=(hi-lo).days+1;return [lo+timedelta(days=i) for i in range(n)]


def regimes(bars,dates):
    axis=np.array([(d-EPOCH).days*DAY for d in dates])
    # Same regime across intraday rules and daily accounts for a given asset.
    idx=np.searchsorted(bars[:,0],axis,side='left')-1
    if idx.min()<126:raise ValueError('126-day market regime warm-up')
    ch=bars[idx,4]/bars[idx-126,4]-1
    return np.where(ch>.1,1,np.where(ch<-.1,-1,0))


def phase_book(daily,state,initial,flow):
    x=daily[:,1];lr=np.log(x/np.r_[1.,x[:-1]])
    pnl=daily[:,0]-np.r_[initial,daily[:-1,0]]-flow
    orders=np.diff(daily[:,10],prepend=0)
    out={}
    for label,phase in [('bull',1),('bear',-1),('sideways',0)]:
        test=state==phase;n=test.sum()
        out[label]=dict(days=int(n),usd=float(pnl[test].sum()),log_return=float(lr[test].sum()),exposure=float(np.mean(daily[test,6])) if n else None,
            flat_days=int(np.count_nonzero(daily[test,3]==0)),fills=int(orders[test].sum()))
    shift=np.flatnonzero(state[1:]!=state[:-1])+1
    # Do not double count between windows: stop at next classification change after a transition.
    for name,when in [('change_5d',shift),('recovery_20d',shift[(state[shift]==1)&(state[shift-1]!=1)])]:
        flag=np.zeros(len(state),bool)
        for i in when:
            j=shift.searchsorted(i+1);end=shift[j] if j<len(shift) else len(state)
            flag[i:min(end,i+(5 if name=='change_5d' else 20))]=True
        out[name]=dict(observed_transitions=len(when),days=int(flag.sum()),usd=float(pnl[flag].sum()),log_return=float(lr[flag].sum()),fills=int(orders[flag].sum()))
    return out


def xirr(dates,flows,initial,final):
    ages=(len(dates)-np.r_[0,np.flatnonzero(flows)])/365.25
    money=np.r_[initial,flows[flows>0]]
    return float(np.expm1(brentq(lambda r:float(money@np.exp(np.clip(ages*r,-700,700))-final),-50,50)))


def key(asset,tf,rule,lo,hi,initial,monthly,fee,cap):
    return '|'.join(map(str,(PROJECT,asset,tf,rule,lo,hi,initial,monthly,fee,cap)))


def run(asset,tf):
    crypto_asset=asset in ('ETH','BTC')
    if crypto_asset:
        tape=minute(asset)
        bars,starts=bars_from_minute(tape,DAY if tf=='D1' else 14400)
        ptr=np.r_[starts,len(tape)].astype(np.int64);reg_bars=bars if tf=='D1' else bars_from_minute(tape,DAY)[0]
    else:
        bars=equity_data(asset)[0];reg_bars=bars
    native=signals(bars,tf,asset)
    if set(native)!=set(RULES):raise ValueError('Rules')
    for cut in (len(bars)//2,3*len(bars)//4):
        prefix=signals(bars[:cut],tf,asset)
        if any(not np.array_equal(v[:cut],prefix[k]) for k,v in native.items()):raise ValueError('Lookahead')
    safe={k:np.r_[1. if k=='PAC' else 0.,w[:-1]] for k,w in native.items()}
    rows=[];curves={};logs={}
    for period in PLAN['periods']:
        lo,hi=map(date.fromisoformat,period);dates=stamps(lo,hi);names=list(map(str,dates));days=np.array([(d-EPOCH).days for d in dates])
        mask=np.isin(days,np.unique(bars[:,0]//DAY))
        ph=regimes(reg_bars,dates);n=len(dates)
        years=np.array([d.year for d in dates]);cuts=np.r_[np.flatnonzero(np.diff(years)),n-1]
        for initial in PLAN['initial']:
            for monthly in PLAN['monthly']:
                flow=np.array([monthly if d.day==1 and i else 0. for i,d in enumerate(dates)],float)
                for cost in PLAN['tariff']:
                    for cap in (PLAN['cap'] if crypto_asset else [None]):
                        snapshot={};saved={}
                        capture=initial==10000 and monthly==0 and cost=='base' and (cap is None or cap==PLAN['reference_cap'])
                        for rule in RULES:
                            ident=key(asset,tf,rule,lo,hi,initial,monthly,cost,cap)
                            if crypto_asset:
                                r,day,closed,fill=crypto(asset,tape,bars,ptr,safe[rule],lo,hi,initial,flow,cap,cost,capture)
                            else:r,day,closed,fill=equity(asset,bars,safe[rule],lo,hi,initial,flow,cost,capture)
                            gap=np.max(np.abs(day[:,0]-(initial+flow.cumsum()+day[:,4]+day[:,5])))
                            if gap>max(1e-5,1e-8*day[:,0].max()):raise ValueError(('P&L reconciliation',ident,gap))
                            nav=day[:,0];idx=day[:,1]
                            ann=idx[cuts]/np.r_[1.,idx[cuts[:-1]]]-1
                            dd,dd_duration,under,uw=recovery(idx)
                            r.update(id=ident,asset=asset,rule=rule,timeframe=tf,venue='Kraken' if crypto_asset else ('XETRA' if asset=='GOLD_ETC' else 'US ETF market'),product=META[asset],
                                start=str(lo),end=str(hi),initial=initial,monthly=monthly,cost=cost,cap=cap,
                                is_passive=rule=='PAC',final=float(nav[-1]),deposited=float(initial+flow.sum()),twr=float(idx[-1]-1),
                                cagr=float(idx[-1]**(365.25/n)-1),xirr=xirr(dates,flow,initial,nav[-1]),dd=dd,dd_recovery_days=dd_duration,unrecovered_at_end=under,
                                longest_underwater_days=uw,annual=dict(zip(map(str,years[cuts]),map(float,ann))),positions_final=day[-1,3],realized_net=day[-1,4],unrealized_net=day[-1,5],
                                max_reconciliation_usd=float(gap),exposure=float(day[:,6].mean()),daily=summarize(names,nav,flow,initial,mask,closed),
                                flow_dates=[names[j] for j in np.flatnonzero(flow)],regimes=phase_book(day,ph,initial,flow),cost_split_note='ETF assumed all-in trade tariff; no independent opening quote.' if not crypto_asset else 'Fee and execution allowance charged separately, slippage signed vs prior tradable minute. Do not add signed slippage to already marked P&L.')
                            snapshot[rule]=r
                            if capture:
                                saved[rule]=nav.copy()
                                export=LOGS/(hashlib.sha256(ident.encode()).hexdigest()+'.json.gz');save(export,fill.tolist())
                                logs[ident]=dict(sha=digest(export),fills=len(fill))
                        p=snapshot['PAC']
                        for rule,r in snapshot.items():
                            parents=([PARENT[rule]] if rule in PARENT else [])+({'BLEND':['EMA16'],'EMAVOL':['PACVOL']}.get(rule,[]))
                            r.update(own_final=p['final'],own_cagr=p['cagr'],own_id=p['id'],parent={k:dict(id=snapshot[k]['id'],cagr=snapshot[k]['cagr'],final=snapshot[k]['final']) for k in parents})
                            full=[str(y) for y in range(lo.year,hi.year+1) if lo<=date(y,1,1) and date(y,12,31)<=hi]
                            d=[r['annual'][y]-p['annual'][y] for y in full];r.update(years_won=sum(x>1e-10 for x in d),years_lost=sum(x< -1e-10 for x in d),years_total=len(d),worst_annual_gap_pp=100*min(d))
                            rows.append(r)
                            if capture:curves[r['id']]=dict(dates=names,nav=saved[rule].tolist(),own_nav=saved['PAC'].tolist())
            print(asset,tf,str(lo),initial,len(rows),flush=True)
        # Frozen per-period checkpoints survive restarts of unrelated workers.
        suffix=f'{asset}-{tf}-{lo.year}'
        for k,v in [('accounts',rows),('curves',curves),('logs',logs)]:save(OUTCACHE/(suffix+'-'+k+'.json.gz'),v)
        save(OUTCACHE/(suffix+'-receipt.json'),dict(code_sha=RUN_HASH,prereg=digest(OUT/'prereg.json'),n=len(rows)))
        rows=[];curves={};logs={}


def check_inputs():
    if source_receipts()!=PLAN['data'] or digest(Path(__file__).with_name('swing_rules.py'))!=PLAN['rules_sha']:
        raise ValueError('Preregistered input drift')


def merge():
    rows=[];curves={};logs={};periods=PLAN['periods']
    for a,tfs in [('ETH',('D1','H4')),('BTC',('D1','H4')),('QQQ',('D1',)),('SPY',('D1',)),('VT',('D1',)),('GOLD_ETC',('D1',))]:
        for tf in tfs:
            for lo,_ in periods:
                prefix=f'{a}-{tf}-{lo[:4]}-'
                rec=json.loads((OUTCACHE/(prefix+'receipt.json')).read_bytes())
                if rec['code_sha']!=RUN_HASH or rec['prereg']!=digest(OUT/'prereg.json'):raise ValueError('Stale cache')
                rows.extend(pack(OUTCACHE/(prefix+'accounts.json.gz')))
                curves.update(pack(OUTCACHE/(prefix+'curves.json.gz')));logs.update(pack(OUTCACHE/(prefix+'logs.json.gz')))
    if len({r['id'] for r in rows})!=len(rows):raise ValueError('Duplicates')
    for k,v in [('accounts',rows),('curves',curves),('ordini-ricevute',logs)]:save(OUT/(k+'.json.gz'),v)
    save(OUT/'esecuzione.json',dict(utc=datetime.now(timezone.utc).isoformat(),code=RUN_HASH,spec=digest(OUT/'prereg.json'),independent_wallet_inputs=[1000,5000,10000,25000],
        accounts=len(rows),curves=len(curves),data=PLAN['data'],max_identity_gap=max(r['max_reconciliation_usd'] for r in rows)))
    print('merged',len(rows),len(curves),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('group',choices=['ETH','BTC','ETF','merge']);args=parser.parse_args()
    check_inputs()
    if args.group=='merge':merge()
    elif args.group=='ETF':
        for a in ('QQQ','SPY','VT','GOLD_ETC'):run(a,'D1')
    else:
        for tf in ('D1','H4'):run(args.group,tf)
