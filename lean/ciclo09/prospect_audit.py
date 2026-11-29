"""Read-only, cutoff-censored revaluation of actual minute snapshots."""
from bisect import bisect_left
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal,ROUND_DOWN
from hashlib import sha256
from statistics import mean,median
from pathlib import Path
import gzip,json,sqlite3,zlib
from contextlib import closing
from .prospect_plan import ROOT,OUT,SPEC,STORE,PARENT,sha,iso
from lean.ciclo08.forward import verified,replay as original
from lean.multi03.core import save

D=Decimal;FEE=D('.008');SIZES=(100,1000,10000)
def parse(p):return json.loads(Path(p).read_bytes())
def serial(obj):
    if isinstance(obj,dict):return {str(k):serial(v) for k,v in obj.items()}
    if isinstance(obj,(tuple,list)):return [serial(v) for v in obj]
    return float(obj) if isinstance(obj,D) else obj

def strip_ranges(indices):
    groups=[]
    for x in indices:
        if groups and x==groups[-1][1]+1:groups[-1][1]=x
        else:groups.append([x,x])
    return [[iso(a*60),iso(b*60),b-a+1] for a,b in groups]

def midpoint(book):return (D(book['bids'][0][0])+D(book['asks'][0][0]))/2

def imbalance(book):
    a,b=D(book['asks'][0][1]),D(book['bids'][0][1]);return (b-a)/(b+a)

def leg(book,side,budget,terms,part):
    unit=D(1).scaleb(-int(terms['lot_decimals']));qty=usd=D(0)
    remaining=budget/(1+FEE) if side=='asks' else budget
    for ps,qs,_ in book[side]:
        p=D(ps);depth=D(qs)*part
        requested=remaining/p if side=='asks' else remaining
        take=min(depth,requested).quantize(unit,rounding=ROUND_DOWN)
        qty+=take;usd+=take*p;remaining-=take*p if side=='asks' else take
        if not remaining:break
    return dict(qty=qty,usd=usd,fee=usd*FEE,remaining=remaining,
                valid=qty>=D(terms['ordermin']) and usd>=D(terms['costmin']))

def trade(buy,sell,size,terms,part):
    entry,exit_=buy['book'],sell['book'];m0=midpoint(entry);m1=midpoint(exit_);unit=D(1).scaleb(-int(terms['lot_decimals']))
    a=leg(entry,'asks',D(size),terms,part)
    if not a['valid']:return dict(status='below_minimum')
    b=leg(exit_,'bids',a['qty'],terms,part)
    if not b['valid'] or b['remaining']>0:return dict(status='exit_depth_or_minimum',remaining=b['remaining'])
    q=a['qty'];f=a['fee']+b['fee'];sa=D(entry['asks'][0][0]);bb=D(exit_['bids'][0][0]);spread=q*(sa-m0+m1-bb)
    impact=a['usd']-q*sa+q*bb-b['usd'];gross=q*(m1-m0);net=b['usd']-a['usd']-f
    if abs(gross-spread-impact-f-net)>D('.0000001'):raise ArithmeticError('Costs')
    capital=a['usd']+a['fee'];scale=q*m0
    return dict(status='priced',net=net,gross=gross,fees=f,spread=spread,depth_impact=impact,qty=q,
                fraction_used=capital/D(size),clipped=a['remaining']>=unit*sa,entry=buy['slot'],exit=sell['slot'],
                actual_hold_seconds=sell['received']-buy['received'],pre_cost_bp=gross/scale*10000,cost_bp=(spread+impact+f)/scale*10000,
                net_bp=net/scale*10000,return_on_initial_bp=net/D(size)*10000)

def recheck_outcome(actual,computed):
    if actual['status']!=computed['status']:return 'status'
    if computed['status']=='priced':
        if actual['clipped']!=computed['clipped']:return 'clipping'
        for key in ('net','gross','fees','spread','depth_impact','qty','fraction_used'):
            if abs(float(actual[key])-float(computed[key]))>max(1e-8,abs(float(computed[key]))*1e-9):return key
    return None

def events_on(rows):
    sig=[];until=-1
    for t,r in sorted(rows.items()):
        if t>until and imbalance(r['book'])>=D('.60'):sig.append(t);until=t+6
    return sig

def cumulative(signals,series,first,last,initial,terms):
    if not series:return dict(status='no_valid_snapshots')
    start=min(series);finish=max(series);cash=D(initial);qty=D(0);origin=None;rounds=0;normal=True;unresolved=None
    due_in={s+1:s for s in signals};due_out={s+6:s for s in signals}
    for slot in range(first,last+1):
        if slot in due_out and origin==due_out[slot]:
            if slot not in series:
                normal=False;unresolved='missing_exit_slot';break
            b=leg(series[slot]['book'],'bids',qty,terms,D('.10'))
            if not b['valid'] or b['remaining']:
                normal=False;unresolved='insufficient_observed_exit_depth';break
            qty-=b['qty'];cash+=b['usd']-b['fee'];origin=None;rounds+=1
        if slot in due_in:
            if slot not in series:
                normal=False;unresolved='missing_entry_slot';break
            a=leg(series[slot]['book'],'asks',cash,terms,D('.10'))
            if a['valid']:qty=a['qty'];cash-=a['usd']+a['fee'];origin=due_in[slot]
        if origin is not None and slot not in series:
            normal=False;unresolved='missing_while_open';break
    if not normal:return dict(status=unresolved,closed=rounds,final=None,pending_at_cutoff=bool(origin is not None))
    if qty:
        liquidation=leg(series[finish]['book'],'bids',qty,terms,D('.10'))
        nav=cash+liquidation['usd']-liquidation['fee'] if liquidation['valid'] and liquidation['remaining']==0 else None
    else:nav=cash
    return dict(status='marked_open' if qty else 'flat',final=nav,cash=cash,qty=qty,closed=rounds,
                pending_at_cutoff=any(s+1>last for s in signals),entry_signal_for_open=origin,mark_slot=finish,cash_control=D(initial))

def view(group):
    resolved=[v for v in group if v['status']=='priced']
    def avg(k):return mean(v[k] for v in resolved) if resolved else None
    return dict(status=dict(Counter(v['status'] for v in group)),n=len(resolved),wins=sum(v['net']>0 for v in resolved),losses=sum(v['net']<0 for v in resolved),
                gross_usd_mean=avg('gross'),net_usd_mean=avg('net'),net_usd_sum=sum((v['net'] for v in resolved),D(0)),
                fees_usd_mean=avg('fees'),spread_usd_mean=avg('spread'),depth_usd_mean=avg('depth_impact'),
                gross_bp_mean=avg('pre_cost_bp'),cost_bp_mean=avg('cost_bp'),net_bp_mean=avg('net_bp'),mean_entry_deployment=avg('fraction_used'),
                entry_clipped=sum(v['clipped'] for v in resolved),mean_seconds=avg('actual_hold_seconds'))

def audit(asset,received,signals_db,first,last,contract):
    usable={};reject={};rxhash=sha256();aged=[]
    for asset_name,t,recv,elapsed,isvalid,reason,remote_hash,encoded in received:
        rxhash.update(json.dumps([asset_name,t,recv,elapsed,isvalid,reason,remote_hash,sha256(encoded or b'').hexdigest()],separators=(',',':')).encode())
        if not isvalid:reject[t]=reason;continue
        book=json.loads(zlib.decompress(encoded))
        if len(remote_hash)!=64 or int(recv)//60!=t or recv%60>30 or elapsed>5:raise ValueError(('Chronology',asset,t))
        verified({asset:book},recv)
        usable[t]=dict(slot=t,received=recv,book=book);aged.extend([recv-int(book[k][0][2]) for k in ('bids','asks')])
    signals=events_on(usable)
    if signals!=[r[0] for r in signals_db]:raise ValueError(('Event ledger mismatch',asset,signals,[r[0] for r in signals_db]))
    db_events={slot:(resolved,payload) for slot,resolved,payload in signals_db}
    asc=sorted(usable);clock=[usable[s]['received'] for s in asc];cases=[];events=[];cross=0
    def after(min_time):
        k=bisect_left(clock,min_time)
        return asc[k] if k<len(clock) and clock[k]-min_time<=90 else None
    for t in signals:
        metadata=dict(asset=asset,signal_minute=t,signal_utc=iso(t*60),received_utc=iso(usable[t]['received']),imbalance=imbalance(usable[t]['book']))
        chosen={}
        if t+6>last:status='pending_at_cutoff'
        elif any(s not in usable for s in range(t+1,t+7)):status='unpriced_missing_slot'
        else:
            status='complete';chosen['base']=(t+1,t+6);chosen['depth3']=chosen['base']
            for extra in (30,90):
                a,b=[after(usable[s]['received']+extra) for s in chosen['base']]
                if a is not None and b is not None and a<b and all(k in usable for k in range(a,b+1)):
                    chosen['lag'+str(extra)]=(a,b)
        metadata['base_status']=status;events.append(metadata)
        historical=db_events[t][1]
        reported=json.loads(historical) if historical else None
        if t+6<=last and reported and reported['status']!=status:raise ValueError(('Stored status',asset,t))
        for tag in ('base','depth3','lag30','lag90'):
            for size in SIZES:
                if tag in chosen:
                    a,b=chosen[tag];e=trade(usable[a],usable[b],size,contract,D('.03') if tag=='depth3' else D('.1'))
                    if tag=='base':
                        official=original(usable[a]['book'],usable[b]['book'],size,contract)
                        diff=recheck_outcome(official,e)
                        if diff:raise ValueError(('Independent ledger vs kernel',asset,t,diff))
                        if reported:
                            diff=recheck_outcome(reported['wallets'][str(size)],e)
                            if diff:raise ValueError(('Vs stored outcome',asset,t,diff))
                            cross+=1
                else:e=dict(status=status if status!='complete' else 'missing_or_censored_delay_window')
                e.update(asset=asset,signal=t,scenario=tag,size=size);cases.append(e)
    agg={};bench={}
    for n in SIZES:
        base={v['signal']:v for v in cases if v['scenario']=='base' and v['size']==n and v['status']=='priced'}
        for tag in ('base','lag30','lag90','depth3'):
            sample=[v for v in cases if v['scenario']==tag and v['size']==n];partial=view(sample)
            match=[v for v in sample if v['status']=='priced' and v['signal'] in base]
            partial['paired_primary_mean_usd']=mean(base[v['signal']]['net'] for v in match) if match else None
            partial['paired_difference_mean_usd']=mean(v['net']-base[v['signal']]['net'] for v in match) if match else None
            partial['interval_overlaps_peer']=sum(v['entry']<=prev['exit'] for prev,v in zip(match,match[1:]))
            agg.setdefault(tag,{})[n]=partial
        if usable:
            control=trade(usable[min(usable)],usable[max(usable)],n,contract,D('.10'))
            bench[n]=dict(spot_entry_utc=iso(usable[min(usable)]['received']),spot_exit_utc=iso(usable[max(usable)]['received']),
                cash_final=n,passive=control,passive_final=D(n)+control['net'] if control['status']=='priced' else None,
                chronological=cumulative(signals,usable,first,last,n,contract))
    slots=[r[1] for r in received];absent=sorted(set(range(first,last+1))-set(slots))
    days={datetime.fromtimestamp(t*60,timezone.utc).date().isoformat() for t in range(first,last+1)}
    daily={dt:{size:sum(c['scenario']=='base' and c['status']=='priced' and c['size']==size and
                               iso(usable[c['exit']]['received'])[:10]==dt for c in cases) for size in SIZES} for dt in sorted(days)}
    valid=[r[2] for r in received if r[4]]
    return dict(asset=asset,expected_minutes=last-first+1,receipts=len(slots),usable=len(usable),coverage=len(usable)/(last-first+1),
        received_window_s=max(valid)-min(valid) if valid else None,first_received_utc=iso(min(valid)) if valid else None,last_received_utc=iso(max(valid)) if valid else None,
        missed=len(absent),rejected=len(reject),reasons=dict(Counter(reject.values())),missing_ranges=strip_ranges(absent),rejected_ranges=strip_ranges(sorted(reject)),
        deterministic_receipt_sha=rxhash.hexdigest(),stored_http_sha_verified_from_bytes=False,
        mean_age_top_seconds=mean(aged) if aged else None,max_age_top_seconds=max(aged,default=None),accepted_payloads_validated=len(usable),signal_n=len(signals),
        signal_status=dict(Counter(r['base_status'] for r in events)),events=events,comparisons=agg,daily_closed=daily,benchmarks=bench,
        crosschecked_stored_accounts=cross,simulated_positions_only=True,broker_fills_documented=0,inference_gate_met=False),cases


def run():
    cfg=parse(SPEC)
    if cfg['code']!=sha(Path(__file__)) or cfg['protocol08']!=sha(PARENT) or cfg['collector_code']!=sha(ROOT/'lean/ciclo08/forward.py'):raise ValueError('Frozen artifacts changed')
    cutoff=datetime.fromisoformat(cfg['cutoff_exclusive_utc']).timestamp();last=cfg['last_slot_allowed']
    parent=parse(PARENT);first=int(datetime.fromisoformat(parent['registered_utc']).timestamp())//60+1
    contracts=parse(STORE/'contratti.json')
    if datetime.fromisoformat(contracts['observed']).timestamp()>=cutoff:raise ValueError('Terms only available after cutoff')
    assets={};log=[]
    with closing(sqlite3.connect((STORE/'l2.sqlite3').as_uri()+'?mode=ro',uri=True,timeout=5)) as db:
        db.execute('pragma query_only=true');db.execute('begin')
        if db.execute("select value from meta where key='protocol'").fetchone()[0]!=sha(PARENT):raise ValueError('Collector registration differs')
        for asset in ('BTC','ETH'):
            receipts=db.execute('select * from sampling where asset=? and slot between ? and ? and received<? order by slot',(asset,first,last,cutoff)).fetchall()
            events=db.execute('select signal,resolved,outcome from event where asset=? and signal between ? and ? order by signal',(asset,first,last)).fetchall()
            assets[asset],cases=audit(asset,receipts,events,first,last,contracts['assets'][asset]);log+=cases
    path=OUT/'eventi.json.gz';save(path,serial(log))
    doc=dict(completed_utc=iso(datetime.now(timezone.utc).timestamp()),cutoff_exclusive=cfg['cutoff_exclusive_utc'],first_scheduled_utc=iso(first*60),
        decision_scope='Prospective receipts under frozen C08 primary; C09 latency and depth sensitivity selected after earlier public checkpoints and preregistered before this computation. Short partial day, no daily run rate inferred.',
        contracts=contracts['assets'],terms_fingerprint=sha(STORE/'contratti.json'),protocol_sha=sha(SPEC),event_export_sha=sha(path),assets=assets)
    save(OUT/'risultati.json',serial(doc))
    for asset,stats in assets.items():
        print(asset,stats['receipts'],stats['usable'],stats['signal_status'],stats['comparisons']['base'][1000],flush=True)

if __name__=='__main__':run()
