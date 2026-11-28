"""Replay the two indicators on ordered XAUUSD M15 bars. All timestamps are UTC."""
import argparse
from collections import deque
from datetime import datetime, timezone
import gzip
import json
import math
from pathlib import Path
from statistics import median

NAMES = ("A", "B", "C", "D", "E")
TICK = 0.001
MAX_GAP = 5 * 86400


def load_rows(path):
    opener = gzip.open if str(path).endswith(".gz") else open
    with opener(path, "rt") as stream:
        rows = json.load(stream)
    assert all(r[0] % 900 == 0 and r[3] <= min(r[1], r[4]) <= max(r[1], r[4]) <= r[2] for r in rows)
    assert all(a[0] < b[0] for a, b in zip(rows, rows[1:]))
    return rows


def wma(values, length):
    queue = deque()
    total = weighted = 0.0
    for value in values:
        if value is None:
            yield None
            continue
        if len(queue) == length:
            weighted -= total
            total -= queue.popleft()
        queue.append(value)
        total += value
        weighted += len(queue) * value
        yield weighted / (length * (length + 1) / 2) if len(queue) == length else None


def oracle_momentum(closes):
    differences = [None if i < 50 else p - closes[i-50] for i, p in enumerate(closes)]
    hull_input = [2*f-s if s is not None else None for f,s in zip(wma(differences,25),wma(differences,50))]
    return list(wma(hull_input,7))


def point_features(rows, *, momentum=None):
    closes = [r[4] for r in rows]
    if momentum is None:
        momentum = oracle_momentum(closes)
    trend = 0
    average = atr = bands = None
    true_ranges = deque(maxlen=70)
    volatilities = deque(maxlen=210)
    baseline_sum = 0.0
    features = []
    for i, row in enumerate(rows):
        close = row[4]
        baseline_sum += close
        if i >= 960:
            baseline_sum -= closes[i-960]
        prev = closes[max(0,i-1)]
        true_ranges.append(max(row[2]-row[3],abs(row[2]-prev),abs(row[3]-prev)))
        if i >= 34:
            price = 2*close-closes[i-34]
            average = price if average is None else average+(2/71)*(price-average)
        if i >= 69:
            atr = sum(true_ranges)/70 if atr is None else atr+(true_ranges[-1]-atr)/70
            volatilities.append(atr)
            width = 1.2*max(volatilities)
            upper, lower = average+width, average-width
            if bands is not None:
                if prev <= bands[0] and close > upper:
                    trend = 1
                elif prev >= bands[1] and close < lower:
                    trend = -1
            bands = upper,lower
        mom = momentum[i]
        if i < 110:
            features.append(None)
            continue
        slope = mom - momentum[i-2]
        prior_slope = momentum[i-1] - momentum[i-3]
        side_a = 1 if trend==1 and mom>0 else -1 if trend==-1 and mom<0 else 0
        side_b = 1 if trend==1 and slope>0 else -1 if trend==-1 and slope<0 else 0
        turn = 1 if slope>0 and prior_slope<=0 and mom<0 else -1 if slope<0 and prior_slope>=0 and mom>0 else 0
        side_c = turn if turn==trend else 0
        side_d = side_a if side_a==side_b else 0
        side_e = side_c if i >= 959 and side_c*(close-baseline_sum/960)>0 else 0
        stop_distance=max(1,math.floor(2.5*atr/TICK+.5))*TICK
        features.append(((side_a,side_b,side_c,side_d,side_e),trend,turn,stop_distance))
    return features


def segments(rows):
    first = 0
    for i in range(1,len(rows)):
        if rows[i][0]-rows[i-1][0] > MAX_GAP:
            yield rows[first:i]
            first = i
    yield rows[first:]


def simulate(parts, rule, start, end, model):
    index=NAMES.index(rule)
    cost = {"base":.25,"stress":.50,"bidask":.05}[model]
    trades=[]
    position=0
    realized=peak=drawdown=0.0

    def mark(equity):
        nonlocal peak,drawdown
        peak=max(peak,equity)
        drawdown=max(drawdown,peak-equity)

    def finish(t, price, reason):
        nonlocal position,realized
        pnl=position*(price-fill)-2*cost
        trades.append((entry_t,t,position,fill,price,pnl,reason))
        realized+=pnl
        mark(realized)
        position=0

    for bars,features in parts:
        pending=None
        last=None
        for i,row in enumerate(bars):
            t,bid,hi,lo,cl=row[:5]
            if t < start or i<499: continue
            if t >= end: break
            if model=="bidask":
                ask,ask_high,_,ask_cl=row[5:9]
            else:
                ask,ask_high,ask_cl=bid,hi,cl
            if pending is not None:
                side,distance=pending
                if position:
                    finish(t, bid if position==1 else ask, "inversione" if side else "uscita")
                if side:
                    position,entry_t,fill=side,t,(ask if side==1 else bid)
                    stop=fill-side*distance
                    mark(realized-cost)
                pending=None
            if position==1 and lo<=stop:
                finish(t,min(bid,stop),"stop")
            elif position==-1 and ask_high>=stop:
                finish(t,max(ask,stop),"stop")
            if position:
                mark(realized + position*((cl if position==1 else ask_cl)-fill)-2*cost)
            current,trend,turn,distance=features[i]
            signal=current[index]
            if rule not in ("C","E") and signal==features[i-1][0][index]: signal=0
            if signal and signal!=position:
                pending=signal,distance
            elif position:
                if rule in ("C","E"):
                    should_exit=trend==-position or turn==-position
                else:
                    should_exit=(current[0] if rule=="D" else current[index])!=position
                if should_exit:pending=0,0
            last=t+900,cl,ask_cl
        if position and last:
            finish(last[0],last[1] if position==1 else last[2],"fine periodo")
    gains=sum(r[5] for r in trades if r[5]>0)
    losses=-sum(r[5] for r in trades if r[5]<0)
    return {
        "trades":len(trades),"long":sum(r[2]==1 for r in trades),"wins":sum(r[5]>0 for r in trades),
        "pnl":round(realized,3),"dd":round(drawdown,3),"pf":round(gains/losses,3) if losses else None,
        "ratio":realized/drawdown if drawdown else 0,
    },trades


def epoch(year):
    return int(datetime(year,1,1,tzinfo=timezone.utc).timestamp())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prices",type=Path)
    parser.add_argument("--period",choices=["train","test"],required=True)
    parser.add_argument("--rule",choices=NAMES)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--trades",type=Path)
    parser.add_argument("--single-price", action="store_true",help="Candele OHLC da una sola fonte senza spread storico")
    args=parser.parse_args()
    if args.period=="test" and not args.rule:parser.error("Congelare la regola da train prima di test.")
    rows=load_rows(args.prices)
    parts=[(block,point_features(block)) for block in segments(rows)]
    all_stats={}
    ledgers={}
    if args.period=="train":
        scores={}
        for rule in NAMES:
            stats={str(y):simulate(parts,rule,epoch(y),epoch(y+1),"base")[0] for y in (2022,2023,2024)}
            all_stats[rule]=stats
            eligible=sum(s["trades"] for s in stats.values())>=100 and sum(s["pnl"]>0 for s in stats.values())>=2
            scores[rule]=(int(eligible),median(s["ratio"] for s in stats.values()))
        winner=max(NAMES,key=scores.get)
        all_stats.update(winner=winner,scores=scores)
    else:
        for y in (2025,2026):
            if not any(epoch(y)<=r[0]<epoch(y+1) for r in rows):continue
            for model in (("base","stress") if args.single_price else ("base","stress","bidask")):
                key=f"{y}-{model}"
                all_stats[key],ledgers[key]=simulate(parts,args.rule,epoch(y),epoch(y+1),model)
        all_stats["rule"]=args.rule
        all_stats["last_bar_utc"]=datetime.fromtimestamp(rows[-1][0],timezone.utc).isoformat()
        if args.trades:args.trades.write_text(json.dumps(ledgers,separators=(",",":")))
    args.output.write_text(json.dumps(all_stats,indent=2)+"\n")
    print(json.dumps(all_stats,indent=2))


if __name__=="__main__":
    main()
