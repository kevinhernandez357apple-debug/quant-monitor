# SCALP-05 · Cosa rimane dopo spread, ritardo e commissioni

Astra Pro, tutte le dodici strategie hanno perso sul periodo comune dal 1º gennaio 2017 al 30 settembre 2026. Su EUR/USD hanno comunque fatto meglio del PAC sul medesimo contratto a margine. Il passivo paga finanziamento ogni notte e perde il 3,91% annuo. La liquidità USD a interesse zero avrebbe conservato il capitale iniziale. Su XAU/USD tutte le regole hanno perso anche rispetto al PAC del contratto, che ha reso il 10,22% annuo. Nello stesso periodo VT ha reso il 12,44%. [Conti e rendimenti per anno](conti.json.gz) · [Classifiche complete, PAC inclusi](classifiche.json)

Il conto base sotto parte da 10.000 USD senza versamenti periodici. Il costo è la somma in USD di commissioni, metà spread effettivo a ciascuno dei due lati, slippage e finanziamento. «Anni vinti» conta il TWR annuo strettamente superiore al PAC dello strumento nei nove anni completi 2017–2025. Il 2026 è parziale. Le percentuali sono composte e annualizzate.

| Strumento | Regola | CAGR netto | PAC strumento | DD giornaliero | Trade/anno | Minuti medi | Costi USD | Anni vinti |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| EURUSD | QI5 | -0,01% | -3,91% | 0,07% | 1,54 | 4,77 | 7,85 | 6/9 |
| EURUSD | BO5T | -0,64% | -3,91% | 6,04% | 126,20 | 4,35 | 636,62 | 6/9 |
| EURUSD | BO5 | -1,12% | -3,91% | 10,39% | 249,11 | 4,34 | 1196,27 | 6/9 |
| EURUSD | BO30 | -1,23% | -3,91% | 11,44% | 249,11 | 12,87 | 1192,33 | 6/9 |
| EURUSD | MR30 | -1,38% | -3,91% | 12,78% | 249,11 | 12,96 | 1174,04 | 5/9 |
| EURUSD | MR5 | -1,47% | -3,91% | 13,44% | 249,11 | 4,33 | 1172,59 | 5/9 |
| XAUUSD | QI5 | -0,01% | 10,22% | 0,08% | 0,41 | 4,00 | 6,97 | 3/9 |
| XAUUSD | BO5T | -1,47% | 10,22% | 13,60% | 114,70 | 4,29 | 1371,18 | 3/9 |
| XAUUSD | MR30 | -2,77% | 10,22% | 24,32% | 219,56 | 13,02 | 2551,18 | 3/9 |
| XAUUSD | BO5 | -2,95% | 10,22% | 25,37% | 219,15 | 4,28 | 2578,71 | 3/9 |
| XAUUSD | MR5 | -3,06% | 10,22% | 26,17% | 219,05 | 4,16 | 2500,94 | 3/9 |
| XAUUSD | BO30 | -3,34% | 10,22% | 28,28% | 218,02 | 12,93 | 2523,30 | 3/9 |

## Che cosa è stato eseguito

Il primo lotto comprende per ciascun CFD quattro configurazioni. BO segue il primo superamento del massimo o minimo dei cinque minuti tra le 14:00 e le 14:05 UTC. MR prende la direzione opposta sullo stesso segnale. In entrambi i casi il target e lo stop distano un’ampiezza del range dal prezzo di apertura della posizione. La sola differenza tra BO5 e BO30, o tra MR5 e MR30, è il tempo massimo dal fill, cinque o trenta minuti. Le versioni da trenta minuti sono operazioni intraday con una durata media vicina a tredici minuti. Il protocollo fissa fonte, parametri, condizioni di fallimento, budget e condizioni contabili prima della lettura dei rendimenti. [Protocollo iniziale e provenienza bibliografica](protocollo.json)

* Chan, *Algorithmic Trading*, capitolo 7, pp. 155–157, applica la continuazione dei gap di apertura a un future europeo usando estremi della seduta precedente e volatilità. Il capitolo 4, pp. 93–95, investe in azioni selezionate dopo gap ribassisti sotto condizioni di trend. Qui il range OTC di cinque minuti, l’ordine sulla prima rottura bilaterale, la contrapposizione tra inseguire e sfumare il movimento, le uscite e il dimensionamento costituiscono adattamenti del progetto. Il confronto cerca una risposta a due ipotesi opposte sulla pressione degli ordini.
* Dopo i primi otto insuccessi, il secondo lotto ha aggiunto BO5T, che consente il primo breakout solo nella direzione del movimento lento, e QI5, che condiziona l’ingresso allo squilibrio tra aumenti e diminuzioni del midpoint nell’ultimo minuto. BO5T rialloca meno spesso e perde meno. QI5 ha effettuato appena **quattro operazioni sull’oro e 15 su EUR/USD** nel periodo comune. L’esito prossimo allo zero riflette soprattutto l’inattività. Chan, capitolo 7, pp. 164–166, discute pressione, size e coda nel book. Lo squilibrio delle variazioni di prezzo è un’ipotesi originale diversa dal suo segnale di quantità. [Secondo protocollo e impronte dei risultati già osservati](protocollo-b.json)
* La selezione annuale della regola con il maggiore guadagno nei tre anni precedenti sceglie ogni volta una QI5. La mancanza di operazioni in numerosi anni permette di superare regole in perdita. L’insieme delle alternative, compreso il secondo lotto, è stato ideato dopo aver osservato lo storico. [Selezioni e anni successivi](walk-forward.json) · [Curve giornaliere per il controllo cumulativo della campagna](curve.json.gz)

## Dati ed esecuzione

Le proposte sono state valutate su BTC, ETH, EUR/USD e XAU/USD prima dei segnali. Per le crypto gli archivi disponibili all’avvio offrivano transazioni o barre spot e rilevazioni discontinue del book dei perpetual. Un segnale che dipende dalla posizione in coda richiede frequenza, prodotto e profondità coerenti. Per questo lotto le linee con tick bid e ask utilizzabili lungo tutto il periodo sono i due CFD OTC. HistData pubblica prezzi indicativi; controparte, quantità al touch, priorità in coda ed eseguiti personali restano ignoti. Il formato usa UTC−5 fisso. L’orologio di decisione è 14:00 UTC durante tutto l’anno. Soltanto per il regolamento delle 17:00 di New York viene applicato il cambio d’ora. [Formato e orario ufficiale HistData](https://www.histdata.com/f-a-q/) · [Impronte delle fonti](input.json) · [Sedute mancanti o incomplete](copertura-sessioni.json.gz)

Il decoder aggrega le quotazioni arrivate nello stesso millisecondo usando il bid più basso e l’ask più alto. Le strategie BO e MR richiedono cinque minuti iniziali osservati, selezionano il primo attraversamento prima delle 14:25 UTC e attendono un secondo, tre nello stress. Scadono le richieste di ingresso che attendono ulteriori 30 secondi. Stop e target sintetici impiegano il lato realmente osservato e, una volta attivati, inviano un ordine a mercato ritardato. Anche il take profit può avere slippage sfavorevole. I tick ordinano gli attraversamenti osservati. I prezzi intermedi durante i buchi e la sequenza intramillisecondo rimangono ignoti. Il controllo supplementare applica un’ulteriore ampiezza avversa all’uscita se durante una posizione mancano oltre 30 secondi di quote. Per EUR/USD MR30 dalla perdita annua dell’1,38% si passa all’1,46%. Il controllo documenta uno scenario, senza porre un limite assoluto al costo di un buco. [Percorsi](../../lean/scalp05/paths.py) · [Controllo su ritardi, interruzioni e finanziamenti](qualita-esecuzione.json.gz)

Si apre al massimo una posizione al giorno, dimensionata al 50% del NAV disponibile, arrotondando a 1 oz o 1.000 EUR. Le uscite chiudono la quantità acquistata o presa a prestito. L’ipotesi di margine iniziale è 5% del nozionale e la soglia di liquidazione è 2,5%. È compreso uno scenario di ingresso parziale al 50% con annullamento del residuo e uscita completa, oltre allo scenario di ritardo a cinque secondi. Non sono disponibili dati per stime di profondità, slippage personalizzato e probabilità reale di parzializzazione. Tasse e interesse sulla liquidità sono esclusi. Il capitale ordinabile può diventare inferiore al minimo del contratto. Su XAU/USD BO5 questo esclude 261 ordini nel caso base comune senza nuovi versamenti. [Contabilità e segno dei P&L](../../lean/scalp05/account.py) · [Ordini simulati e saldi per operazione](registri/)

Il PAC detiene lo stesso CFD, sostiene gli spread e un finanziamento ipotetico del 4% annuo per EUR/USD e del 5% per l’oro nel caso base; le tariffe avverse sono 10% e 8%. Il capitale del PAC e della strategia riceve gli stessi 500 USD all’inizio dei mesi successivi negli scenari con apporti. Il PAC compra quando il prezzo H1 diventa osservabile e misura il NAV di liquidazione. Ogni anno è riportato insieme a saldo, capitale versato, TWR, XIRR, drawdown e tempo di recupero. I conti sul periodo 2023–2024 sono a disposizione del controllo indipendente. Lo storico dal 1º giugno 2009 al 13 novembre 2026 usa il primo intervallo comune dopo le anomalie di lato del feed più vecchio. [Dettagli dei conti per periodo](conti.json.gz)

Nel periodo datato 1º dicembre 2025–30 settembre 2026 il PAC EUR/USD da 10.000 USD chiude a **9.575,21 USD** con gli importi OANDA BVI documentati, rispetto a **9.470,41 USD** con l’assunzione costante. Le strategie sono state sempre flat al rollover. Per gli altri anni il finanziamento personale corretto resta ignoto. [Conti rifatti col finanziamento per evento](qualita-esecuzione.json.gz) · [Specifiche ufficiali BVI](https://www.oanda.com/bvi-en/cfds/financing-costs/)

La seconda implementazione ha riconciliato tutti i 32 conti del primo lotto su HistData 2023–2024, inclusi 28.864 eseguiti con uguali orari al millisecondo, prezzi, quantità, cause di uscita e saldi. Gli stessi 32 scenari hanno perso anche su Exness. Sul secondo lotto si sono aggiunti 16 conti riconciliati e 3.464 eseguiti identici su HistData. Sul feed Exness BO5T ha perso lo 0,61% annuo sull’oro e lo 0,90% su EUR/USD senza apporti a costo base. QI5 ha completato rispettivamente una e cinque operazioni. [Replica del secondo lotto](../AUDIT-05/scalp-b.json.gz) Per il PAC EUR/USD senza apporti, con tariffe avverse da giugno 2009 a novembre 2026, liquidare al primo bid sotto la soglia cambia il saldo da 201,56 a 201,61 USD rispetto al controllo sulle aperture H1. Il primo attraversamento è alle 08:05:21.160 UTC del 15 giugno 2018. I conti di scalping non hanno subito liquidazioni. [Replica e secondo feed](../AUDIT-05/README.md) · [Sensibilità del PAC al tick](../AUDIT-05/liquidazione.json)

## Come verificare il lotto

Le impronte dei registri privati e le date di esecuzione sono disponibili nelle ricevute per lotto e strumento. I registri pubblici riportano per ogni operazione del periodo comune base senza apporti l’istante del segnale, il ritardo, la durata, il lato, le quantità, la causa di uscita, le commissioni, l’utile netto e il saldo. Le quotazioni grezze restano nella cache privata. I riepiloghi comprendono i 240 conti di strategia, i rispettivi confronti con PAC e VT e le curve a date comuni. [Ricevuta oro A](receipt-XAUUSD.json) · [Ricevuta euro A](receipt-EURUSD.json) · [Ricevuta oro B](receipt-B-XAUUSD.json) · [Ricevuta euro B](receipt-B-EURUSD.json)

Con gli archivi privati ai digest dichiarati nella directory dati di Quant Monitor, dalla radice del repository:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m lean.scalp05.data build
python3 -m lean.scalp05.replay XAUUSD
python3 -m lean.scalp05.replay EURUSD
python3 -m lean.scalp05.replay XAUUSD --second
python3 -m lean.scalp05.replay EURUSD --second
python3 -m lean.scalp05.report
python3 -m lean.scalp05.diagnostics
python3 -m unittest discover -s tests -p 'test_scalp05*.py'
```

Le sei regole per strumento sono archiviate per lo scalping su queste tariffe. Per una riapertura è preregistrata una domanda di eseguibilità con una fonte che pubblichi size e profondità. L’eventuale riduzione dei costi dovrà essere osservata sullo stesso prodotto e agli stessi orari prima del replay. [Condizioni del prossimo studio](prosecuzione.json)
