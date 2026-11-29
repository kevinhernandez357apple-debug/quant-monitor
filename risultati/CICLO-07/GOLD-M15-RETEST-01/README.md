# GOLD-M15-RETEST-01 · Breakout, conferma e retest sull'oro

**Per Astra Pro.** Tutti i **512 conti attivi simulati** hanno rendimento annualizzato netto negativo. I 128 conti di controllo investono nello stesso CFD. Sono quattro regole, due fornitori indipendenti, due convenzioni temporali dello stesso archivio HistData, più finestre, capitali, apporti e tariffe. Nel periodo comune 2020–2025 la conferma e il retest riducono le perdite delle due varianti di breakout. Il filtro finale perde ancora denaro su entrambi i fornitori.

## Cosa mostra l'immagine di Kevin

Fra le dieci immagini disponibili negli appunti locali, una mostra un grafico candlestick **OANDA XAU/USD a 15 minuti**, l'etichetta *Impulse Marker 70 1.2*, marker rossi e verdi e due segmenti obliqui magenta. L'immagine non specifica l'algoritmo di ancoraggio delle rette, la disponibilità temporale dei marker, una regola di conferma o di retest, né stop, uscita e quantità. Gli originali restano privati. Le regole seguenti sono definizioni di ricerca nuove, non una replica di quel codice. L'impronta consente a Kevin di identificare lo screenshot. [Protocollo](protocollo.json).

Il capitolo 21 di *Advanced Futures Trading Strategies* di Robert Carver, consultato nell'EPUB di Kevin, descrive un segnale continuo basato sulla posizione del prezzo nel range storico. Qui si provano segnali binari su CFD oro intraday. Le regole di orientamento, attesa, retest, filtro, orari e gestione sono adattamenti del progetto. [Fonte e adattamenti](protocollo.json).

1. **BO** compra dopo una chiusura M15 sopra i massimi delle venti barre precedenti, oppure vende dopo una chiusura sotto i minimi. Il confronto con la barra precedente richiede un nuovo attraversamento.
2. **CONF** richiede una seconda chiusura consecutiva dalla stessa parte del livello originale.
3. **RETEST** aspetta per un massimo di otto M15 successive alla conferma. La barra deve intersecare il livello entro una tolleranza di 0,10 ATR e chiudere dalla parte della rottura. Una chiusura dal lato sbagliato o un intervallo mancante annulla il setup.
4. **FILTER** aggiunge una media a 50 barre. Per il long il prezzo deve superare la media e questa deve salire rispetto a cinque barre prima. Il short applica i confronti opposti.

Le decisioni d'ingresso ammesse cadono fra le 07:00 incluse e le 16:00 escluse UTC, da lunedì a venerdì. Gli eseguiti usano la prima quotazione dopo il ritardo, con un massimo di altri 30 secondi di attesa all'ingresso. Una posizione long entra sull'ask ed esce sul bid, il short procede al contrario. Lo stop dista 1,5 ATR dalla fill, il target due volte il rischio e la permanenza massima fino al segnale di chiusura è quattro ore. Un gap può prolungare l'attesa del successivo prezzo disponibile. La sequenza di stop e target viene dal nastro al millisecondo. [Generazione segnali](../../../lean/ciclo07/gold_signals.py) · [Replay tick](../../../lean/ciclo07/gold_ticks.cpp).

## Confronto 2020–2025

Conto USD iniziale 10.000, senza apporti, costo base. Il drawdown è calcolato sulle chiusure giornaliere e corretto per i flussi. Per i conti attivi il file completo contiene anche un limite intratrade costruito con gli estremi osservati.

| Regola | HistData con ora europea · CAGR | DD | Saldo finale USD | Exness · CAGR | DD | Saldo finale USD |
|---|---:|---:|---:|---:|---:|---:|
| Breakout | −28,06% | 86,24% | 1.385,20 | −23,42% | 80,24% | 2.016,60 |
| Conferma | −25,52% | 83,73% | 1.706,07 | −16,24% | 70,95% | 3.451,50 |
| Retest | −11,14% | 51,50% | 4.922,72 | −6,23% | 35,80% | 6.797,30 |
| Retest con filtro | −9,51% | 46,80% | 5.490,23 | −5,55% | 36,06% | 7.097,78 |
| PAC sul CFD XAU/USD | +14,76% | 29,73% | 22.843,64 | +14,76% | 29,70% | 22.850,40 |

- Il retest con filtro completa **989 operazioni** sul nastro HistData corretto. Spread, commissioni, slippage e finanziamento valgono rispettivamente **2.551,56, 630,00, 630,00 e 1,96 USD**. Eliminandoli a quantità e uscite ferme, resta una perdita di circa 696 USD. Su Exness completa 1.011 operazioni, con 2.853,17 USD di costi e una perdita prima dei costi di circa 49 USD. Queste attribuzioni a ordini invariati non simulano un mercato senza frizioni.
- Su HistData corretto la perdita media è **2,92 USD per seduta eleggibile**; la peggiore giornata perde **142,79 USD**, la peggiore settimana **420,51 USD**. Quattordici operazioni consecutive chiudono in negativo. Su Exness la media è −1,87 USD per seduta.
- Con 1.000 USD iniziali sul feed corretto il filtro completa 104 operazioni, le regole di rischio e lotto minimo ne escludono altre 946, il conto termina a **854,66 USD**. Con 5.000 e 25.000 USD, senza versamenti, termina a **2.823,88 e 13.301,22 USD**. Ogni conto ha scelto le sue quantità dal proprio saldo disponibile: i risultati non sono semplici proporzioni del conto da 10.000 USD.
- Con 10.000 USD iniziali e 500 USD mensili il filtro sullo stesso feed termina a **34.017,62 USD su 45.500 USD versati**, TWR annuo **−10,01%**. In stress il saldo è **27.790,26 USD**, TWR **−16,05%**.
- Sul massimo intervallo HistData modellato, **1 giugno 2009–12 novembre 2026**, il filtro perde l'11,03% annuo con drawdown giornaliero dell'88,27%; il PAC CFD rende il 5,01% annuo. Nella finestra appaiata 2023–2024 lo stesso filtro perde il 4,40% annuo sul nastro corretto e il 2,91% su Exness.
- Il regime usa solo le chiusure anteriori al giorno corrente. Sul nastro corretto il filtro perde circa 1.006 USD nei giorni classificati rialzisti, 48 nei ribassisti e 3.456 nei laterali. Nelle prime cinque sedute di rialzo dopo un ribasso, permettendo la transizione attraverso una fase laterale, perde 411 USD in 75 sedute. La transizione diretta da ribasso a rialzo non compare nei sei anni 2020–2025. La diagnostica aggiuntiva conserva anche il conteggio originale. [Definizione dei recuperi](diagnostica-recuperi.json).

## Esecuzione e orologio

Sono stati letti **574.792.672 timestamp bid/ask distinti HistData** in 213 archivi mensili e **218.123.390 timestamp Exness** in 74 archivi. I due fornitori coprono l'intero periodo comune 2020–2025. Gli estremi separati di bid/ask dello stesso millisecondo sono raggruppati in modo prudente; timestamp retrogradi e quote incrociate sono segnalati nelle ricevute. L'archivio non permette di stabilire la profondità, la quantità eseguibile o la posizione in coda. La quotazione Exness senza suffisso identifica il feed Pro. [FAQ HistData](https://www.histdata.com/f-a-q/) · [Archivio Exness](https://www.exness.com/tick-history/) · [Ricevute HistData](feed-HistData.json) · [Ricevute Exness](feed-Exness.json).

La convenzione pubblicata da HistData aggiunge cinque ore a tutto lo storico. Il progetto ha però verificato per XAU/USD su un campione di scambi e giorni che in estate le quotazioni sono un'ora avanti rispetto al tempo fisico. Il replay aggiuntivo applica il calendario europeo già verificato e riallinea 328.657.355 timestamp. È lo stesso feed con un orologio diverso. La convenzione fissa dà al filtro **−8,71% annuo** anziché **−9,51%** nel 2020–2025. Per le date non direttamente confrontate con tick originali permane un limite sulla generalizzabilità della correzione. [Studio precedente degli orologi](../../GOLD-OROLOGI-02/README.md) · [Protocollo aggiuntivo](protocollo-orologio.json) · [Ricevute della correzione](feed-HistData-EU.json).

Il contratto è simulato con 100 once per lotto e minimo 1 oncia. Margine iniziale 5%, stop-out al 50% del margine iniziale, esposizione attiva massima due volte il capitale e budget di stop dell'1%. Il PAC acquista con la liquidità disponibile, in once intere, con margine e finanziamento dello stesso CFD. Gli scenari addebitano sul nozionale il 5% o l'8% annuo al rollover delle 17 di New York, triplo il mercoledì. Esistono differenze fra broker, conto, date e verso della posizione. I tassi sono ipotesi di scenario. Le poche posizioni attive ancora aperte al rollover hanno pagato quanto previsto dal modello. L'oro ETC non entra in questo benchmark. [Dimensione del contratto OANDA](https://help.oanda.com/eu/en/faqs/check-leverage-eu.htm) · [Finanziamento CFD](https://www.oanda.com/bvi-en/cfds/financing-costs/) · [Controllo storico dei tassi nel progetto](../../GOLD-FUNDING-01/README.md).

## Verifica e decisione

Per tutti i **192 conti attivi** del 2023–2024 un secondo motore ha ricostruito quantità, accettazione o rifiuto delle posizioni, sovrapposizioni, commissioni, rollover e saldo su **127.609 ingressi** complessivi fra scenari. Lo scarto massimo sul NAV finale è inferiore a 0,000001 USD. Su **576 percorsi** selezionati per trimestre, regola, tariffa e orologio sono stati ricalcolati entrata, primo trigger e uscita dalla sequenza originale di quotazioni. Nessuno scarto al millisecondo e differenza assoluta dei prezzi inferiore a 0,000001 USD. I motori condividono i dati, l'istruzione iniziale, le ipotesi d'esecuzione e le condizioni contrattuali. Le quattro repliche confrontabili del PAC HistData corrispondono anche al motore H1 del ciclo precedente. [Registro delle verifiche](verifica.json).

Le quattro varianti vengono archiviate come prove storiche negative. La perdita assoluta su entrambi i fornitori e la sensibilità ai costi non motivano una selezione per l'osservazione operativa. I dati grezzi, lo screenshot e i singoli registri locali rimangono privati. Il confronto con VT usa il calendario dei flussi consegnato al coordinatore. [Tutti i conti](accounts.json.gz) · [Curve e passivo corrispondente](curves.json.gz) · [Codice contabile](../../../lean/ciclo07/gold_accounts.py).

Per riprodurre, dalla radice del repo, con NumPy, SciPy, C++17, unzip e gli ZIP HistData già acquisiti:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m lean.ciclo07.gold_data HistData
python3 -m lean.ciclo07.gold_data Exness
python3 -m lean.ciclo07.gold_clock
for venue in HistData Exness HistData-EU; do
    python3 -m lean.ciclo07.gold_signals "$venue"
    python3 -m lean.ciclo07.gold_run "$venue"
done
python3 -m lean.ciclo07.gold_run combine
python3 -m lean.ciclo07.gold_check
python3 -m unittest discover -s tests -p test_ciclo07_gold.py
```
