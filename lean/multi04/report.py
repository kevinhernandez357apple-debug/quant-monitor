import gzip
from pathlib import Path
from .longcash import OUT,PLAN,SCENARIOS,json


def decode(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def summary(regimes,key):
    if not regimes or key not in regimes:return None
    return {r:{'c':v.get('cumulative'),'n':v.get('days')} for r,v in regimes[key].items()}


def pack(rows,rank,dates,common):
    groups={};ranking={}
    for t,dep in SCENARIOS:
        group=t+'-'+str(dep);books={}
        for row in rows:
            if row['tariff']!=t or row['deposit']!=dep:continue
            if common:
                id_=row['asset']+'/'+row['rule']
                if row.get('same_common'):continue
                books[id_]=dict(cagr=row['cagr'],own=row['cagr_own'],vt=row['cagr_vt'],dd=row['dd'],stable=row['stable_score'],
                    reg=summary(row['regimes'],'strategy'),pacreg=summary(row['regimes'],'own'),years=row['years'],
                    final=row['final'],dep=row['deposited'],xirr=row['xirr'],exp=row['exposure'],orders=row['orders'],fees=row['fees'],carry=row['carry'],
                    reserve=row['closing_reserve'],time=row['dd_recovery_days'],open=row['dd_unrecovered'],wins=row['years_above_below_tied_own'])
            else:
                books[row['id']]=dict(cagr=row['cagr'],own=row['own'],vt=row['vt'],dd=row['dd'],stable=row['stable'],hour=row['hourly_lower_dd_equivalent'],reg=row.get('reg'),pacreg=row.get('pacreg'))
        groups[group]=books
        ranking[group]=dict(annualized=rank[group]['annualized'],risk=rank[group]['risk35' if common else 'risk35_daily'],stability=rank[group]['stability'])
    return dict(books=groups,rank=ranking,date=dates)


def main():
    spot=decode(OUT/'classifiche.json.gz')
    full={'common':pack(spot['rows'],spot['rankings'],spot['common'],True)}
    joined=decode(OUT/'classifiche-periodo-derivati.json.gz')
    for name,period in joined['periods'].items():
        full[name]=pack(period['rows'],period['rankings'],period['period'],False)
    payload=json.dumps(full,separators=(',',':'),ensure_ascii=False,allow_nan=False).replace('<','\\u003c')
    (OUT/'dashboard.html').write_text(Path(__file__).with_name('dashboard.html.in').read_text().replace('__PAYLOAD__',payload))
    rows={r['asset']+'/'+r['rule']:r for r in spot['rows'] if r['tariff']=='base' and r['deposit']==0}
    md=['# Classifica a date comuni', '', 'Dal 9 agosto 2016 al 27 novembre 2026, 10.000 USD iniziali senza nuovi versamenti, costi base. I valori nei ribassi sono i rendimenti cumulati dei giorni preceduti dal filtro a 126 chiusure. VT rende l’11,44% annuo sul periodo. [Dashboard dei quattro scenari](dashboard.html) · [Altri periodi con perpetual](classifiche-periodo-derivati.json.gz)', '',
        '| Strumento e regola | Ann. netto | PAC proprio | DD giornaliero | Ribassi cumulati | Anni sopra/sotto/pari | Stabilità |','|---|---:|---:|---:|---:|---:|---:|']
    def fmt(v):return '—' if v is None else f'{100*v:.2f}%'.replace('.',',')
    for key in spot['rankings']['base-0']['annualized']:
        r=rows[key];reg=summary(r['regimes'],'strategy')
        fields=[key,fmt(r['cagr']),fmt(r['cagr_own']),fmt(r['dd']),fmt(reg['bear']['c'] if reg else None),'/'.join(map(str,r['years_above_below_tied_own'])),fmt(r['stable_score'])]
        md.append('| '+' | '.join(fields)+' |')
    (OUT/'confronti.md').write_text('\n'.join(md)+'\n')

if __name__=='__main__':main()
