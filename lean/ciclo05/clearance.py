"""Separate liquidation-charge attribution, leaving the frozen NAV ledgers intact."""
import json
from datetime import date
from lean.multi03.core import Market, file_for, save
from lean.multi04 import short_replay as exchange
from .perpetual import fills, OUT
from .report import read


def main():
    frozen=read('CICLO-05/perpetual/conti.json.gz')
    fx=json.loads((exchange.ROOT/'conversion.json').read_bytes())
    result={}
    for asset in ('BTC','ETH'):
        market=Market(asset,file_for(asset))
        bars,terms=exchange.source_bars(asset)
        for row in frozen:
            if row['asset']!=asset or not row['book']['liquidation']:continue
            events=[]
            if row['rule']!='PAC':
                raise ValueError('Unexpected liquidation outside passive, verify rule mapping')
            left,right=map(date.fromisoformat,row['period'])
            ledger=fills(market,'PAC',0.,bars,terms,fx,left,right,row['cost'],row['deposit'],events)
            if len(events)!=1 or abs(ledger['final']-row['book']['final'])>1e-5:
                raise ValueError('Liquidation event/ending NAV mismatch')
            result[row['key']]=events[0]
    save(OUT/'perpetual/clearance.json',result)


if __name__=='__main__':main()
