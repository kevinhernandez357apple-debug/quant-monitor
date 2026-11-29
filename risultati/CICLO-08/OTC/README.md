# OTC · Segnali a orario su EUR/USD e XAU/USD

**Astra Pro**, tutte le dieci combinazioni strumento/regola perdono denaro nel 2020–2025 sul primario, a costi base su 10.000 USD. Settecento ordini eseguiti in diverse simulazioni possono rappresentare gli stessi segnali ripetuti. Gli archivi distinguono dieci combinazioni, sei delle quali introducono una regola nuova, dai 546 conti e dalle due fonti di prezzo.

## Attribuzione prima del lotto

Nel ciclo 06 otto regole su dodici avevano un margine lordo positivo nel periodo gennaio 2017–settembre 2026. Tutte e dodici hanno perso al netto. EUR/USD BO5 guadagnava 159,37 USD ai midpoint e perdeva 1.036,91 USD dopo i costi. Nel ciclo 07 anche il fade a 15 minuti sull’oro passava da +243,89 USD lordo a −575,42 USD netto. Il nuovo lotto verifica se attendere un retest, un ritracciamento o una deviazione rara riduce il costo per dollaro di movimento catturato. [30 riconciliazioni dei lotti 06/07](attribuzione-precedente.json) · [Protocollo congelato](protocollo.json).

## Conto da 10.000 USD, base, senza apporti

La tabella usa il nastro HistData EUR/USD e il nastro HistData oro con la correzione europea congelata nel ciclo 07. Il lordo usa i midpoint agli istanti di ingresso e uscita effettivamente ammessi. Commissioni, spread e slippage sono in USD. La posizione chiude nella stessa giornata su tutti gli eseguiti osservati.

| Mercato | Regola | Trade | Lordo | Spread | Comm. | Slippage | Netto | DD giornaliero | Trade/settimana | Minuti/trade |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| XAUUSD | ORB5 | 646 | 90,40 | 462,74 | 114,40 | 114,40 | -601,14 | 6,52% | 2,06 | 25,00 |
| XAUUSD | MOM60 | 1442 | 583,41 | 1.104,45 | 250,10 | 250,10 | -1.021,23 | 12,76% | 4,59 | 55,01 |
| XAUUSD | RETEST1 | 524 | -27,98 | 400,22 | 93,00 | 93,00 | -614,19 | 7,20% | 1,67 | 43,04 |
| XAUUSD | PULL5 | 84 | -16,16 | 58,29 | 15,60 | 15,60 | -105,65 | 1,54% | 0,27 | 30,00 |
| XAUUSD | REV15 | 105 | -124,12 | 74,03 | 19,40 | 19,40 | -236,95 | 3,14% | 0,33 | 35,00 |
| EURUSD | ORB5 | 748 | 72,39 | 93,24 | 234,12 | 60,10 | -315,07 | 3,29% | 2,38 | 25,00 |
| EURUSD | MOM60 | 1444 | -421,12 | 169,29 | 431,97 | 111,04 | -1.133,42 | 11,43% | 4,60 | 55,01 |
| EURUSD | RETEST1 | 478 | 13,64 | 56,99 | 149,53 | 38,48 | -231,36 | 2,35% | 1,52 | 44,16 |
| EURUSD | PULL5 | 94 | -4,42 | 11,37 | 29,60 | 7,60 | -52,99 | 0,78% | 0,30 | 30,00 |
| EURUSD | REV15 | 105 | 41,22 | 13,77 | 33,09 | 8,54 | -14,18 | 0,94% | 0,33 | 35,09 |

EUR/USD REV15 conserva +41,22 USD di movimento lordo, assorbiti da 55,39 USD di costi. A stessi eseguiti servirebbe ridurre questi costi del 25,6% per il pareggio. Completa 105 operazioni in 1.565 sedute e 314 settimane. Il suo risultato netto perde anche su Exness nel 2023–2024. Il capitale da 100 e 1.000 USD resta liquido su tutte le strategie in tutti i campioni: il mezzo capitale destinato al trade è insufficiente per la quantità minima.

## Replica e finestre ordinate

Ogni cella seguente è la variazione del capitale di 10.000 USD in dollari; il conto riparte da 10.000 alla prima data di ogni colonna. Calendari e quote sono indipendenti fra i fornitori. Il campione successivo resta storico già esaminato. Le ultime due colonne hanno date identiche.

| Mercato | Regola | 2020–22 | 2023–25 | Totale avverso 2020–25 | HistData 2023–24 | Exness 2023–24 |
|---|---|---:|---:|---:|---:|---:|
| XAUUSD | ORB5 | -478,90 | -161,62 | -1.029,47 | -136,74 | -117,23 |
| XAUUSD | MOM60 | -714,79 | -277,63 | -2.020,48 | -88,52 | 189,70 |
| XAUUSD | RETEST1 | -529,27 | -153,81 | -967,63 | -116,02 | -93,05 |
| XAUUSD | PULL5 | -49,22 | -56,43 | -174,97 | -37,09 | -65,58 |
| XAUUSD | REV15 | -111,28 | -121,27 | -311,38 | -84,29 | -24,97 |
| EURUSD | ORB5 | -133,73 | -181,35 | -691,43 | -69,68 | -188,51 |
| EURUSD | MOM60 | -581,20 | -599,32 | -1.815,14 | -384,27 | -292,50 |
| EURUSD | RETEST1 | -78,29 | -153,06 | -488,30 | -52,98 | -88,92 |
| EURUSD | PULL5 | -19,54 | -33,45 | -103,50 | -14,48 | -3,14 |
| EURUSD | REV15 | 40,38 | -54,56 | -69,12 | -35,49 | -22,18 |

Il controllo MOM60 oro su Exness copre anche l’intero 2020–2025. Il movimento lordo è +760,23 USD, il netto −288,98 USD. Sul primario sono +583,41 e −1.021,23 USD. Il segno lordo concorde non basta a superare il costo del prodotto.

## Esecuzione, copertura e limiti

Le decisioni usano barre chiuse. Il primo tick ammesso successivo al ritardo di uno o tre secondi fissa la quotazione. La prova addebita ask/bid, commissioni e slippage separati e verifica il margine su ogni percorso ammesso. Un controllo indipendente ricalcola cassa, quantità e tutti i NAV dalle stesse quotazioni simulate. Nel caso di interruzione dell’archivio durante la posizione l’uscita attende il primo tick disponibile. Un’interruzione sull’oro del 17 ottobre 2022 ha richiesto la prima quotazione oltre il termine della finestra. [Copertura, quadratura, confronti con i genitori](verifica.json).

Il passivo detiene lo stesso contratto, con debito di finanziamento al rollover e riserva di liquidazione. I giorni e le settimane della frequenza comprendono anche quelli senza operazioni. Le settimane ISO ai confini possono essere parziali. I regimi dell’oro usano il criterio già congelato del movimento di 20 sedute rispetto alla volatilità, EUR/USD usa il movimento delle 126 sedute precedenti con soglie ±10%. Le quotazioni HistData e Exness sono indicative. Restano ignoti quantità disponibili al prezzo, condizioni del conto del follower e slippage realizzato. Per il passivo EUR/USD il controllo di margine è orario, mentre il limite drawdown delle strategie attive usa gli estremi dei tick intratrade. [Dati del fornitore](https://www.histdata.com/f-a-q/).

Nei file i campi monetari sono in USD, il drawdown è una frazione positiva. Ogni ledger elenca decisione e due eseguiti in millisecondi UTC, verso, volume, prezzi simulati e attribuzione. Il conteggio di trade nei diversi scenari riutilizza le stesse date. Regimi senza warm-up sufficiente rimangono identificati. [Conti e risultati per settimana](accounts.json.gz) · [Curve giornaliere e passivo](curves.json.gz) · [Operazioni ammesse e quadratura](fills.json.gz).

Riproduzione dal checkout, con gli archivi privati già verificati. Eseguire i quattro abbinamenti di asset e fonte con `python3 -m lean.ciclo08.otc_run EURUSD HistData`, `EURUSD Exness`, `XAUUSD HistData-EU`, `XAUUSD Exness`, quindi `python3 -m lean.ciclo08.otc_report`. Le impronte degli archivi, del libro e delle specifiche sono nel protocollo. Le condizioni del conto sono scenari di simulazione.
