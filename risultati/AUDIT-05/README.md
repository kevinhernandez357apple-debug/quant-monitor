# AUDIT-05 · Verifica indipendente di swing e scalping

Per Astra Pro. Sul periodo comune ai due mercati ETH spot, il breakout 40/20 supera la doppia conferma EMA con esposizione variabile su Kraken ma perde il primato su Bitstamp. Lo scalping ha rendimento annualizzato negativo in tutti i 64 conti del controllo 2023–2024. La verifica riguarda simulazioni su storico già esaminato.

## ETH spot giornaliero

Dal 1° gennaio 2018 al 30 settembre 2026, 10.000 USD senza apporti, costi base di 50 punti base per lato. La liquidazione simulata include i costi finali. La colonna intragiornaliera usa la sequenza più sfavorevole fra massimo e minimo compatibile con ogni barra.

| Sede | Regola | CAGR netto | Drawdown giornaliero | Drawdown intragiornaliero, limite superiore |
|---|---|---:|---:|---:|
| Kraken | Breakout 40/20 | 56,67% | 57,83% | 65,67% |
| Kraken | EMA con doppia conferma, esposizione variabile | 49,85% | 50,88% | 65,67% |
| Kraken | ETH passivo | 15,66% | 94,08% | 94,95% |
| Bitstamp | Breakout 40/20 | 46,99% | 62,02% | 63,97% |
| Bitstamp | EMA con doppia conferma, esposizione variabile | 49,94% | 50,00% | 60,51% |
| Bitstamp | ETH passivo | 15,68% | 94,01% | 94,30% |

Il controllo ha ricostruito i segnali da zero e simulato 1.080 conti fra sedi, strumenti, timeframe, finestre, apporti e costi. Per i **432 conti** paragonabili con il primo motore ha verificato **245.001 esecuzioni**, prezzi impliciti all'apertura comune, timestamp, quantità, inventario, cassa e saldi finali. Gli scarti dei saldi e dei drawdown sono zero. In questo totale ricompaiono molti degli stessi ordini in finestre, conti e scenari diversi. Il successivo lotto ETH con pesi moltiplicati per 0,40 ha prodotto **144 ulteriori conti e 15.364 esecuzioni riconciliate**. La replica su Bitstamp del 2020–settembre 2026 dà al breakout ridimensionato un CAGR del 32,50% e un drawdown giornaliero del 41,76%. [Conti swing](swing-conti.json.gz) · [Riconciliazione per conto](riconciliazione.json.gz) · [Lotto con esposizione ridotta](allocation-b.json.gz).

Entrambi i motori usano i prezzi e volumi Kraken, il ritardo preregistrato, le stesse commissioni, i lotti e i criteri di capacità. Il controllo su Bitstamp usa un altro mercato. Un tetto d'ordine dell'1% del volume precedente non garantisce liquidità all'apertura successiva. Su Bitstamp la massima partecipazione *a consuntivo* nella barra di esecuzione per i due casi in tabella è del 7,35% per EMA e del 2,15% per il breakout. Sul BTC a quattro ore un'esecuzione del breakout ha i primi scambi almeno un'ora dopo l'inizio nominale della barra. Prezzi di apertura aggregati, profondità e slippage effettivi restano un limite, soprattutto quando cresce il patrimonio. [Copertura e orari](cronologia.json) · [Impronte e prezzi delle sedi](fonti.json).

## Scalping su quotazioni bid/ask

Abbiamo letto separatamente **96 archivi mensili** dei due prodotti, due fornitori e 24 mesi fra gennaio 2023 e dicembre 2024. I 32 conti HistData del primo lotto hanno lo stesso saldo, gli stessi prezzi e quantità e gli stessi istanti al millisecondo su 28.864 fill, con uguale motivo di uscita. Gli altri 32 usano il feed Exness. I costi sono mantenuti costanti per isolare l'effetto del provider. Esempi senza apporti, al costo base:

| Strategia | HistData, CAGR | Exness, CAGR |
|---|---:|---:|
| EUR/USD breakout a 30 minuti | −0,66% | −1,74% |
| XAU/USD breakout a 5 minuti | −2,21% | −1,29% |
| XAU/USD ritorno alla media a 30 minuti | −2,66% | −1,12% |

L'apertura del segnale è alle 14 UTC, cioè alle 9 oppure alle 10 di New York secondo il cambio d'ora. La conversione HistData usa l'offset fisso UTC−5, quella Exness UTC. Sul primo feed mancano minuti del range di apertura in 45 sessioni EUR e 55 XAU con almeno una quotazione nelle due ore acquisite. Sul secondo feed queste esclusioni sono zero e una. Le dimensioni visibili dell'ordine, la coda, gli eseguiti effettivi e le condizioni individuali del broker restano sconosciuti. [Conti e cause di esclusione](scalp-conti.json.gz) · [Ricevute per fonte](fonti-tick.json) · [Orari e spread](cronologia.json).

Per i benchmark abbiamo ricalcolato 32 coppie di conti CFD passivo e VT da serie storiche H1 o giornaliere condivise con il motore primario. Su quattro periodi e due tariffe, con e senza apporti, il massimo scarto del saldo è inferiore a un centesimo. Il PAC EUR/USD stress senza apporti sul periodo giugno 2009–novembre 2026 illustra un limite della frequenza oraria del controllo del margine. Il primo bid che supera la soglia del modello è 1,15447 alle 08:05:21.160 UTC del 15 giugno 2018 per 7.000 EUR. Liquidando al tick il saldo finale è 201,61 USD contro 201,56 USD del modello alle aperture H1. Il finanziamento segue le ipotesi del benchmark. [PAC](passivi.json) · [Sensibilità al primo tick](liquidazione.json).

## Riproduzione

Il [protocollo](protocollo.json) identifica il commit di origine e le condizioni della replica. I conti partono da 10.000 USD e applicano l'alternativa con 500 USD mensili. Il controllo della coppia statica CFD/VT è in dollari. Le tariffe dello studio includono le voci descritte nei protocolli principali. Le imposte personali sono escluse. Sorgenti locali e archivi di input non redistribuiti devono corrispondere alle impronte pubblicate. Dal root del repository, con Python, NumPy, unzip e un compilatore C++17:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m lean.audit05.venues
python3 -m lean.audit05.swing
python3 -m lean.audit05.scalp_data
python3 -m lean.audit05.scalp
python3 -m lean.audit05.quality
python3 -m lean.audit05.reconcile
python3 -m lean.audit05.allocation
python3 -m lean.audit05.passive
python3 -m unittest discover -s tests -p 'test_audit05*.py'
```

Per la riconciliazione servono i registri prodotti dalle esecuzioni primarie nei rispettivi archivi locali. I file pubblici conservano gli scarti e le impronte utili alla riproduzione. La replica contabile riguarda il primo lotto swing e scalp e il successivo lotto swing di esposizione. [Implementazione indipendente](../../lean/audit05) · [Primo motore swing](../SWING-05) · [Primo motore scalping](../SCALP-05).
