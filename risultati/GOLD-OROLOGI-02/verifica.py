"""Controllo offline dagli artefatti pubblici, senza NumPy o quotazioni private."""
from collections import Counter
from datetime import datetime
import gzip
import hashlib
import json
from pathlib import Path


def read(path):
    body=path.read_bytes()
    return json.loads(gzip.decompress(body) if path.suffix=='.gz' else body)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check(ok, err):
    if not ok:
        raise ValueError(err)


def run(out):
    public=out.parent.parent
    trans=read(out/'transizioni.json')
    daily=read(out/'giorni.json.gz')
    econ=read(out/'replay.json')
    hist=read(out/'estensione.json')
    months=read(out/'estensione-ore.json')
    mday=read(out/'estensione-ore-giorni.json.gz')
    raws=read(out/'raw.json')
    code=public/'lean/gold'
    for report in [trans,raws,econ]:
        check(report['protocol_sha256']==sha(out/'prereg.json'),'SHA del protocollo')
        check(report['implementation_sha256']==sha(code/'clock_transitions.py'),'SHA implementazione biennale')
    check(econ['replay_prereg_sha256']==sha(out/'prereg-replay.json'),'SHA disegno replay')
    check(trans['days_sha256']==sha(out/'giorni.json.gz'),'SHA serie giornaliera')
    check(hist['implementation_sha256']==sha(code/'clock_history.py'),'SHA implementazione minuti')
    check(hist['protocol_tick_sha256']==sha(out/'prereg-estensione.json'),'SHA disegno storico tick')
    check(hist['protocol_minute_sha256']==sha(out/'prereg-estensione-minuti.json'),'SHA disegno storico M1')
    check(months['implementation_sha256']==sha(code/'clock_history_hours.py'),'SHA implementazione H1')
    check(months['protocol_sha256']==sha(out/'prereg-estensione-oraria.json'),'SHA disegno H1')
    check(months['m1_evidence_sha256']==sha(out/'estensione.json'),'SHA input H1')
    check(months['days_sha256']==sha(out/'estensione-ore-giorni.json.gz'),'SHA giorni storici')
    check(len(daily)==trans['calendar_days'] and sum(r['Exness']['hours'] for r in daily.values())==trans['common_hours'],
          'Numero di giorni o di ore')
    for oracle,m in trans['models'].items():
        days={d:r[oracle]['lag'] for d,r in daily.items() if r[oracle]['lag'] is not None}
        check(len(days)==m['classified_days'],'Giorni classificati')
        for model,l in m['mismatches_by_model'].items():
            check(l==[d for d,v in days.items() if v!=daily[d]['candidate'][model]],'Classificazioni discordanti')
    for year_month,v in months['months'].items():
        days=[q for t,q in mday.items() if t.startswith(year_month.replace('_','-'))]
        if not v['available']:
            check(not days,'Mese assente con voti')
            continue
        votes=Counter(str(q['lag']) for q in days if q['lag'] is not None)
        check(dict(votes)==v['votes'] and votes.total()==v['classified_days'],'Voti della verifica storica')
    total_ticks=0
    for day,sample in raws['samples'].items():
        direct=hist['observations'][day]['official_tick_comparison']
        check(direct['bi5_sha256']==sample['bi5_sha256'] and direct['duka_ticks']==sample['duka_count'],'BI5 originale')
        best=max(a['matches_same_ms_bid_ask'] for a in sample['textual_hours'].values())
        check(max(direct['matches_minus5_minus4'])==best,'Concordanza dei due riduttori dei CSV')
        total_ticks+=best
    original=read(public/'risultati/GOLD-331/feed/confronti.json')['results']
    n=0
    for alias,v in econ['results'].items():
        for clock,case in v['paths'].items():
            for scenario,q in case['scenarios'].items():
                n+=1
                old=original[alias]['paths']['A_Hist_Hist'][scenario]
                check(abs(q['strategy']['final']-q['pac']['final']-q['final_excess_usd'])<1e-7,'Saldi dei conti')
                check(abs(q['change_final_excess_from_frozen_usd']-(q['final_excess_usd']-old['final_excess_usd']))<1e-7,'Delta')
                if clock=='fixed':
                    check(all(old[k]==value for k,value in q.items() if k!='change_final_excess_from_frozen_usd'),
                          'Result storico diverso')
    print(f"{total_ticks} tick, {len(daily)} giorni del biennio, {len(hist['observations'])} ore storiche previste, {n} replay")
    rep=out/'replica.json'
    if rep.exists():
        for name,expected in read(rep)['sha256'].items():
            check(sha(out/name)==expected,name)


if __name__=='__main__':
    run(Path(__file__).resolve().parent)
