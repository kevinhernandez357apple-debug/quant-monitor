"""Produce public account books, diagnostics and source digests for the two registered studies."""
from datetime import datetime,timezone
from pathlib import Path
from lean.ciclo07.intraday_data import ROOT,CACHE,digest
from lean.ciclo07.intraday_books import save
from lean.scalp05.paths import read
from lean.ciclo07.scalp_verify import run as verify

BASE=ROOT/'risultati/CICLO-07'


def money(v):
    return f'{v:,.2f}'.replace(',','@').replace('.',',').replace('@','.')


def collect(lane):
    rows=[];curves={};trades={};qa={};sources={}
    sources_by_market={v:['EURUSD','XAUUSD'] for v in ['HistData','HistDataMatched','Exness']}
    if lane=='INTRADAY-01':sources_by_market['Kraken']=['ETH','BTC']
    for market,assets in sources_by_market.items():
        for asset in assets:
            p=CACHE/(lane+'-'+market+'-'+asset+'.json.gz')
            d=read(p);sources[p.name]=digest(p)
            for r in d['accounts']:
                r['id']=lane+'/'+r['id'];rows.append(r)
            for key,target in [('curves',curves),('transactions',trades)]:
                target.update({lane+'/'+k:v for k,v in d[key].items()})
            if 'coverage' in d:qa[asset]=d['coverage']
    dst=BASE/lane
    save(dst/'accounts.json.gz',rows);save(dst/'curves.json.gz',curves);save(dst/'transactions.json.gz',trades)
    if qa:save(dst/'copertura-crypto.json.gz',qa)
    if len({r['id'] for r in rows})!=len(rows):raise ValueError('Duplicate accounts')
    for r in rows:
        net=r['daily']['net_usd']
        if abs(r['final']-r['deposited']-net)>1.e-5:raise ValueError('External flow reconciliation')
        if abs(r['realized_net']+r['unrealized_net']-net)>1.e-5:raise ValueError('Components')
        if r['is_passive'] and abs(r['own_cagr']-r['cagr'])>1.e-8:raise ValueError('Passive benchmark')
    selected=[r for r in rows if r['venue'] in ('HistData','Kraken') and r['cost']=='base' and r['monthly']==0 and
              r['initial']==10000 and r['cap'] in (None,.0025) and not r['is_passive']]
    if len(selected)!=12:raise ValueError('Wrong number of rules')
    outputs=['accounts.json.gz','curves.json.gz','transactions.json.gz']
    if lane=='SCALP-01':
        verify();outputs.append('replica.json')
        thresh=[dict(id=r['id'],closed=r['closed'],gross_mid=r['gross_mid'],spread=r['spread'],
                     zero_fees_and_slip_net=r['gross_mid']-r['spread'],net=r['daily']['net_usd'],
                     break_even_cost_multiplier=r['gross_mid']/r['costs'] if r['costs'] else None)
                for r in rows if not r['is_passive']]
        save(dst/'soglie.json.gz',thresh);outputs.append('soglie.json.gz')
    else:outputs.append('copertura-crypto.json.gz')
    code=['intraday_data.py','intraday_books.py','intraday_quote.py','intraday_exness.cpp','intraday_report.py']
    code+=['intraday_crypto.py','intraday_spot.cpp'] if lane=='INTRADAY-01' else ['scalp_verify.py']
    save(dst/'ricevuta.json',dict(protocol=digest(dst/'protocollo.json'),input=digest(BASE/'INTRADAY-01/fonti.json'),
        completed_utc=datetime.now(timezone.utc).isoformat(),accounts=len(rows),frozen_rule_count=len(selected),
        accounts_with_public_curve=len(curves),num_profitable_reference_rules=sum(r['final']>10000.000001 for r in selected),
        product_artifact_hashes=sources,outputs={p:digest(dst/p) for p in outputs},
        implementations={p:digest(Path(__file__).with_name(p)) for p in code}))
    return rows,selected


def report(lane,rows,selected):
    is_intra=lane=='INTRADAY-01';dst=BASE/lane
    title='Tre famiglie intraday su quattro strumenti' if is_intra else 'Dodici controlli di scalping con quattro capitali iniziali'
    lost=sum(r['final']<9999.999999 for r in selected);won=sum(r['final']>10000.000001 for r in selected)
    text=['# '+lane+' · '+title,'',
          f'Astra Pro, dal 1º gennaio 2020 al 31 dicembre 2025, {lost} delle dodici regole hanno perso e {won} hanno guadagnato sul conto di riferimento. Il conto parte da 10.000 USD senza apporti. La tabella usa costi base e, per le crypto, una partecipazione massima dello 0,25% su ciascun minuto. Il saldo include la riserva per liquidare eventuali posizioni aperte. [Protocollo congelato](protocollo.json) · [Conti e metriche monetarie](accounts.json.gz) · [Curve verificabili](curves.json.gz)','',
          '| Strumento | Regola | Saldo USD | Netto annuo | PAC annuo | DD giornaliero | Trade chiusi | USD/seduta | Sedute positive |',
          '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for r in sorted(selected,key=lambda v:(v['asset'],-v['cagr'])):
        text.append('| '+' | '.join([r['asset'],r['rule'],money(r['final']),money(100*r['cagr'])+'%',money(100*r['own_cagr'])+'%',
                      money(100*r['dd'])+'%',str(r['closed']),money(r['daily']['mean_day_usd']),money(r['daily']['positive_pct'])+'%'])+' |')
    text+=['','Le medie includono le sedute senza segnali e quelle in cui la quantità disponibile era inferiore al minimo. Lo spot crypto ha calendario continuo. Per i CFD si conta ciascun giorno feriale con quotazioni del prodotto. Il registro contiene i conti da 1.000, 5.000, 10.000 e 25.000 USD, con e senza 500 USD mensili, ricalcolati dalle quantità negoziabili. Le statistiche monetarie separano gli apporti dai profitti. Il confronto VT è centralizzato per data e flusso.','']
    if is_intra:
        text+=['Il breakout M5 entra se la chiusura della seconda candela supera il range della prima. FADE15 assume il verso opposto al movimento dei primi 15 minuti se supera la mediana assoluta delle venti sedute precedenti. MOM60 segue il segno del rendimento dell’ora precedente. Gli orari di ingresso e di uscita sono fissi in UTC e le regole lavorano soltanto su barre chiuse. Il protocollo identifica gli esempi originali di Chan e ogni adattamento.',
               '', 'Su XAU/USD MOM60 il conto riavviato il 1º gennaio 2023 ha reso −1,43% annuo su HistData fino a dicembre 2024 e +0,94% su Exness. Il PAC del CFD Exness ha reso +13,57%. Disponibilità delle quote, spread e rendimento del periodo di formazione differiscono fra le due sedi OTC.',
               '', 'BTC/USD ed ETH/USD usano le barre di scambi positivi Kraken M1 e possono stare long o in liquidità. Ogni figlio è limitato dal volume precedente e poi dal volume effettivamente scambiato nel minuto di esecuzione alle soglie 0,10%, 0,25%, 1%. Il registro conta le esecuzioni frazionate, le richieste sotto il minimo e le uscite protratte oltre la giornata. Lo spread individuale resta ignoto: le ipotesi sono 40 bp di commissione più 10 bp complessivi di spread e impatto nel caso base, 80 più 25 nello stress. M1 non osserva controparti disponibili, coda e profondità. [Specifiche Kraken](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data) · [Impronte dei dati](fonti.json) · [Sedute con minuti mancanti](copertura-crypto.json.gz)']
    else:
        count=sum(r['gross_mid']-r['spread']>1e-8 for r in selected)
        text+=[f'Azzerando commissioni e slippage sugli stessi eseguiti, {count} regole mantengono un utile dopo lo spread osservato. La sensibilità blocca orari, lati e quantità per misurare l’effetto meccanico dei costi. Il conto XAU/USD QI5 non ha eseguito alcun trade nel periodo a questa taglia. BO30 e MR30 sono controlli intraday con timeout a trenta minuti; gli altri hanno timeout a cinque minuti. [Costi di pareggio per conto](soglie.json.gz) · [Replica su registri congelati ed entrambi i feed](replica.json) · [Attribuzione precedente](../../CICLO-06/scalping/README.md)']
    text+=['','Il CFD sull’oro ha quantità in once, il contratto EUR/USD in multipli di 1.000 EUR su un conto USD. In entrambi il budget di ingresso attivo è il 50% del NAV, il margine iniziale modellato il 5%, la soglia di liquidazione il 2,5%. Il PAC acquista lo stesso contratto fino al capitale disponibile. Paga spread, commissioni, slippage e finanziamento: 4% annuo per EUR e 5% per oro nel caso base, 10% e 8% nello stress, con rollover a New York. Il PAC controlla il margine alle aperture H1 e pubblica il limite superiore di drawdown anche sugli estremi della barra. Tutti i trade attivi OTC hanno chiuso prima del rollover. Restano da verificare lotto, swap, controparte e quantità realmente eseguibili con il conto individuale del broker. Le imposte e l’interesse sulla liquidità sono esclusi. [Scenari di costo](../../SCALP-05/protocollo.json) · [Orario HistData](https://www.histdata.com/f-a-q/) · [Finanziamento OANDA BVI](https://www.oanda.com/bvi-en/cfds/financing-costs/)','',
           f'Gli archivi comprendono {len(rows)} conti, comprese le repliche e i passivi. HistDataMatched identifica un riavvio su HistData nel medesimo intervallo 2023–24 di Exness. I regimi usano soltanto le 126 osservazioni già concluse. Il campo warmup separa i periodi con storia insufficiente. I primi venti giorni di una transizione rialzista sono rendicontati a parte. [Ricevuta](ricevuta.json) · [Trade OTC del conto di riferimento](transactions.json.gz)','',
           'Decisione: archiviare le regole ai costi studiati. Il vantaggio di alcuni conti EUR rispetto al CFD passivo che paga il rollover lascia aperto il confronto con la liquidità. Per riaprire il filone occorrono costi e quantità documentati sullo specifico prodotto.','',
           '## Riproduzione','',
           'Dalla radice del repository, con gli archivi locali alle impronte indicate, eseguire i comandi seguenti. Usare al massimo tre processi simultanei con un core ciascuno.','',
           chr(96)*3+'sh','export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1','python3 -m lean.ciclo07.intraday_data',
           'for asset in EURUSD XAUUSD; do','  for venue in HistData Exness; do',
           '    python3 -m lean.ciclo07.intraday_quote "$asset" "$venue"','  done','done',
           'for asset in ETH BTC; do python3 -m lean.ciclo07.intraday_crypto "$asset"; done',
           'python3 -m lean.ciclo07.intraday_report',chr(96)*3,'']
    (dst/'README.md').write_text('\n'.join(text))


def main():
    for lane in ('SCALP-01','INTRADAY-01'):
        rows,select=collect(lane);report(lane,rows,select)
        print(lane,len(rows),'accounts',len(select),'reference rules',flush=True)


if __name__=='__main__':main()
