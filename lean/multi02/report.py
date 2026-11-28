"""Render and validate the public aggregates without reading private source prices."""
import argparse
from pathlib import Path
from lean.multiasset import design as common
from . import design
from .run import read,write


def make(out):
    root=common.read_design(out/'prereg.json')
    rows=[]
    for n in range(1,6):
        batch=read(out/f'batches/{n:02d}.json.gz')
        if batch['sha256']!=common.digest({k:v for k,v in batch.items() if k!='sha256'}):raise ValueError("Hash di lotto errato")
        rows+=batch['rows']
    summary=[];unique=set()
    for r in rows:
        c=r['spec']
        if c['id'] in unique:raise ValueError("ID duplicato")
        unique.add(c['id']);cases={}
        for profile,t in r['windows']['common']['cases'].items():
            s=t['strategy']
            cases[profile]={'end_nav':s['end_nav'],'twr_cagr':s['cagr'],'xirr':s['xirr'],'dd':s['max_dd'],
                            'years_won':t['annual_wins_both'],'deltas':t['delta_usd'],'beats_both':t['beats_both'],
                            'pass':t['annual_and_risk']}
        summary.append(dict(id=c['id'],batch=c['batch'],assets=c['assets'],method=c['method'],kind=c['kind'],cases=cases))
    report={}
    for tag,cohort in [('initial',rows[:48]),('followup',rows[48:]),('all',rows)]:
        report[tag]={}
        for window in ('common','long_matched','pre2019_matched'):
            available=[r for r in cohort if window in r['windows']]
            report[tag][window]={}
            for case in ('base-0','base-500','stress-0','stress-500'):
                outcomes=[(r['spec']['id'],r['windows'][window]['cases'][case]) for r in available]
                report[tag][window][case]=dict(n=len(outcomes),winners=[id for id,o in outcomes if o['beats_both']],
                         every_year_and_risk=[id for id,o in outcomes if o['annual_and_risk']],
                         above_all_three=[id for id,o in outcomes if o['beats_both'] and o['delta_usd']['fixed']>1e-6])
    write(out/'indice.json',{'first':48,'followup':4,'common':'2023-01-01..2025-12-31','counts':report,'rows':summary})
    def val(x):return f"{x:,.2f}".replace(',','_').replace('.',',').replace('_','.')
    for f in (0,500):
        lines=[f'# Saldi e rendimenti con {f} USD mensili','',
            'Validazione storica 1 gennaio 2023–31 dicembre 2025. Capitale iniziale 10.000 USD, costi base. Per i portafogli il PAC proprio distribuisce ciascun versamento in parti uguali fra gli strumenti ammissibili. Δ indica saldo strategia meno saldo di liquidazione del PAC in USD. Le ultime tre colonne sono i TWR dei singoli anni. Lo XIRR usa i flussi datati.', '',
            '| Regola | Lotto | Saldo $ | Δ proprio $ | Δ VT $ | Δ paniere fisso $ | TWR annuo | XIRR | DD | 2023 | 2024 | 2025 |',
            '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
        for r in rows:
            a=r['windows']['common']['cases'][f'base-{f}'];s=a['strategy']
            cells=[r['spec']['id'],str(r['spec']['batch']),val(s['end_nav']),*[val(v) for v in a['delta_usd'].values()],
                   *[val(100*x)+'%' for x in (s['cagr'],s['xirr'],s['max_dd'],*s['years'].values())]]
            lines.append('| '+' | '.join(cells)+' |')
        (out/f'confronti-{f}.md').write_text('\n'.join(lines)+'\n')
    prior=read(out/'legacy-flows/results.json.gz')
    lsum={}
    for window in ('holdout','full'):
        lsum[window]={}
        for case in ('base-0','base-500','stress-0','stress-500'):
            lsum[window][case]=[r['spec']['id'] for r in prior['rows'] if r['windows'][window]['cases'][case]['beats_both']]
    write(out/'legacy-flows/sintesi.json',dict(configurations=len(prior['rows']),accounts_replicated=prior['reconciled_accounts'],
                                                 max_abs_difference=prior['max_abs_difference'],winner_ids=lsum))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=design.OUT);make(p.parse_args().out)
