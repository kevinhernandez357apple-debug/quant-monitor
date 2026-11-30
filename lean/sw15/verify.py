"""Offline checks on the published derived evidence, using the Python standard library."""
import csv,json,math
from pathlib import Path
OUT=Path(__file__).resolve().parents[2]/'risultati/SW15'
def rows(file):
    with (OUT/file).open() as f:return list(csv.DictReader(f))
def check():
    events=rows('inviti-eth.csv');tr=rows('cicli.csv');eth=[r for r in tr if r['asset']=='ETH']
    assert len(events)==101 and len(eth)==44
    assert sum(r['status']=='new_cycle' for r in events)==44 and sum(r['status']=='earlier_signal_still_active' for r in events)==57
    assert math.isclose(10000+sum(float(r['pnl']) for r in eth),230757.2723305,abs_tol=1e-5)
    for r in tr:
        assert math.isclose(float(r['sale_net'])-float(r['buy_cost']),float(r['pnl']),abs_tol=1e-7)
    rank=rows('classifica.csv');safe=rows('classifica-dd35.csv')
    assert rank==sorted(rank,key=lambda v:-float(v['cagr']))
    assert safe==[r for r in rank if float(r['dd_close'])<=.35]
    for r in rows('scalp-book.csv'):
        assert math.isclose(float(r['gross'])-sum(float(r[k]) for k in ('fees','spread','depth_impact')),float(r['net']),abs_tol=1e-6)
    for r in json.loads((OUT/'pareggio.json').read_text()):
        if 'positive_bp' not in r:continue
        grid=[x for x in rows('curva-costi.csv') if x['asset']==r['asset'] and x['mode']==r['mode']]
        values={float(a['bp_per_side']):float(a['delta_usd']) for a in grid}
        assert values[r['positive_bp']]>0>=values[r['nonpositive_bp']]
    cross=rows('coinbase-cicli.csv');assert len(cross)==len(tr)
    for r in json.loads((OUT/'coinbase-capacita.json').read_text()):
        sub=[x for x in cross if x['asset']==r['asset']]
        assert sum(int(s['children']) for s in sub)==r['children'] and sum(int(s['matched']) for s in sub)==r['exact']
    print('OK — inviti, cicli, saldi, graduatorie, pareggio, costi del book, copertura Coinbase')
if __name__=='__main__':check()
