"""Summarize independent single-day spot simulations without chaining account values."""
from collections import defaultdict
from hashlib import sha256
from statistics import mean, median
import gzip
import json

from .kraken_plan import OUT, ROOT

ACTIVE = ('PULL60', 'FADE15', 'IMB1')
ASSETS = ('BTC', 'ETH')


def load(name):
    path = OUT / name
    if path.suffix == '.gz':
        with gzip.open(path, 'rt') as f:
            return json.load(f)
    return json.loads(path.read_text())


def save(name, obj):
    payload = (json.dumps(obj, ensure_ascii=False, separators=(',', ':'), allow_nan=False) + '\n').encode()
    path = OUT / name
    path.write_bytes(gzip.compress(payload, mtime=0) if path.suffix == '.gz' else payload)


def split(items, fields):
    buckets = defaultdict(list)
    for row in items:
        key = tuple(row[field] for field in fields)
        for cohort in (row['cohort'], 'all'):
            buckets[(*key, cohort)].append(row)
    return buckets


def accounts(rows):
    output = {}
    for key, sample in split(rows, ('asset', 'rule', 'initial', 'cost')).items():
        daily = [r['final'] - r['initial'] for r in sample]
        output[key] = dict(
            asset=key[0], rule=key[1], initial=key[2], cost=key[3], cohort=key[4],
            dates=[r['start'] for r in sample], days=len(sample), mean_pnl=mean(daily),
            median_pnl=median(daily), min_pnl=min(daily), max_pnl=max(daily),
            mean_final=mean(r['final'] for r in sample), mean_own_pnl=mean(r['own_final']-r['initial'] for r in sample),
            mean_excess_over_own=mean(r['own_excess'] for r in sample), cash_pnl=0,
            beat_cash=sum(x>1e-7 for x in daily), flat=sum(abs(x)<=1e-7 for x in daily),
            beat_own=sum(r['own_excess']>1e-7 for r in sample), active_days=sum(r['fill_count']>0 for r in sample),
            roundtrips=sum(r['closed'] for r in sample), trips_per_observed_day=mean(r['closed'] for r in sample),
            observed_iso_weeks=sorted({r['observed_iso_week'] for r in sample}), full_week_trade_rate=None,
            longest_losing_trade_run_within_day=max(r['max_loss_streak_trades'] for r in sample),
            max_within_day_dd=max(r['dd'] for r in sample),
            **{'mean_'+k:mean(r[k] for r in sample) for k in
            ('fill_count','realized','unrealized','avg_deployed_usd','peak_deployed_usd','fees','spread',
             'slippage','spot_terminal_reserve','terminal_gross_holdings_usd','remaining_cash_native')})
    return output


def diagnostics(rows):
    output = {}
    for key, sample in split(rows, ('asset','rule','cost')).items():
        realized = [item for day in sample for item in day['rows']]
        averages = [mean(x[col] for x in realized) if realized else None for col in (2,3,4)]
        output[key] = dict(asset=key[0], rule=key[1], cost=key[2], cohort=key[3],
                           signal_count=sum(d['eligible_signals'] for d in sample), sampled=len(realized),
                           mean_mid_move_bp=averages[0], mean_required_move_bp=averages[1],
                           mean_net_bp=averages[2], right_censored=sum(d['right_censored'] for d in sample),
                           no_quote=sum(d['missing_permitted_quotes'] for d in sample))
    return output


def main():
    rows = load('accounts.json.gz')
    fills = load('verifica-nastro.json')['per_day']
    sources = load('fonti-complete.json')
    checks = load('controllo.json.gz')
    history = load('warmup.json')
    summary = accounts(rows)
    diagnostic = diagnostics(load('midpoint.json.gz'))
    save('sintesi.json.gz', dict(accounts=list(summary.values()),signal_diagnostics=list(diagnostic.values())))
    primary = [r for r in rows if r['rule'] in ACTIVE]
    warm = [r for r in rows if r['rule']=='PULL60_WARM']
    net_positive = lambda sample: sum(r['final']-r['initial'] > 1e-7 for r in sample)
    trials = dict(accounts=len(rows),primary=len(primary),warm=len(warm),controls=len(rows)-len(primary)-len(warm),
                  rule_unique_receipts=sum(r['unique_receipt_instants'] for r in fills),
                  fills=sum(r['fills_with_repeated_scenarios'] for r in fills),
                  max_fill_price_error=max(r['max_model_price_difference'] for r in fills),
                  max_permitted_qty_ratio=max(r['max_fraction_of_permitted_quote_size'] for r in fills),
                  max_account_error_usd=max(r['max_usd_error'] for r in checks),
                  max_dd_error=max(r['dd_error'] for r in checks), rows_above_cash_primary=net_positive(primary),
                  rows_above_cash_warm=net_positive(warm),received_updates=sum(r['events'] for r in sources),
                  venue_days=len(sources), quote_minutes=sum(r['minutes'] for r in sources),
                  dates=sorted({r['day'] for r in sources}),source_bytes=sum(r['bytes'] for r in sources))
    assert trials['accounts']==636 and trials['venue_days']==18 and trials['fills']==sum(r['fill_count'] for r in rows)
    assert trials['max_fill_price_error']<1e-8 and trials['max_permitted_qty_ratio']<1+1e-8
    assert trials['max_account_error_usd']<1e-7 and len(checks)==len(rows)
    assert len(primary)==324 and all(r['annualized'] is None for r in rows)
    lines = ['# Kraken spot USD · nove date storiche su book nativo','',
             f"Sulle nove date, {net_positive(primary)} dei {len(primary)} conti strategia/giorno chiudono sopra la liquidità. Con il riscaldamento aggiuntivo, il conteggio è {net_positive(warm)} su {len(warm)}. Capitale, costi e regole replicati nella stessa giornata costituiscono scenari correlati. I primi del mese da marzo a novembre 2026 erano stati registrati prima del download. Ogni saldo riparte da liquidità e volume commissionale zero alle 00:00 UTC. Un rendimento settimanale, un CAGR e una serie continuativa di giorni vincenti o perdenti richiedono osservazioni nei giorni intermedi.",'',
             '## Quanto cambia il conto da 1.000 USD','',
             'Media in dollari per giornata osservata, costi base. Le colonne realizzato e residuo valutato sommano al P&L medio delle nove date. Il residuo include il costo di liquidazione simulato. Gli eseguiti sono simulati. Il PAC compra sul medesimo book e sostiene gli stessi costi. La liquidità produce zero USD.','',
             '| Spot | Regola | Mar–giu | Lug–nov | Realizzato | Residuo | PAC | Giorni sopra PAC | Giri chiusi | Capitale medio impegnato | Peggior DD intraday |',
             '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for asset in ASSETS:
        for rule in ACTIVE:
            get=lambda cohort:summary[(asset,rule,1000,'base',cohort)]
            a=get('all')
            lines.append(f"| {asset} | {rule} | {get('early')['mean_pnl']:.2f} | {get('late')['mean_pnl']:.2f} | {a['mean_realized']:.2f} | {a['mean_unrealized']:.2f} | {a['mean_own_pnl']:.2f} | {a['beat_own']}/9 | {a['roundtrips']} | {a['mean_avg_deployed_usd']:.2f} | {100*a['max_within_day_dd']:.2f}% |")
    lines += ['','## Capitale, costi e frequenza','',
              'Per ciascun conto la tabella riunisce i sei incroci strumento/regola e tutte le nove date. Il massimo realizzato e il massimo netto valutato possono provenire da simulazioni diverse. Il conteggio delle giornate include anche gli zeri.','',
              '| Capitale | Scenario | Conti/giorno | Conti piatti | Netto medio USD | Realizzato massimo USD | Netto massimo USD | Giri medi/giorno |',
              '|---:|---|---:|---:|---:|---:|---:|---:|']
    for size in (100,1000,10000):
        for cost in ('base','stress'):
            sample=[r for r in primary if r['initial']==size and r['cost']==cost]
            pnls=[r['final']-size for r in sample]
            lines.append(f"| {size} | {cost} | {len(sample)} | {sum(abs(v)<=1e-7 for v in pnls)} | {mean(pnls):.2f} | {max(row['realized'] for row in sample):.2f} | {max(pnls):.2f} | {mean(row['closed'] for row in sample):.2f} |")
    lines+=['','La classificazione di regime usa il rendimento del giorno precedente sul mercato Kraken delle transazioni. Le soglie sono +1% e −1%. Il conto della tabella seguente è da 1.000 USD con costi base. Campioni piccoli e giornate che si ripetono fra le tre regole limitano il confronto.','',
             '| Regime al via | Date/strumento | PULL60 USD/giorno | FADE15 USD/giorno | IMB1 USD/giorno |','|---|---:|---:|---:|---:|']
    representative=[r for r in primary if r['initial']==1000 and r['cost']=='base']
    for regime in sorted({r['regime'] for r in representative}):
        sample=[r for r in representative if r['regime']==regime]
        means=[mean(r['final']-r['initial'] for r in sample if r['rule']==rule) for rule in ACTIVE]
        lines.append(f"| {regime} | {len({(r['asset'],r['start']) for r in sample})} | {means[0]:.2f} | {means[1]:.2f} | {means[2]:.2f} |")
    lines += ['','## Quanto si muove il prezzo dopo un segnale','',
              'Media in punti base dal primo book ammesso dopo la decisione al termine fisso. La soglia comprende spread, fee del livello iniziale e impatto simulato in entrata e uscita. Il rendimento netto applica i due prezzi e le commissioni ai rispettivi lati. Gli orizzonti possono sovrapporsi. Il conto eseguito applica le fasce taker sulla base del proprio volume e FADE15 può uscire prima dei 90 minuti.','',
              '| Spot | Regola | Orizzonte | Segnali valutabili | Movimento lordo | Soglia media | Netto | Troncati a fine giorno |',
              '|---|---|---:|---:|---:|---:|---:|---:|']
    for asset in ASSETS:
        for rule, horizon in zip(ACTIVE, (180,90,5)):
            d=diagnostic[(asset,rule,'base','all')]
            lines.append(f"| {asset} | {rule} | {horizon} min | {d['sampled']} | {d['mean_mid_move_bp']:.2f} | {d['mean_required_move_bp']:.2f} | {d['mean_net_bp']:.2f} | {d['right_censored']} |")
    lines += ['','## Effetto del riscaldamento H1','',
              'PULL60 richiede otto ore complete di book nativo nel test primario. La sensibilità introduce otto chiusure orarie precedenti dal mercato delle transazioni Kraken, poi usa i nuovi midpoint osservati. La tabella confronta soltanto le otto date con storico preliminare disponibile, marzo–ottobre, e il conto da 1.000 USD a costo base.','',
              '| Spot | P&L medio primario USD | P&L medio con warm-up USD | Ore verificabili su entrambi | Discordanze di segnale | Segnali aggiunti nelle ore iniziali |',
              '|---|---:|---:|---:|---:|---:|']
    for asset in ASSETS:
        proxy=summary[(asset,'PULL60_WARM',1000,'base','all')]
        dates=set(proxy['dates'])
        cold=[r['final']-1000 for r in primary if r['initial']==1000 and r['cost']=='base' and r['asset']==asset and r['rule']=='PULL60' and r['start'] in dates]
        hist=[r for r in history if r['asset']==asset and r['day'] in dates]
        lines.append(f"| {asset} | {mean(cold):.2f} | {proxy['mean_pnl']:.2f} | {sum(r.get('compared_post_warmup_native_hours',0) for r in hist)} | {sum(r.get('disagreements',0) for r in hist)} | {sum(r['early_added_signals'] for r in hist)} |")
    lines += ['','## Esecuzione, copertura e decisione','',
              f"I 18 archivi coprono tutti i {trials['quote_minutes']:,} minuti strumento/data. Gli aggiornamenti raggruppati con identico tempo di ricezione sono {trials['received_updates']:,}. Il controllo separato ha ritrovato sul CSV originale {trials['fills']:,} fill scaglionati fra gli scenari, corrispondenti a {trials['rule_unique_receipts']:,} istanti distinti per strumento e giorno. Scarto massimo sul prezzo simulato {trials['max_fill_price_error']:.2g} USD; scarto massimo nella riconciliazione dei conti {trials['max_account_error_usd']:.3g} USD. Regole originali, sede, book, modello commissionale e ipotesi di impatto sono condivisi. [Controllo sul nastro](verifica-nastro.json) · [Registro dei conti](controllo.json.gz)",
              '', 'Un tentativo di ordine simula l’attraversamento del book al primo aggiornamento ricevuto almeno 1 s o 3 s dopo il confine decisionale, entro la finestra del protocollo. La quantità massima è il 10% o il 2% del primo livello registrato. Il costo d’impatto aggiunto per lato è 1 o 4 pb. I prezzi d’impatto sono stime di costo medio per unità, e possono cadere fra due tick ammissibili. La quantità visibile potrebbe essere già stata cancellata al momento di un ordine reale. Il timestamp locale è quello del raccoglitore storico. Non sono disponibili ricevute di un broker. [Specifica](protocollo.json)',
              '', 'Il modello usa il tariffario congelato con fascia taker iniziale dello 0,80% per lato, minimi di 0,00006 BTC o 0,002 ETH e controvalore minimo 0,50 USD. Il costo applicato storicamente a uno specifico conto rimane ignoto. La contabilizzazione è spot in USD, con interessi sulla cassa e finanziamento pari a zero, imposte escluse. [Commissioni Kraken](https://www.kraken.com/pro/fees) · [Specifiche rilevate](specifiche-kraken-oggi.json)',
              '', 'Il campione comprende un giorno di ciascuna di nove settimane ISO. I risultati per giorno, gli ordini, i rifiuti per minimo, i residui, le sequenze di perdite entro la singola giornata e la frequenza per giorno comprensiva degli zeri sono pubblicati per ciascun capitale. Il controllo aggiuntivo non ha accertato un intervallo BBO gratuito continuo. [Dati disponibili senza chiave](https://docs.tardis.dev/downloadable-csv-files/overview) · [Prove di copertura](copertura-continua.json) · [Cambio simbolo BTC](protocollo-simboli.json)',
              '', 'Tutte e tre le famiglie taker restano escluse dalla promozione. FADE15 mostra un piccolo movimento lordo coerente con il segnale, ma la distanza dalla soglia di pareggio resta ampia su entrambi gli strumenti. La replica conserva i segnali già congelati. La prossima verifica pertinente è un campione consecutivo di book raccolto con parametri fissati, comprensivo di warm-up e volume commissionale realmente maturato.',
              '', '[Tutti i conti e i giorni](accounts.json.gz) · [Sintesi per regola, capitale, costo e coorte](sintesi.json.gz) · [Singoli eseguiti simulati](eseguiti.json.gz) · [Opportunità dopo ogni segnale](midpoint.json.gz) · [Fonti e impronte](fonti-complete.json) · [Protocollo e fonti delle regole](protocollo.json)',
              '', 'Per rigenerare con le impronte congelate, dalla radice del repository eseguire nell’ordine i moduli Python 3 \u0060lean.ciclo09.kraken_data\u0060, \u0060lean.ciclo09.kraken_symbols\u0060, \u0060lean.ciclo09.kraken_run\u0060, \u0060lean.ciclo09.kraken_check\u0060 e \u0060lean.ciclo09.kraken_report\u0060 con \u0060python3 -m\u0060. L’archivio degli scambi Kraken minuto è richiesto per la sensibilità H1. Una nuova registrazione può usare le specifiche congelate qui pubblicate. Le fonti grezze restano in archivio privato.','']
    (OUT/'README.md').write_text('\n'.join(lines))
    files=sorted(p for p in OUT.iterdir() if p.is_file() and p.name!='ricevuta.json')
    files+=sorted((ROOT/'lean/ciclo09').glob('kraken*.py'))
    save('ricevuta.json',dict(summary=trials,input_code_output_sha256={str(p.relative_to(ROOT)):sha256(p.read_bytes()).hexdigest() for p in files}))
    print(json.dumps(trials))


if __name__=='__main__':
    main()
