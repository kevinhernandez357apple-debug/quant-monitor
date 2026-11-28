# Quattro strategie su XAU/USD a confronto

**Dal 2017 al 13 novembre 2026 il momentum a sei mesi ha portato 10.000 USD a 18.086 USD. L’incrocio di medie a 20 e 100 sedute ha chiuso a 15.736 USD. La posizione passiva sullo stesso prodotto ha raggiunto 24.682 USD.** L’analisi usa candele da 15 minuti, spread storico e costi di finanziamento ipotizzati. I periodi hanno ciascuno un conto iniziale di 10.000 USD, senza reintegri durante il test.

## Ipotesi prefissate

- **Momentum.** Alla prima rilevazione utile delle 16:00 di Londra di ogni mese si confronta il prezzo bid con quello di 126 rilevazioni prima. Se è più alto si detiene oro, altrimenti liquidità. Quando la direzione resta la stessa si mantiene la quantità.
- **Medie mobili.** Alle 16:00 di Londra si compra se la media a 20 rilevazioni è sopra quella a 100 e si vende allo scoperto nel caso opposto. Una parità chiude la posizione.
- **Rottura del range mattutino.** Si registra il massimo e il minimo delle quattro candele dalle 08:00 alle 09:00 di Londra. Fra le 09:00 e le 12:00 si negozia la prima chiusura bid esterna al range. Lo stop dista dal prezzo eseguito quanto l’ampiezza del range. Uscita a fine sessione alle 16:00, con una sola opportunità per giorno.
- **Rientro nelle bande.** Nella stessa finestra di ingresso si compra quando il prezzo rientra da sotto nella fascia della media a 20 barre ±2 deviazioni standard. L’ingresso short è speculare. Ogni chiusura è confrontata con le bande delle 20 barre precedenti. Si esce alla media, allo stop distante due deviazioni standard dal prezzo eseguito o alle 16:00. Una sola opportunità per giorno.
- **Posizione passiva.** Dopo la prima candela feriale del periodo si acquista oro con il medesimo budget iniziale dell’85% e si mantiene la quantità fino al termine, con gli stessi costi della posizione long nelle strategie attive.

Entrambe le strategie intraday attendono la successiva apertura disponibile se manca una quotazione. Gli orari seguono l’ora legale di Londra. Le esclusioni di barre del fine settimana riguardano i segnali; le quotazioni disponibili alimentano la valutazione e gli stop.

Lo studio di Moskowitz, Ooi e Pedersen documenta la persistenza dei rendimenti su molteplici contratti futures e forward. Il suo risultato su un portafoglio diversificato motiva lo studio del momentum. La regola qui calcolata con 126 osservazioni, solo long o liquidità, costituisce un test distinto sull’oro spot. [Articolo originale gratuito](https://fairmodel.econ.yale.edu/ec439/mosk.pdf)

## Tre finestre distinte

Le regole, i parametri, i costi e il criterio di accettazione sono stati fissati prima del calcolo. Il blocco 2011–2016 è il periodo di sviluppo. Il 2017–2026 è successivo nel tempo, ma i prezzi erano già stati consultati per altre regole nel progetto. Il 2004–2008 è una verifica retrospettiva su dati reperiti per questo studio, con inizializzazione da maggio 2003. Ogni finestra usa dati anteriori per inizializzare le medie.

Per il 2003–2008 due distribuzioni dei dati Dukascopy coincidono su tutti i 138.923 timestamp. Nel 99,80% delle barre tutti gli otto prezzi concordano entro mezzo centesimo. Un confronto su una terza serie etichettata OANDA in gennaio e luglio 2008 conferma l’allineamento orario. [Prima distribuzione](https://www.kaggle.com/datasets/vinhnguyencng/xauusd-m1-w-2003-2026-open21-22hutc) · [Seconda distribuzione](https://evtradelabs.com/data)

### 2004–2008

| Regola | Saldo base USD | Crescita annua composta | Calo massimo | Operazioni | Anni positivi | Anni ≥15% | Peggior anno completo | Saldo costi elevati USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Momentum a 6 mesi | 14.476,56 | 7,68% | 23,33% | 5 | 3/5 | 1/5 | −3,64% | 13.096,05 |
| Incrocio medie 20/100 | 6.003,84 | −9,70% | 46,19% | 28 | 1/5 | 1/5 | −22,02% | 5.576,13 |
| Rottura del range mattutino | 5.998,55 | −9,71% | 49,50% | 1044 | 1/5 | 0/5 | −21,16% | 4.418,18 |
| Rientro nelle bande | 3.805,21 | −17,56% | 62,24% | 1013 | 0/5 | 0/5 | −26,95% | 2.924,15 |
| Oro mantenuto (riferimento) | 17.473,11 | 11,80% | 34,54% | 1 | 5/5 | 2/5 | 1,98% | 15.652,40 |

### 2011–2016

| Regola | Saldo base USD | Crescita annua composta | Calo massimo | Operazioni | Anni positivi | Anni ≥15% | Peggior anno completo | Saldo costi elevati USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Momentum a 6 mesi | 10.216,12 | 0,36% | 19,93% | 6 | 4/6 | 0/6 | −5,02% | 9.496,08 |
| Incrocio medie 20/100 | 7.767,29 | −4,12% | 39,47% | 22 | 2/6 | 0/6 | −16,06% | 6.758,49 |
| Rottura del range mattutino | 7.131,14 | −5,48% | 30,33% | 1298 | 2/6 | 0/6 | −9,78% | 6.115,19 |
| Rientro nelle bande | 7.479,42 | −4,73% | 25,36% | 1107 | 0/6 | 0/6 | −6,79% | 6.555,79 |
| Oro mantenuto (riferimento) | 6.908,71 | −5,98% | 49,15% | 1 | 3/6 | 0/6 | −27,99% | 5.409,85 |

### 2017–13 novembre 2026

| Regola | Saldo base USD | Crescita annua composta | Calo massimo | Operazioni | Anni positivi | Anni ≥15% | Peggior anno completo | Saldo costi elevati USD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Momentum a 6 mesi | 18.086,07 | 6,19% | 27,78% | 9 | 4/9 | 3/9 | −8,59% | 14.233,22 |
| Incrocio medie 20/100 | 15.736,26 | 4,70% | 23,49% | 27 | 6/9 | 2/9 | −14,58% | 13.881,99 |
| Rottura del range mattutino | 8.598,04 | −1,52% | 27,69% | 2160 | 2/9 | 0/9 | −8,47% | 6.899,46 |
| Rientro nelle bande | 7.600,38 | −2,74% | 27,20% | 1758 | 1/9 | 0/9 | −5,59% | 6.697,17 |
| Oro mantenuto (riferimento) | 24.681,86 | 9,59% | 34,39% | 1 | 6/9 | 3/9 | −6,12% | 20.278,45 |

Nel blocco successivo 2017–2026 il momentum ha concluso solo 9 operazioni. Due sono state positive dopo i costi. Il 2025 da solo ha reso il 49,32%. Con la regola delle due medie lo stesso anno ha reso il 46,18%. Nel 2011–2016 il momentum ha chiuso a 10.216 USD con i costi base e a 9.496 USD nello scenario di costo elevato. Nessuna delle quattro strategie soddisfa il criterio prefissato di saldo positivo sia nello sviluppo sia nella verifica successiva con entrambi i modelli di costo. Nessuna ha guadagnato il 15% in tutti gli anni completi.

## Rendimenti annuali con costi base

Il momentum ha un saldo finale positivo in tutti e tre gli intervalli con i costi base. Supera il 15% in 4 dei 20 anni completi studiati. Fra 2017 e 2026 il suo drawdown di 27,78% è inferiore al 34,39% del riferimento passivo. La frequenza limitata, 20 operazioni complessive nelle tre simulazioni base, rende incerta la ripetibilità del risultato. Il dato che affinerebbe maggiormente la stima è lo storico degli swap effettivi XAU/USD del broker, compresi il verso della posizione e il giorno di addebito multiplo. [Come OANDA calcola il finanziamento dei metalli](https://www.oanda.com/bvi-en/cfds/financing-costs/)

| Anno | Momentum a 6 mesi | Incrocio medie 20/100 | Rottura del range mattutino | Rientro nelle bande | Oro mantenuto (riferimento) |
|---|---:|---:|---:|---:|---:|
| 2004 | −2,12% | −20,41% | −21,06% | −26,95% | 1,98% |
| 2005 | 11,66% | −14,12% | −21,16% | −19,77% | 12,67% |
| 2006 | 11,65% | −4,03% | −3,83% | −18,10% | 17,80% |
| 2007 | 23,12% | 17,36% | −7,99% | −17,74% | 26,05% |
| 2008 | −3,64% | −22,02% | 8,92% | −3,63% | 2,42% |
| 2011 | 4,95% | −0,02% | −9,78% | −6,64% | 6,13% |
| 2012 | 0,20% | −8,47% | −8,99% | −2,40% | 3,39% |
| 2013 | −5,02% | 12,74% | 3,07% | −6,46% | −27,99% |
| 2014 | 1,91% | −14,00% | −7,59% | −6,79% | −4,53% |
| 2015 | −0,34% | −16,06% | 0,56% | −3,76% | −12,54% |
| 2016 | 0,71% | 4,29% | −9,32% | −2,18% | 4,73% |
| 2017 | −0,58% | −14,58% | −4,51% | −3,98% | 8,01% |
| 2018 | −6,85% | 3,22% | 4,99% | −5,04% | −3,81% |
| 2019 | 12,26% | −0,48% | −0,08% | −3,46% | 13,00% |
| 2020 | 18,91% | 6,39% | 7,45% | −4,07% | 19,53% |
| 2021 | −8,59% | −10,27% | −8,47% | −3,33% | −6,12% |
| 2022 | −1,29% | 3,23% | −0,94% | −5,59% | −3,16% |
| 2023 | −1,85% | 2,56% | −3,71% | −3,28% | 9,94% |
| 2024 | 17,88% | 16,55% | −5,00% | 0,01% | 24,42% |
| 2025 | 49,32% | 46,18% | −5,64% | −0,67% | 63,83% |
| 2026 parziale | −6,14% | 4,14% | 2,08% | 2,64% | −13,67% |

## Esecuzione, rischio e limiti

Tutte le decisioni usano i prezzi disponibili a chiusura candela. L’ordine di mercato viene eseguito all’apertura successiva, su ask per acquistare e su bid per vendere. Gli stop long usano il minimo bid, gli stop short il massimo ask. Un gap attraverso lo stop viene eseguito al prezzo d’apertura più sfavorevole. Si richiede margine del 100%, con budget d’ingresso pari all’85% del patrimonio liquidabile e arrotondamento per difetto a once intere. Le due strategie intraday limitano inoltre allo 0,75% il rischio teorico allo stop. Le strategie di trend e il benchmark possono mantenere la posizione overnight. Nello scenario base si pagano 0,05 USD per oncia per lato e un finanziamento del 3% annuo sul controvalore della posizione long o short a cavallo della mezzanotte UTC; nello stress il costo sale a 0,15 USD e al 6%. Si usano i giorni civili trascorsi. La liquidità non produce interessi. L’eventuale posizione finale è liquidata. Queste soglie sono ipotesi uguali per tutti, incluse le posizioni passive sul medesimo prodotto rolling. Il costo di detenere oro fisico è differente.

Il drawdown misura la perdita da un massimo precedente del patrimonio, rilevato a ogni chiusura M15 e a ogni uscita. Le escursioni dentro una candela possono essere maggiori. La crescita annua composta include il 2026 parziale per il blocco recente. Il conteggio degli anni completi lo esclude. Il registro riporta per ciascuna posizione istanti UTC di entrata e uscita, once con segno, quotazioni eseguite, finanziamento totale in USD e motivo della chiusura.

Un secondo calcolo ricostruisce il conto a partire da prezzi e operazioni, includendo prezzi eseguiti, costi, stop, saldi mensili, rendimenti annuali e drawdown. I test su serie sintetiche controllano la generazione dei segnali, il cambio d’ora e la gestione delle barre mancanti. Le quotazioni provengono da archivi reali di bid e ask, inclusi HistData e dati Dukascopy ridistribuiti. Il pacchetto contiene provenienza e controlli per ogni serie. TradingView usa il feed del grafico e il suo simulatore. Il Pine usa 0,25 USD/oncia per lato come approssimazione su un singolo prezzo, arrotonda lo stop al tick e non addebita il finanziamento del calcolo Python. Il Pine è stato controllato fuori dall’app e non è stato compilato in TradingView. [Esecuzione degli ordini TradingView](https://www.tradingview.com/pine-script-docs/concepts/strategies/#broker-emulator) · [Specifiche HistData](https://www.histdata.com/f-a-q/data-files-detailed-specification/) · [Mirror dei minuti Dukascopy 2010–2021](https://github.com/kevingtlin/Market-Data-Lab/tree/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7)

## Ripetere la simulazione

Dalla cartella estratta del pacchetto, usare Python 3 con il database dei fusi orari. Nel pacchetto sono inclusi le quotazioni, il protocollo, i risultati e i registri delle operazioni.

```bash
mkdir -p replica
python3 studio_xau.py replica/nuovo.json oro-2003-2008.json.gz --start 2004-01-01 --end 2009-01-01
python3 studio_xau.py replica/sviluppo.json oro-pre2013.json.gz xauusd-2013-2021.json.gz --start 2011-01-01 --end 2017-01-01
python3 studio_xau.py replica/verifica.json xauusd-2013-2021.json.gz aligned-2022-2026.json.gz --start 2017-01-01 --end 2026-11-14
```
