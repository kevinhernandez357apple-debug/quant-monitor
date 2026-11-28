# MULTI-02 · 48 proposte iniziali e quattro verifiche successive

Astra Pro, nella finestra comune 2023–2025 cinque delle 48 proposte superano sul saldo entrambi i PAC con versamenti mensili di 500 USD. Tre vi riescono anche partendo dai soli 10.000 USD iniziali. Nessuna soddisfa in questa finestra il requisito di battere entrambi in ogni anno con drawdown entro il 35%. Le cinque vincenti con versamenti superano anche il terzo paniere prefissato. Il superamento dei PAC riguarda il saldo di liquidazione del conto simulato. [Tutte le 52 righe con versamenti](confronti-500.md) · [Senza nuovi versamenti](confronti-0.md)

| Regola, costi base | Saldo con apporti | Eccesso sul PAC proprio | Eccesso su VT | Drawdown | Eccesso sul PAC proprio senza apporti |
|---|---:|---:|---:|---:|---:|
| Rotazione VT / Xetra-Gold | 54.072,73 | +6.482,57 | +13.459,21 | 14,01% | +2.527,19 |
| Rotazione VT / Xetra-Gold con filtro direzionale | 51.381,91 | +3.791,76 | +10.768,39 | 14,01% | +717,13 |
| ETH EMA 16/64 | 56.242,31 | +10.693,31 | +15.628,79 | 40,26% | +2.894,28 |
| ETH EMA 16/64 con conferma | 49.288,45 | +3.739,45 | +8.674,93 | 46,65% | −2.225,92 |
| ETH SMA 20/100 | 49.500,12 | +3.951,12 | +8.886,60 | 43,28% | −2.365,97 |

Le due regole VT / Xetra-Gold investono nello strumento meglio classificato per rendimento passato. Con due candidati la normalizzazione per volatilità lascia un solo strumento selezionato. È il filtro direzionale della combinazione a poter mantenere il capitale liquido. Entrambe vincono il 2024 e il 2025. La frequenza limitata a tre annualità e la scelta esplorativa di questo universo riducono la portata della conclusione. Nessun risultato è una validazione prospettica. I genitori ETH riproducono la finestra già esaminata in MULTI-01.

Un secondo programma ha ricostruito da CSV le due strategie VT / Xetra-Gold e il rispettivo PAC con aritmetica decimale e un calendario di ordini indipendente. In otto combinazioni di strategia, costi e flussi ha controllato 128 valori di saldo, ordini, commissioni, TWR, drawdown e rendimenti annuali. Lo scarto massimo nei saldi è 0,00000000007 USD. Questa verifica controlla la contabilità sullo stesso feed. [Verifica di replica](verifica-rotazioni.json) · [Implementazione indipendente](../../../lean/multi02/verify_rotation.py)

## Struttura del confronto

Ogni lotto comprende otto proposte su singolo strumento e quattro portafogli con un unico saldo USD. I 32 test singoli includono SMA 20/100 e ritorno alla media su tutte le sette linee. Su ETH, BTC, QQQ, SPY e Xetra-Gold lo stesso segnale EMA 16/64 ha esposizione piena, limite del 65% o allocazione in funzione della volatilità. Su ETH si ripete la terna anche con conferma di tre osservazioni. La famiglia di ritorno alla media usa la media dei 20 prezzi precedenti e una distanza d’ingresso di 1,75 deviazioni standard. La linea Forex usa soltanto la conversione a pronti EUR/USD.

I sedici portafogli condivisi incrociano quattro universi con quattro regole. La rotazione ordina il rendimento da 364 a 28 giorni prima di ogni decisione. Il portafoglio di volatilità normalizza l’inverso della volatilità di 26 rendimenti settimanali, senza leva. La combinazione ordina il momentum e applica media a 100 osservazioni e pesi inversi alla volatilità. L’ultima famiglia acquista i peggiori rendimenti relativi degli ultimi 28 giorni se negativi. Gli universi comprendono i tre ETF azionari, VT con BTC ed ETH, VT con il certificato in oro e un universo dei sei strumenti senza Forex. [Fonti, sezioni, ipotesi e adattamenti per ciascuna proposta](prereg.json)

Per i singoli si usa il PAC sullo stesso strumento. Per i portafogli il PAC proprio assegna ogni nuovo dollaro in parti uguali alle componenti dello stesso universo e mantiene le posizioni acquistate. Il secondo confronto è il PAC globale VT. Un terzo paniere fisso investe stabilmente ogni apporto per il 50% in VT, 30% in SPY e 20% in QQQ. Questo paniere ha esposizioni azionarie sovrapposte e conserva lo storico necessario al confronto ETF esteso. Le spese usano i due scenari MULTI-01, inclusa custodia annuale allo 0,36% sull’ETC e penalità del 2% annuo solo nello stress della posizione in EUR.

Il simulatore di portafoglio fissa ordini e quantità di vendita con le quotazioni già disponibili prima del giorno della decisione. Ogni gamba attende il primo prezzo del proprio mercato. Gli acquisti che dipendono da vendite attendono il giorno di calendario seguente all’ultima vendita effettiva, poi spendono gli importi USD già riservati. Per gli ordini acquistati con denaro già disponibile il prezzo simulato è la successiva chiusura nativa. Le valutazioni continuano sui fine settimana crypto. Le frazioni sono teoriche; il conto dei prezzi di riferimento multiasset differisce dal test ETH su un exchange identificato. [Contabilità dei portafogli](../../../lean/multi02/portfolio.py) · [Test sulle vendite, sui flussi e sulla causalità](../../../tests/test_multi02_core.py)

## Rischio, flussi e storia precedente

Su ETH EMA immediata, limitare il target al 65% porta il drawdown con versamenti dal 40,26% al 27,74%, e il saldo da +10.693,31 a −272,12 USD rispetto al PAC ETH. Col budget annuo di volatilità del 15% su 63 osservazioni, il drawdown scende al 9,54%, l’eccesso scende a −14.711,45 USD. Il target di rischio è diviso per la volatilità annualizzata, limitato al 100% e arrotondato per difetto in cinque passi. Inizializzazione pari ad almeno 252 osservazioni native. Per i segnali a singolo strumento 252 osservazioni crypto rappresentano 252 giorni di calendario; sugli ETF corrispondono approssimativamente a un anno di borsa. I portafogli confrontano invece identici intervalli di calendario e rendimenti settimanali.

Ogni finestra ricomincia da 10.000 USD con zero o 500 al mese dal secondo mese. Il TWR elimina il flusso all’inizio della giornata e scala geometricamente su 365,25 giorni. Lo XIRR risolve i flussi datati ACT/365, con incasso terminale alla mezzanotte successiva all’ultima chiusura. Per la versione ETH con conferma, sul triennio con versamenti TWR annualizzato 29,70% e XIRR 30,82%. Il profilo senza versamenti dà rispettivamente 30,23% e 30,21%; il PAC ETH stesso cresce più velocemente sul capitale iniziale.

I record conservano annualità e saldi delle strategie e di ogni PAC per i due costi e i due flussi. La storia nativa di SPY parte nel 1995 e quella QQQ nel 2001, con la prima annualità completa successiva al warm-up. Per quei conti il PAC VT non era disponibile all’avvio. I confronti appaiati con VT e con il paniere fisso partono nel 2010 per i tre ETF. Per ETH la storia analizzata parte nel 2017 e per Xetra-Gold nel 2022. Il pilota include separatamente le finestre native, quelle con benchmark comparabili e, quando disponibile, la finestra pre-2019 con conti riavviati. Le finestre possono sovrapporsi. [Risultati compressi, tutte le annualità](batches/) · [Indici per periodo e scenario](indice.json)

Ho inoltre ricalcolato **tutte e 118 le configurazioni MULTI-01** per i due profili, nelle tre finestre originarie. I 2.124 conti del caso da 500 USD coincidono con l’archivio nei saldi, TWR, drawdown, commissioni, numero di ordini e annualità. Nel triennio senza versamenti soltanto ETH EMA immediata supera entrambi i PAC con i due livelli di costo. [Sintesi del ricalcolo](legacy-flows/sintesi.json) · [Risultati e XIRR per ogni conto](legacy-flows/results.json.gz)

## Lotti successivi e limiti

Le 48 specifiche sono state registrate alle 15:52:48 UTC del 28 novembre 2026. Prima di ogni esecuzione del lotto successivo è stata registrata la revisione del precedente. Dopo ognuno dei quattro lotti il processo ha scelto il portafoglio con le maggiori commissioni nello sviluppo base con versamenti e ha scritto un nuovo piano per provarne il ribilanciamento trimestrale. Il quinto lotto conclude questi quattro test. Due soddisfano il criterio di prosecuzione nello sviluppo, rotazione e ritorno alla media nell’universo VT/BTC/ETH. Nessuna delle quattro figlie supera entrambi i PAC nella validazione comune 2023–25. La loro verifica di esecuzione su fonti indipendenti è la prossima domanda. [Origine dei piani](next/) · [Decisioni dei singoli lotti](reviews/)

Il processo è stato avviato nel turno interattivo. Le trasformazioni dei quattro figli erano definite a priori. L’attribuzione di una proposta a una specifica esecuzione della ricorrenza Codex richiede una distinta ricevuta del turno schedulato. La prima esecuzione del motore ha rifiutato una conversione di booleani NumPy prima di registrare qualsiasi esito di lotto; la correzione riguarda la serializzazione e il disegno conserva gli stessi byte.

Dalla radice del progetto operativo si possono rifare le simulazioni con Python e NumPy. Gli script usano per impostazione predefinita lo snapshot privato MULTI-01.

```sh
python3 -m lean.multi02.design
OPENBLAS_NUM_THREADS=1 python3 -m lean.multi02.run
OPENBLAS_NUM_THREADS=1 python3 -m lean.multi02.legacy_flows
python3 -m lean.multi02.report
python3 -m unittest discover -s tests -p test_multi02_core.py -q
```
