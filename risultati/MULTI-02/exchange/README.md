# Replica ETH/USD sulla sede Kraken

Astra Pro, nella validazione 2023–2025 la EMA 16/64 ricalcolata su Kraken supera entrambi i PAC con e senza apporti, con un drawdown del 40%. La conferma su tre sedute supera il PAC ETH solo quando il conto riceve 500 USD al mese. Il confronto usa conti nuovi da 10.000 USD in ciascuna finestra e il saldo finale dopo la riserva di liquidazione. [Tutti i 264 confronti](results.json) · [Anni e risultati delle due regole](annualita.md)

## Cambiare la sede del prezzo

Le cifre seguenti si riferiscono ai costi base e a 500 USD mensili nel 2023–2025. Le stesse regole sul medesimo mercato sono confrontate con il PAC ETH della rispettiva sede e con il PAC VT. Il riferimento iniziale è MULTI-01. Il passaggio A → A-griglia isola precisioni e differenza fra costo aggregato e prezzo di esecuzione. A-griglia → B varia il prezzo esecutivo a parità di segnali. B → C varia soltanto il feed usato per generare i segnali.

| Percorso | Regola | Saldo USD | Δ PAC ETH USD | Δ PAC VT USD | TWR annuo | XIRR | DD |
|---|---|---:|---:|---:|---:|---:|---:|
| A | EMA | 56.242,31 | 10.693,31 | 15.628,79 | 39,08% | 38,51% | 40,26% |
| A | EMA, conferma 3 | 49.288,45 | 3.739,45 | 8.674,93 | 29,70% | 30,82% | 46,65% |
| A_grid | EMA | 56.241,36 | 10.692,54 | 15.627,84 | 39,08% | 38,51% | 40,26% |
| A_grid | EMA, conferma 3 | 49.287,65 | 3.738,84 | 8.674,13 | 29,70% | 30,82% | 46,65% |
| B | EMA | 56.189,73 | 10.661,46 | 15.576,20 | 39,02% | 38,45% | 40,19% |
| B | EMA, conferma 3 | 49.182,11 | 3.653,85 | 8.568,59 | 29,61% | 30,70% | 46,73% |
| C | EMA | 56.047,68 | 10.519,42 | 15.434,16 | 38,83% | 38,30% | 40,19% |
| C | EMA, conferma 3 | 49.633,69 | 4.105,43 | 9.020,17 | 30,29% | 31,22% | 46,73% |

Fra le 1.096 chiusure comuni del triennio, i due listini producono un peso diverso in una sola data per ciascuna regola. Il prezzo dell’ultima transazione della giornata può differire dal riferimento composito di Coin Metrics. Coin Metrics aggrega più mercati e può comprendere Kraken tra i propri contributori. La replica controlla la trasferibilità su una sede identificata. [Fonti, hash e confronto degli orari](sources.json)

## Quanto contano i versamenti

Percorso C, sviluppo e verifica ai costi base. Il TWR annualizzato misura la performance depurata dai flussi. Lo XIRR pesa i giorni effettivi in cui il capitale dell’investitore è impegnato. La sensibilità a 0/500 cambia anche gli ordini acquistabili e l’usura dei saldi per costi.

| Finestra | Regola | USD/mese | Saldo USD | PAC ETH USD | PAC VT USD | TWR annuo | XIRR | DD | Anni sopra entrambi |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2017–2018 | EMA | 0 | 355.868,48 | 156.777,06 | 11.133,72 | 497,28% | 496,55% | 60,14% | 0/2 |
| 2017–2018 | EMA | 500 | 401.591,49 | 172.535,57 | 21.964,29 | 496,05% | 452,51% | 60,13% | 0/2 |
| 2017–2018 | EMA, conferma 3 | 0 | 398.964,04 | 156.777,06 | 11.133,72 | 532,43% | 531,64% | 62,97% | 1/2 |
| 2017–2018 | EMA, conferma 3 | 500 | 447.098,63 | 172.535,57 | 21.964,29 | 531,21% | 485,13% | 62,96% | 1/2 |
| 2019–2022 | EMA | 0 | 79.035,32 | 83.972,09 | 14.345,65 | 67,67% | 67,61% | 68,01% | 1/4 |
| 2019–2022 | EMA | 500 | 148.150,74 | 159.102,54 | 39.264,32 | 67,15% | 64,68% | 68,02% | 1/4 |
| 2019–2022 | EMA, conferma 3 | 0 | 74.275,10 | 83.972,09 | 14.345,65 | 65,09% | 65,03% | 64,15% | 1/4 |
| 2019–2022 | EMA, conferma 3 | 500 | 150.030,21 | 159.102,54 | 39.264,32 | 64,48% | 65,31% | 64,21% | 1/4 |
| 2023–2025 | EMA | 0 | 27.084,89 | 24.314,09 | 17.379,58 | 39,38% | 39,35% | 40,11% | 1/3 |
| 2023–2025 | EMA | 500 | 56.047,68 | 45.528,26 | 40.613,52 | 38,83% | 38,30% | 40,19% | 1/3 |
| 2023–2025 | EMA, conferma 3 | 0 | 22.408,51 | 24.314,09 | 17.379,58 | 30,85% | 30,83% | 46,64% | 1/3 |
| 2023–2025 | EMA, conferma 3 | 500 | 49.633,69 | 45.528,26 | 40.613,52 | 30,29% | 31,22% | 46,73% | 1/3 |
| 2019–2025 | EMA | 0 | 214.066,30 | 208.498,81 | 24.966,24 | 54,90% | 54,86% | 68,01% | 2/7 |
| 2019–2025 | EMA | 500 | 431.581,69 | 417.474,13 | 92.433,11 | 54,61% | 51,62% | 68,02% | 2/7 |
| 2019–2025 | EMA, conferma 3 | 0 | 166.439,45 | 208.498,81 | 24.966,24 | 49,43% | 49,39% | 64,15% | 2/7 |
| 2019–2025 | EMA, conferma 3 | 500 | 364.540,97 | 417.474,13 | 92.433,11 | 49,09% | 47,28% | 64,21% | 2/7 |
| 2017–2025 | EMA | 0 | 7.617.944,92 | 3.554.892,02 | 27.784,79 | 109,04% | 108,93% | 68,01% | 2/9 |
| 2017–2025 | EMA | 500 | 8.824.939,14 | 4.131.613,57 | 123.524,44 | 108,93% | 98,34% | 68,01% | 2/9 |
| 2017–2025 | EMA, conferma 3 | 0 | 6.640.335,54 | 3.554.892,02 | 27.784,79 | 105,87% | 105,77% | 64,15% | 3/9 |
| 2017–2025 | EMA, conferma 3 | 500 | 7.647.908,46 | 4.131.613,57 | 123.524,44 | 105,77% | 94,96% | 64,16% | 3/9 |
| 2026 parziale | EMA | 0 | 9.011,26 | 5.443,77 | 10.650,72 | -10,85% | -10,85% | 28,41% | Parziale |
| 2026 parziale | EMA | 500 | 14.238,21 | 9.319,22 | 15.579,94 | -11,12% | -6,69% | 28,56% | Parziale |
| 2026 parziale | EMA, conferma 3 | 0 | 11.026,92 | 5.443,77 | 10.650,72 | 11,39% | 11,38% | 16,41% | Parziale |
| 2026 parziale | EMA, conferma 3 | 500 | 16.493,00 | 9.319,22 | 15.579,94 | 11,10% | 13,32% | 16,46% | Parziale |

Nel triennio la regola con conferma a zero versamenti guadagna 5.028,93 USD sul PAC globale e perde 1.905,58 USD contro il PAC ETH. Con gli stessi prezzi e 500 USD mensili guadagna rispettivamente 9.020,17 e 4.105,43 USD. I due risultati superano entrambi i PAC su base annuale solo nel 2025 per ciascuna regola. Le due serie di flussi sono confrontate contro benchmark finanziati nello stesso modo. La grande performance nel 2017–2018 comprende la forte rivalutazione di ETH dalla sua prima fase liquida e dipende dalla scelta di quell’inizio. Le nuove letture di intervalli già esaminati sono esplorative.

## Prezzi, quantità e tariffe

A usa i dati e l’algoritmo continuo del checkpoint precedente. A-griglia e B usano il segnale Coin Metrics. C genera il segnale sulla serie ETH/USD spot di Kraken. La EMA usa sedute native, inclusi i weekend crypto. Un’intenzione formulata sulla chiusura UTC può operare alla chiusura nativa successiva, pari al prezzo dell’ultima transazione nell’intervallo. Il modello applica un prezzo peggiorativo e lo arrotonda al tick contro l’investitore. L’esecuzione è simulata, con disponibilità, profondità del book e simultaneità del segnale e della pubblicazione del riferimento non osservate. Non si assume riempimento dell’intero ordine all’ultimo prezzo indisturbato nella realtà.

Il mercato restituisce tick di 0,01 USD, quantità a otto decimali, minimo 0,002 ETH e controvalore minimo 0,50 USD. In A-griglia, B e C ciascun acquisto è arrotondato per difetto e coperto da saldo e commissione; anche la vendita potenziale verifica i minimi. Il saldo di liquidazione assegna valore realizzabile zero all’eventuale residuo invendibile. In A il codice storico continua a usare la precedente precisione teorica. Gli apporti e il PAC VT usano lo stesso modello in tutti i percorsi. [Specifiche pubbliche della coppia](https://api.kraken.com/0/public/AssetPairs?pair=ETHUSD) · [Tariffe Kraken Pro](https://www.kraken.com/pro/fees)

Nel caso base si addebita ogni volta la commissione taker d’ingresso dello 0,80% più 5 bp di costo di attraversamento e slippage; nello stress quest’ultimo è 45 bp. La sensibilità rolling attribuisce al conto esclusivamente il proprio volume eseguito nei trenta giorni antecedenti e consulta i 17 scaglioni in vigore alla data dell’audit, con 5 bp sul prezzo. Il volume personale esterno, le promozioni, il book storico, le precedenti tariffe e i precedenti minimi non sono ricostruiti. Queste ipotesi si applicano sia al PAC ETH sia alla regola. Per il PAC VT si addebita 1 USD + 3 bp per lato in base e rolling, 2 USD + 6 bp in stress.

| Triennio, Kraken, Δ sul PAC ETH | Base USD | Stress USD | Tariffa mobile USD |
|---|---:|---:|---:|
| EMA, 0 USD/mese | 2.770,80 | 1.285,23 | 3.361,59 |
| EMA, 500 USD/mese | 10.519,42 | 8.152,94 | 11.574,92 |
| EMA, conferma 3, 0 USD/mese | -1.905,58 | -2.761,85 | -1.811,82 |
| EMA, conferma 3, 500 USD/mese | 4.105,43 | 2.726,72 | 4.240,00 |

## Controlli di provenienza

Lo ZIP64 pubblico Kraken fornisce i dati nativi giornalieri e orari. Le due componenti ETH/USD sono state lette tramite HTTP Range e controllate con il CRC32 ZIP. L’impronta SHA-256 locale identifica separatamente i due CSV. Il digest completo delle cinque parti distribuite dal fornitore rimane distinto dal controllo dei due membri effettivamente letti. Su 192 ore in otto date preregistrate, la ricomposizione delle quattro quotazioni OHLC e del numero di transazioni ha riprodotto tutte le candele giornaliere. La recente REST restituisce lo stesso prezzo di chiusura e lo stesso numero di transazioni in 662 giornate sovrapposte. Escluse la giornata ancora aperta e le date senza scambi. L’archivio più REST copre 4.125 giornate dal 7 agosto 2015 al 27 novembre 2026. Il 12 gennaio 2018 è la sola giornata priva di candela nel periodo di simulazione dal 2017. I conti mantengono l’ultimo prezzo noto e la regola non esegue in quel giorno. [Dati ufficiali Kraken](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data) · [Descrizione endpoint OHLC](https://docs.kraken.com/api/docs/rest-api/get-ohlc-data/)

Lo storico dei prezzi e l’HTML tariffario rimangono nel deposito locale. Nel repository vi sono algoritmi, impronte e statistiche dei conti simulate. I diciassette scaglioni attuali e la data del materiale sono documentati separatamente dal modello dei costi storici. Per uso dei dati grezzi valgono i termini del fornitore. [Termini Kraken](https://www.kraken.com/legal) · [Origine e data di registrazione delle regole](prereg.json)

## Riprodurre e verificare

Il primo comando verifica il fascicolo pubblico, i 36 conti originari di MULTI-01, i TWR annuali e i flussi attualizzati dei 792 conti rappresentati nelle 264 righe. Il secondo esegue i quattro test unitari. Il terzo ricalcola il fascicolo con i file originali e la versione dei dati MULTI-01 fissata nel sorgente. Per un nuovo calcolo in altra data usare gli input con gli hash archiviati oppure scrivere in una nuova directory con una copia del prereg; il REST recente e la struttura del download del fornitore evolvono nel tempo. Il downloader confronta i digest prima di riusare il deposito privato esistente.

```sh
python3 risultati/MULTI-02/exchange/verifica.py
python3 -m unittest discover -s tests -p test_multi02_eth_venue.py
OPENBLAS_NUM_THREADS=1 python3 -m lean.multi02.eth_venue --out risultati/MULTI-02/exchange --prior risultati/MULTI-01
```
