# Impulse + Oracle Ricerca su oro a 15 minuti

**Seguendo un unico conto XAU/USD da 10.000 USD dal 2018 al 13 novembre 2026, la strategia ha chiuso a 9.684,36 USD.** Ha eseguito 698 operazioni e ha mancato il +15% in ciascuno degli otto anni completi. La verifica usa le ricostruzioni di Impulse Marker e The Oracle. I dati disponibili non consentono di confrontare ogni freccia con gli indicatori originali.

## Conto continuo con reinvestimento

Il conto parte una sola volta. Il dimensionamento di ogni ordine usa il capitale disponibile, in once intere. Lo spread è quello delle quotazioni storiche bid/ask a 15 minuti. Il 2026 parziale contribuisce al saldo e alla crescita composta.

| Scenario | Saldo finale | Crescita annua composta | Calo massimo dal picco | Anni completi ≥15% |
|---|---:|---:|---:|---:|
| Base | 9.684,36 USD | −0,36% | 22,56% | 0/8 |
| Costi e finanziamento più elevati | 8.772,23 USD | −1,47% | 29,39% | 0/8 |

Il miglior anno completo nel test base è il 2025 con **+9,53%**. Le tabelle per finestre separate qui sotto attribuiscono invece **+15,59%** al 2025. La seconda finestra riparte con 10.000 USD nel 2022, mentre il conto continuo porta avanti le perdite del 2018–2021. Il capitale diverso può cambiare il numero di once negoziate. Per ripetere il conto continuo, usare la versione del simulatore presente in questa cartella, gli stessi due archivi di prezzi del pacchetto e la modalità `continuo` al posto di `verifica`.

## Regola e rischio assunto

**BUY** quando Impulse è rialzista, il prezzo chiude sopra la media semplice a 960 candele e il momentum di Oracle, ancora sotto zero, incrocia verso l’alto il proprio valore di due candele prima. **SELL** quando Impulse è ribassista, il prezzo chiude sotto la stessa media e il momentum, ancora sopra zero, incrocia verso il basso il proprio valore di due candele prima. Impulse usa una media a 70 periodi e bande con moltiplicatore 1,2. Il momentum è una media di Hull a 50 periodi della variazione di prezzo su 50 candele. [Script Pine della strategia](ImpulseOracleRicerca.pine) · [Indicatore pubblico di AlgoAlpha](https://www.tradingview.com/script/tHK4O1Fi-Zero-Lag-Trend-Signals-MTF-AlgoAlpha/) · [Indicatore pubblico di BigBeluga](https://www.tradingview.com/script/frV6xCiE-Momentum-Shift-Bigbeluga/)

Il segnale si conferma a candela chiusa. L’ordine entra alla prima apertura successiva disponibile. La posizione long esce dopo una chiusura sotto il minimo delle **240 candele precedenti**. La posizione short esce dopo una chiusura sopra il massimo corrispondente. Un segnale opposto può invertire la posizione. Il sistema prevede uno stop a **3 ATR(70)** dal prezzo eseguito e lascia correre i profitti senza un target fisso.

La quantità è espressa in once intere. Si sceglie la quantità più piccola fra quella consentita dal rischio teorico allo stop (**0,75%** del patrimonio) e quella coperta dal budget d’ingresso (**85%** del patrimonio). Una quantità inferiore a un’oncia fa saltare l’ingresso. Il simulatore richiede margine del 100% e verifica il capitale disponibile all’esecuzione. Uno stop attraversato da un gap può produrre una perdita superiore al rischio calcolato.

## Selezione sui quattro anni 2014–2017

Il 2013 inizializza gli indicatori. Il protocollo confronta quattro regole prestabilite. BO96 e BO480 entrano alla rottura, rispettivamente, di 96 o 480 candele con trend e momentum concordi. PB48 e PB240 entrano sulla svolta di Oracle in direzione di Impulse e della media a 960 candele. Le uscite usano 48 o 240 candele. Il criterio richiede almeno 20 operazioni, poi ordina le varianti per numero di anni con rendimento almeno del 15%, rendimento dell’anno peggiore e infine mediana annua. Tutte raggiungono le 20 operazioni. Nessuna raggiunge il 15% in alcun anno di selezione. PB240 ottiene il miglior anno peggiore (**+1,32%**) e viene fissata per tutte le verifiche successive.

| Regola | 2014 | 2015 | 2016 | 2017 | Minimo annuo | Massimo annuo | Operazioni |
|---|---:|---:|---:|---:|---:|---:|---:|
| BO96 | −0,36% | −5,81% | −0,88% | −0,47% | −5,81% | −0,36% | 717 |
| BO480 | −6,79% | −1,33% | +7,84% | +4,13% | −6,79% | +7,84% | 252 |
| PB48 | +2,11% | −5,23% | −5,91% | +6,90% | −5,91% | +6,90% | 417 |
| PB240 | +3,18% | +7,77% | +1,32% | +7,54% | +1,32% | +7,77% | 277 |

## Verifica riservata e replica sullo storico recente

La verifica riservata usa il 2018–2021. La replica usa il 2022–13 novembre 2026, uno storico già consultato durante il lavoro sulla versione precedente. Ogni finestra parte con **10.000 USD** e nessuna posizione. Il capitale e le posizioni proseguono da un anno all’altro entro ogni finestra. Il rendimento annuale divide la variazione del patrimonio per il patrimonio della fine dell’anno precedente. Le posizioni aperte si valutano al prezzo di liquidazione, comprese le commissioni stimate di uscita. La posizione finale viene liquidata. Il periodo 2026 termina il 13 novembre alle 21:45 UTC ed è escluso dal conteggio degli anni completi.

Il **drawdown (DD)** è la massima perdita percentuale da un precedente picco del patrimonio. Per ciascuna riga il picco annuale riparte dal capitale di inizio anno. Il calcolo monitora le chiusure M15 e le uscite eseguite. Un calo all’interno di una candela può essere maggiore.

| Anno | V2 base | V2 stress | DD V2 base | DD V2 stress | V1 a 1 oncia | Oro buy & hold |
|---|---:|---:|---:|---:|---:|---:|
| 2018 | −4,72% | −7,16% | 9,40% | 11,48% | −0,80% | −1,28% |
| 2019 | −5,47% | −7,33% | 10,77% | 11,39% | +0,03% | +14,27% |
| 2020 | −1,71% | −1,46% | 13,52% | 12,20% | −2,38% | +20,26% |
| 2021 | −6,69% | −8,23% | 11,02% | 10,59% | −1,03% | −3,04% |
| 2022 | −1,34% | −3,14% | 8,93% | 10,06% | +1,19% | −0,25% |
| 2023 | +8,45% | +6,22% | 6,51% | 7,76% | −0,34% | +9,59% |
| 2024 | −3,68% | −6,91% | 9,76% | 11,09% | −1,13% | +20,55% |
| 2025 | +15,59% | +14,90% | 9,20% | 10,22% | +1,53% | +51,43% |
| 2026 parziale | +7,04% | +7,79% | 8,31% | 9,05% | −0,42% | −8,85% |

La V2 chiude in positivo in **2 degli 8 anni completi** in entrambi gli scenari. Il benchmark v1 applica la precedente regola E a un’oncia fissa. Il benchmark passivo compra oro alla prima apertura ask della finestra, entro un budget dell’85% del capitale iniziale, e mantiene il resto in contanti senza interessi o ribilanciamento. L’arrotondamento consente 6 once nel primo periodo e 4 nel secondo. La colonna passiva e la v1 includono spread osservato e 0,05 USD per oncia per lato.

| Finestra | Capitale finale V2 base | Capitale finale V2 stress | DD complessivo base / stress | Operazioni base / stress | Capitale finale V1 | Capitale finale oro |
|---|---:|---:|---:|---:|---:|---:|
| 2018–2021 | 8.261,03 $ | 7.780,09 $ | 20,05% / 24,51% | 340 / 340 | 9.587,16 $ | 13.153,18 $ |
| 2022–2026 (parziale) | 12.750,61 $ | 11.861,83 $ | 13,05% / 14,67% | 359 / 358 | 10.080,35 $ | 18.189,58 $ |

Nel modello base la V2 ha negoziato **2–7 once** nella prima finestra e **1–5 once** nella seconda. L’esposizione massima misurata durante i trade è stata rispettivamente **85,91%** e **85,61%** del patrimonio. Nello scenario di stress i massimi sono **86,90%** e **85,54%**. Il movimento di prezzo dopo il segnale può portare l’esposizione oltre il budget d’ingresso. Tutti gli ordini simulati hanno superato il controllo del capitale all’esecuzione.

Per isolare l’effetto della quantità, ho ripetuto la v1 con lo stesso metodo di dimensionamento della v2 e il suo stop originario a 2,5 ATR. Con 10.000 USD per finestra e costi base, la v1 ridimensionata chiude il 2018–2021 a 8.297,02 USD e il periodo recente a 10.462,37 USD, contro 8.261,03 USD e 12.750,61 USD della v2. La v2 ha migliorato il periodo recente, ma la verifica riservata non mostra un miglioramento. Le differenze con la v1 a un’oncia riflettono anche la diversa esposizione.

## Quotazioni, costi e riproduzione

Queste cifre derivano da una simulazione esterna in Python. Per il 2013–2021 e per il 2023 si usano quotazioni Dukascopy bid e ask a un minuto aggregate a 15 minuti, scaricate a una revisione fissa del mirror Market-Data-Lab. Per il 2022 e il 2024–2026 si usano i tick bid e ask di HistData aggregati a 15 minuti. Le barre del 2023 provengono dal mirror per i vuoti diurni negli archivi HistData. L’allineamento a UTC delle barre recenti è stato controllato confrontando i prezzi tra le due serie, compreso lo scarto estivo di un’ora. [Archivio Dukascopy](https://www.dukascopy.com/api/data/get/historical-data-export) · [Revisione dei dati utilizzati](https://github.com/kevingtlin/Market-Data-Lab/tree/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7) · [Specifiche HistData](https://www.histdata.com/f-a-q/data-files-detailed-specification/)

Il modello base acquista su ask, vende su bid e applica **0,05 USD per oncia per lato**. Lo stop long viene controllato sul minimo bid e lo short sul massimo ask. In caso di attraversamento del livello tra due barre, si usa il primo prezzo d’apertura disponibile se più sfavorevole. Lo stress porta il costo a **0,15 USD per oncia per lato** e addebita il **4% annuo** sul controvalore per i giorni di calendario trascorsi con posizione aperta a mezzanotte UTC. Questa è un’ipotesi di finanziamento. Swap effettivi del broker, profondità, ordine di coda, latenza e slittamento oltre spread e gap non sono misurati. La quantità dipende dal patrimonio, quindi i costi possono cambiare le posizioni successive e anche il confronto in un singolo anno.

Il Pine usa le candele standard **OANDA:XAUUSD** a 15 minuti e una commissione sostitutiva fissa di **0,25 USD per oncia per lato**. Differenze di feed, storico caricato e costi possono cambiare i segnali e il risultato mostrato da TradingView. Il requisito minimo di inizializzazione è di 960 barre, inclusa la candela corrente.

Eseguire i comandi dalla cartella del pacchetto che contiene i due archivi compressi e i moduli Python. Le cartelle di destinazione seguenti conservano gli esiti separatamente dai dati di partenza. [Calcolo della ricerca](verifica_ricerca.py) · [Calcolo degli indicatori e della v1](verifica.py)

```bash
mkdir -p risultati-ricalcolati
python3 verifica_ricerca.py selezione xauusd-2013-2021.json.gz risultati-ricalcolati/scelta.json
python3 verifica_ricerca.py verifica xauusd-2013-2021.json.gz risultati-ricalcolati/esiti.json --recent aligned-2022-2026.json.gz --rule PB240
```

Il primo comando Python seleziona PB240 sul solo 2014–2017. Il secondo scrive gli esiti annui e i quattro registri delle operazioni simulate. La prova conferma che la regola può essere eseguita con dati disponibili al momento del segnale. I risultati storici, in particolare i quattro anni consecutivi in perdita nella verifica riservata, non sostengono un rendimento minimo del 15% annuo.
