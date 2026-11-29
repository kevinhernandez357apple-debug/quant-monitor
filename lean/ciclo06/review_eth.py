"""Cross-check an independent M1 paper ledger, including child fills, from the official CSVs."""
import csv
import ctypes
import hashlib
import json
import math
import subprocess
import tempfile
from datetime import date, timedelta
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/CICLO-06/eth'
CODE=ROOT/'lean/ciclo06/eth_audit_wallet.cpp'
LOCAL=Path.home()/'.local/share/quant-monitor'
DAILY=LOCAL/'multiasset/eth-kraken-02/ETHUSD_1440.csv'
MINUTE=LOCAL/'ciclo06/eth/ETHUSD_1.csv'
START,END=date(2022,3,30),date(2022,4,27)
EPOCH=date(1970,1,1)
DAY=86400
SCALE=100000000
MIN_SIZE=1000000


def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()


def native_signals():
    rows=[]
    with DAILY.open() as f:
        for r in csv.reader(f):
            if float(r[5])>0:
                rows.append((int(r[0]),float(r[4])))
    closes=np.array([px for d,px in rows])
    # Explicit, normalized exponentially weighted sums, initialized by the first close.
    def exponential(n):
        alpha=2/(n+1)
        out=np.empty(len(closes)); out[0]=closes[0]
        for i,p in enumerate(closes[1:],1):
            out[i]=p*alpha+(1-alpha)*out[i-1]
        return out
    above=exponential(16)>exponential(64)
    above[:63]=False
    on=False; series={}
    for i,(clock,p) in enumerate(rows[:-2]):
        if i and above[i]==above[i-1]:on=bool(above[i])
        if i<126: goal=0.
        else:
            older=closes[i-126]
            goal=(1. if p>1.1*older else .25 if p<.9*older else .5) if on else 0.
        series[rows[i+2][0]]=(goal,clock)
    return series


def read_minutes(start,end):
    tape=[];prior=None
    with MINUTE.open('rb') as f:
        for line in f:
            t=int(line.split(b',',1)[0])
            if t>end:break
            if t<start:
                prior=line
                continue
            if not tape and prior is not None:
                tape.append(list(map(float,prior.split(b',')[:6])))
            r=list(map(float,line.split(b',')[:6]))
            if r[5]>0:tape.append(r)
    raw=np.asarray(tape)
    if raw[0,0]>=start or np.any(np.diff(raw[:,0])<=0):raise ValueError('Bad input boundary')
    return raw


def python_book(tape,targets,flows,first,cap,worst,fee,drag):
    wallet=10000.; inventory=0; units=10000.
    working=False; old_target=None; previous=None; daily=[]
    fills=[]; releases=[]; missing=0; capital=0.; turnover=0.;fees=costs=0.;buy_count=sell_count=0
    day=-1
    for stamp,op,high,low,close,volume in tape:
        here=int(stamp)//DAY-first
        if here<0:
            previous=(stamp,close,volume)
            continue
        if here!=day:
            value=targets[here]
            addition=flows[here]
            if addition:
                equity=wallet+inventory/SCALE*op*(1.-fee-drag)
                units+=addition*units/equity;wallet+=addition;capital+=addition
            if value!=old_target or addition:
                working=True
                releases.append((int(stamp),value,addition))
            old_target=value;day=here
            daily.append(None)
        last,previous_price,previous_volume=previous
        if working:
            if last+60!=stamp:
                missing+=1
            else:
                ounces=inventory/SCALE
                asset=ounces*previous_price
                delta=value*(wallet+asset)-asset
                side=1 if delta>0 else -1
                ideal=math.floor(SCALE*abs(delta)/(previous_price*(1+side*value*(fee+drag)))+1e-8)
                if side<0:
                    ideal=inventory if value==0 else min(ideal,inventory)
                permit=math.floor(SCALE*cap*previous_volume)
                available=math.floor(SCALE*cap*volume)
                size=min(ideal,permit,available)
                price=(high if side>0 else low) if worst else close
                if side>0:
                    limit=math.floor(SCALE*wallet/(price*(1+fee+drag))+1e-8)
                    size=min(size,limit)
                if side<0 and value==0 and 0<inventory-size<MIN_SIZE:
                    size=max(0,inventory-MIN_SIZE)
                working=ideal>=MIN_SIZE and size<ideal
                if size>=MIN_SIZE:
                    notional=size/SCALE*price
                    inventory+=side*size
                    wallet-=notional*(side+fee+drag)
                    fees+=notional*fee;costs+=notional*drag;turnover+=notional
                    buy_count+=side>0;sell_count+=side<0
                    fills.append([stamp,side*size,price,wallet,inventory,fees,costs])
                    if wallet<-.0001 or inventory<0 or size>permit or size>available:raise ValueError('Admission')
        mark_nav=wallet+inventory/SCALE*close*(1-fee-drag)
        daily[here]=(mark_nav/units,mark_nav,wallet,inventory/SCALE,fees,costs)
        previous=(stamp,close,volume)
    return (np.array(fills),np.array(daily),
            dict(buy_children=buy_count,sell_children=sell_count,flows_usd=capital,
                 missing_preceding_minutes_while_pending=missing,orders_released=len(releases),
                 final_cash=wallet,final_eth=inventory/SCALE,turnover=turnover,exchange_fees=fees,
                 combined_spread_impact=costs,final_nav=daily[-1][1],twr=daily[-1][0]-1))


def compare_after_calculation(inputs,calculated):
    from lean.ciclo06.eth_audit_matrix import executable
    from lean.audit05.swing import source,signal
    # Read the original signal array only after all independent wallets and fills exist.
    archive=source('Kraken','ETH')['D1']
    ref_weights=signal(archive)['EMA16C2STRENGTH']
    by_date={int(row[0]):ref_weights[i-2] for i,row in enumerate(archive) if i>=2}
    tape,targets,start,n=inputs
    expected=np.array([by_date[(start+i)*DAY] for i in range(n)])
    if not np.array_equal(targets,expected):raise ValueError('Targets differ')
    standard=executable()
    # Observational probe of the actual source: only append post-fill fields, compile outside the repository.
    # Also compare with the unmodified, uninstrumented production engine on all daily fields.
    src=CODE.read_text()
    marker='++fills;'
    if src.count(marker)!=1 or src.count('double* stat)')!=1:raise ValueError('Trace site changed')
    statements='''const int j=7*fills;
        trace[j]=t;trace[j+1]=side*size;trace[j+2]=px;trace[j+3]=cash;
        trace[j+4]=held;trace[j+5]=spent_fee;trace[j+6]=spent_impact;'''
    src=src.replace('double* stat)','double* stat,double* trace)').replace(marker,statements+'\n'+marker)
    report=[]
    with tempfile.TemporaryDirectory() as work:
        source_path=Path(work)/'emit.cpp';so=Path(work)/'emit.so'
        source_path.write_text(src)
        subprocess.run(['c++','-O3','-std=c++17','-fPIC','-shared',str(source_path),'-o',str(so)],check=True)
        collect=ctypes.CDLL(str(so)).simulate
        collect.argtypes=standard.argtypes+[np.ctypeslib.ndpointer(dtype=np.float64,flags='C_CONTIGUOUS')]
        collect.restype=ctypes.c_int
        for spec,flow,fills,days,summ in calculated:
            cap,worst,monthly=spec
            official=np.empty((n,12));obs=np.empty_like(official);a=np.zeros(9);b=np.zeros(9)
            dump=np.zeros((len(tape),7))
            args=(tape,len(tape),expected,flow,start,n,cap,.004,.001,int(worst),60)
            if standard(*args,official,a) or collect(*args,obs,b,dump):raise ValueError('Reference replay failed')
            if not np.array_equal(official,obs) or not np.array_equal(a,b):raise ValueError('Trace modifies result')
            c=int(obs[-1,9])
            if c!=len(fills):raise ValueError('Fill count')
            dx=np.abs(fills-dump[:c]).max(axis=0)
            if dx[0] or dx[1] or dx[2] or dx[4] or dx[3]>1e-6 or max(dx[5:])>1e-6:
                raise ValueError(('Child fill mismatch',dx))
            daily_error=np.max(np.abs(days-official[:,[0,1,2,3,6,7]]),axis=0)
            if max(daily_error)>1e-6:raise ValueError('Daily balance or costs')
            if not summ['buy_children'] or not summ['sell_children']:raise ValueError('Both directions required')
            report.append(dict(annualization='none for sample audit',cap=cap,adverse_price=worst,monthly=monthly,
                               **summ,matched_fills=c,worst_child_time_diff_seconds=dx[0],max_signed_lot_diff=dx[1],
                               max_child_price_diff=dx[2],max_cash_diff_usd=dx[3],max_child_inventory_diff_lots=dx[4],
                               max_accumulated_exchange_fee_diff=dx[5],max_accumulated_drag_diff=dx[6],
                               max_daily_error_all_fields=max(daily_error)))
    return report


def main():
    proof=json.loads((OUT/'fonti.json').read_bytes())
    if sha(DAILY)!=proof['daily_sha256'] or sha(MINUTE)!=proof['sha256']:raise ValueError('Kraken CSV mismatch')
    days=(END-START).days+1
    start=(START-EPOCH).days
    signal=native_signals()
    times=[(start+i)*DAY for i in range(days)]
    weights=np.array([signal[t][0] for t in times])
    tape=read_minutes(times[0],times[-1]+DAY-1)
    calculated=[]
    for cap in (.001,.01):
        for worst in (False,True):
            for monthly in (0,500):
                flow=np.array([float(monthly) if i and (START+timedelta(days=i)).day==1 else 0.
                               for i in range(days)])
                fills,path,info=python_book(tape,weights,flow,start,cap,worst,.004,.001)
                calculated.append(((cap,worst,monthly),flow,fills,path,info))
    rows=compare_after_calculation((tape,weights,start,days),calculated)
    out=dict(interval=[str(START),str(END)],days=days,rule='EMA16C2STRENGTH',venue='Kraken ETH/USD spot',
             choice='Directed accounting audit, not a performance test: continuous 29 UTC days spanning an entry, a cash contribution while long and an exit. No prior simulated fills, gains or quantities used to choose sizes.',
             prices='Distinct raw ETH/USD D1 and M1 CSV reads. D1 weights use a separately implemented 16/64 EMA, two consecutive closes, 126-observation strength and two-session lag. Minute lot sizes recomputed from cash/holdings, submitted using previous close and volume, filled subject to current minute volume and spendable cash.',
             inputs_sha256={'daily':proof['daily_sha256'],'minute':proof['sha256'],'wallet':sha(CODE),
                            'independent':sha(Path(__file__))},positive_volume_minutes=len(tape)-1,
             common_signal_days=days,signal_transitions=[dict(date=str(START+timedelta(days=i)),w=float(weights[i]),
                    previous_signal_close=str(EPOCH+timedelta(days=signal[times[i]][1]//DAY)))
                    for i in range(days) if not i or weights[i]!=weights[i-1]],
             cases=rows,total_matched_children=sum(x['matched_fills'] for x in rows),
             limitation='Tests deterministic modeled capacity on the same exchange data, not a new liquidity feed. A share of printed minute volume need not have been available to the hypothetical order. Spread, queue position, hidden depth, cross-venue liquidity and market response to the order are unobserved. Reference clock is minute start in the trace; simulated price is only known at minute end. Counts repeat portions of the same path across scenarios.')
    (OUT/'controllo-campione.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':
    main()
