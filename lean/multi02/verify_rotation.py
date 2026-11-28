"""Independent two-leg replication, restricted to the two VT/Xetra-Gold candidate families.

Uses Decimal, a calendar of actual fills, raw frozen CSV inputs, and no imports
from the research simulator. Covers the common comparison window.
"""
import argparse
from bisect import bisect_left, bisect_right
import csv
from datetime import date, timedelta
from decimal import Decimal as D, getcontext
import gzip
import json
from pathlib import Path

getcontext().prec = 36
DAY = timedelta(days=1)
ASSETS = ('GLOBAL', 'GOLD_ETC')
START = date(2023, 1, 1)
END = date(2025, 12, 31)


class Tape:
    def __init__(self, path):
        with path.open() as fp:
            entries = [(date.fromisoformat(r['date']), D(r['close'])) for r in csv.DictReader(fp)]
        self.dates, self.prices = zip(*entries)

    def mark(self, day):
        return self.prices[bisect_right(self.dates, day)-1]

    def next_session(self, day):
        return self.dates[bisect_left(self.dates, day)]

    def above_sma(self, day):
        i = bisect_left(self.dates, day)
        return self.prices[i-1] > sum(self.prices[i-100:i])/100


def replicated(tapes, policy, method, funding, tariff):
    fee = {a: (D(str(policy['fees'][tariff][a][0]))/10000, D(str(policy['fees'][tariff][a][1]))) for a in ASSETS}
    carry_rate = D(str(policy['holding_cost_apr']['GOLD_ETC'][tariff]))/D('365.25')
    holdings = dict.fromkeys(ASSETS, D(0))
    cash, yesterday = D(10000), D(10000)
    price_index = high = year_index = D(1)
    dd = incurred = D(0)
    orders = 0
    annual = {}
    sell = buy = None
    passive = {}
    for count in range((END-START).days+1):
        day = START+count*DAY
        flow = D(funding) if day.day == 1 and day!=START else D(0)
        cash += flow
        holdings['GOLD_ETC'] *= 1-carry_rate
        if day.day == 1:
            if sell or buy or passive:
                raise ValueError("Prior month has unfinished orders")
            if method == 'passive':
                tranche=(D(10000) if day == START else flow)/2
                passive={a:(tapes[a].next_session(day), tranche) for a in ASSETS if tranche>fee[a][1]}
            else:
                score={a:s.mark(day-28*DAY)/s.mark(day-364*DAY) for a,s in tapes.items()}
                top=min(ASSETS,key=lambda a:(-score[a],a))
                choice=None if method=='combination' and not tapes[top].above_sma(day) else top
                marks={a:holdings[a]*s.mark(day-DAY) for a,s in tapes.items()}
                old=next((a for a in ASSETS if a!=choice and marks[a]>fee[a][1]),None)
                if old:
                    sell=(tapes[old].next_session(day),old)
                if choice:
                    need = cash+sum(marks.values())-marks[choice]
                    prop, flat=fee[choice]
                    if need>flat:
                        earliest=sell[0]+DAY if sell else day
                        buy=(tapes[choice].next_session(earliest),choice,need*(1+prop)+flat)
        if sell and day==sell[0]:
            a=sell[1]; gross=holdings[a]*tapes[a].mark(day);prop,flat=fee[a]
            if gross>flat:
                cost=gross*prop+flat;cash+=gross-cost;incurred+=cost;holdings[a]=D(0);orders+=1
            sell=None
        executions={a:amount for a,(scheduled,amount) in passive.items() if day==scheduled}
        for a in executions:del passive[a]
        if buy and day==buy[0]:
            executions[buy[1]]=min(cash,buy[2]);buy=None
        for a,budget in executions.items():
            prop,flat=fee[a]
            if budget<=flat:continue
            gross=(budget-flat)/(1+prop)
            incurred+=flat+gross*prop;cash-=budget
            holdings[a]+=gross/tapes[a].mark(day);orders+=1
        nav=cash+sum(max(0,holdings[a]*s.mark(day)*(1-fee[a][0])-fee[a][1]) for a,s in tapes.items())
        change=nav/(yesterday+flow);year_index*=change;price_index*=change
        high=max(high,price_index);dd=max(dd,1-price_index/high);yesterday=nav
        if (day.month,day.day)==(12,31):
            annual[str(day.year)]=float(year_index-1);year_index=D(1)
    return dict(end_nav=float(yesterday),fees=float(incurred),orders=orders,twr=float(price_index-1),
                max_dd=float(dd),**annual)


def verify(folder,data):
    policy=json.loads((folder/'prereg.json').read_text())['protocol']
    tapes={a:Tape(data/(a+'.csv')) for a in ASSETS}
    diffs={};checks=0; cases=[]
    for path in sorted((folder/'batches').glob('*.json.gz')):
        for row in json.loads(gzip.decompress(path.read_bytes()))['rows']:
            spec=row['spec'];method=spec['method']
            if spec['id'] not in ('equity_gold-combination','equity_gold-rotation'):continue
            for profile,official in row['windows']['common']['cases'].items():
                tariff,freq=profile.split('-')
                for label,rule in [('strategy',method),('own','passive')]:
                    observed=replicated(tapes,policy,rule,int(freq),tariff)
                    expected=official[label] | official[label]['years']
                    for key,v in observed.items():
                        e=abs(v-expected[key]);diffs[key]=max(diffs.get(key,0.),e)
                        if e>1e-6:raise ValueError((spec['id'],profile,label,key,e))
                        checks+=1
                cases.append([spec['id'],profile])
    if len(cases)!=8:raise ValueError("Missing cases")
    return dict(period="2023-01-01..2025-12-31",accounts=len(cases)*2,scalar_comparisons=checks,
                maximum_absolute_error=diffs,cases=cases,scope="Two strategy accounts and their own buy-only equal contribution baskets. Shared own accounts are checked per strategy.")


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('folder',type=Path);parser.add_argument('data',type=Path)
    args=parser.parse_args();results=verify(args.folder,args.data)
    (args.folder/'verifica-rotazioni.json').write_text(json.dumps(results,indent=2)+'\n')
    print(results)
