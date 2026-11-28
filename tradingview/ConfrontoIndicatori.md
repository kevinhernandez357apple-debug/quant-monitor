# Impulse Marker e The Oracle su oro spot

**Nel 2018–13 novembre 2026 Oracle al passaggio dello zero conserva il capitale più alto, 9.884,88 USD su 10.000. Impulse con conferma immediata di Oracle registra il drawdown più basso, 21,98%, e chiude a 8.643,96 USD.** Nel 2010–2012 e nei quattro mesi nuovi del 2009 la conferma immediata di Oracle conserva più capitale di tutte le altre regole. Tutte e sette chiudono in perdita in ciascuno di questi tre periodi.

## Segnali messi a confronto

Il riferimento è OANDA:XAUUSD a 15 minuti con candele standard. I segnali derivano dalla ricostruzione dei due indicatori. Lo storico completo delle frecce originali di TradingView resta da verificare.

- **Impulse** entra al cambio della direzione indicata da Impulse Marker con periodo 70 e moltiplicatore 1,2. Alla direzione opposta esce o inverte.
- **Oracle al passaggio dello zero** compra quando il momentum passa da zero o negativo a positivo, vende allo scoperto quando diventa negativo dopo zero o un valore positivo. Il momentum è la media di Hull a 50 barre della variazione di prezzo su 50 barre.
- **Oracle alla svolta** compra quando il momentum, ancora sotto zero, attraversa verso l’alto il proprio valore di due barre prima. La vendita richiede l’incrocio opposto sopra zero. Una svolta opposta determina l’uscita.
- **Cambio Impulse con Oracle già concorde** richiede che Oracle sia già dello stesso segno sulla candela in cui cambia Impulse. Se Oracle arriva in ritardo, l’ingresso viene saltato. Il cambio opposto di Impulse continua a comandare l’uscita.
- **Passaggio dello zero o svolta Oracle con Impulse concorde** richiedono che Impulse concordi sulla candela del rispettivo segnale Oracle. L’uscita segue il corrispondente segnale opposto di Oracle.
- **Primo accordo, anche dopo il cambio di Impulse** ammette anche il segnale Oracle in ritardo e consente un solo ingresso per ciascuna fase di Impulse. L’uscita segue Impulse.

## Saldi nelle tre verifiche

Ogni colonna parte da un conto distinto di 10.000 USD. Le cifre sono in USD con spread bid/ask storico e commissioni base. Ai fini della lettura del rischio, il drawdown misura il calo massimo da un precedente picco, valutato alle chiusure M15 e alle uscite, e può sottostimare le escursioni intrabar.

| Regola | Lug–ott 2009 | 2010–2012 | 2018–13 nov 2026 | Trade recenti | DD recente | Saldo recente a costi elevati |
|---|---:|---:|---:|---:|---:|---:|
| Impulse, cambio di direzione | 8.327,95 | 3.846,13 | 3.345,80 | 4109 | 67,93% | 2.509,84 |
| Oracle, passaggio dello zero | 8.916,15 | 6.673,47 | 9.884,88 | 3819 | 37,30% | 4.508,33 |
| Oracle, svolta | 8.459,51 | 3.961,05 | 3.368,40 | 4808 | 66,59% | 2.729,05 |
| Cambio Impulse con Oracle già concorde | 9.765,40 | 9.362,65 | 8.643,96 | 1242 | 21,98% | 7.839,50 |
| Passaggio dello zero Oracle con Impulse concorde | 9.169,61 | 6.994,44 | 9.775,52 | 3288 | 37,30% | 5.980,93 |
| Svolta Oracle con Impulse concorde | 9.012,36 | 7.280,88 | 5.661,40 | 2744 | 46,01% | 5.039,03 |
| Primo accordo, anche dopo il cambio di Impulse | 8.563,18 | 5.544,88 | 5.449,57 | 3960 | 53,91% | 3.424,93 |

Nei tre anni 2010–2012 e negli otto anni completi 2018–2025, ciascuna regola resta sotto il +15% annuo ogni volta. Nel periodo recente Oracle al passaggio dello zero termina il 2025 a 7.492,56 USD. La crescita del 31,93% nel 2026 parziale porta quel saldo a 9.884,88 USD. Alcune regole, fra cui Impulse da solo e Oracle alla svolta, esauriscono la capacità di comprare un’oncia entro i limiti del modello e nel 2026 simulano zero operazioni.

Il filtro immediato al cambio di Impulse riduce le operazioni recenti da 4.109 a 1.242 e il calo massimo dal 67,93% al 21,98%. Sullo stesso periodo, attendere anche Oracle in ritardo porta il numero di operazioni a 3.960 e il saldo a 5.449,57 USD. Il filtro Impulse applicato al passaggio dello zero di Oracle riduce i trade da 3.819 a 3.288 e lascia 9.775,52 USD nel modello base. Nello stress il saldo passa da 4.508,33 USD a 5.980,93 USD. Le differenze comprendono gli effetti del costo e del dimensionamento sul numero di operazioni successive.

## Selezione e anni

Le sette regole e il criterio di selezione sono stati fissati prima dei test. Sul 2014–2017 si è data priorità al numero di anni con almeno il 15%, poi all’anno peggiore e infine al saldo finale. Nessuna ha raggiunto il 15% in quegli anni. Il cambio di Impulse con conferma immediata di Oracle ha avuto l’anno peggiore meno negativo (−4,33%). Oracle al passaggio dello zero ha avuto il saldo finale di selezione più alto, 10.645,39 USD.

La tabella indica la variazione del patrimonio anno per anno con costi base. Le colonne I, Z, T indicano rispettivamente cambio di Impulse, passaggio dello zero di Oracle e svolta di Oracle. Nei codici a due lettere la prima indica il segnale di entrata, la seconda il filtro. ATT ammette la conferma in ritardo.

| Anno | I | Z | T | IZ | ZI | TI | ATT |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2009 · lug–ott | −16,72% | −10,84% | −15,40% | −2,35% | −8,30% | −9,88% | −14,37% |
| 2010 | −35,06% | −22,08% | −22,79% | −6,12% | −19,39% | −9,49% | −28,42% |
| 2011 | −32,72% | −2,08% | −31,50% | −2,58% | −1,19% | −6,10% | −11,02% |
| 2012 | −11,98% | −12,53% | −25,11% | 2,37% | −12,19% | −14,33% | −12,94% |
| 2014 | −14,75% | 12,18% | −12,98% | −0,83% | 8,44% | −8,53% | 2,50% |
| 2015 | −24,21% | −11,43% | −1,89% | −4,33% | −12,98% | −3,71% | −16,28% |
| 2016 | −12,34% | 1,56% | −14,84% | −0,17% | 3,93% | −4,61% | −7,14% |
| 2017 | −3,24% | 5,49% | −13,44% | 3,71% | 5,69% | −2,61% | 5,35% |
| 2018 | −10,32% | −1,81% | −15,88% | −1,44% | −3,71% | −7,79% | −3,09% |
| 2019 | −5,94% | −7,06% | −9,93% | −6,12% | −3,62% | −3,36% | −5,85% |
| 2020 | −29,65% | −12,18% | −35,30% | −2,75% | −11,48% | −21,04% | −23,18% |
| 2021 | −20,84% | −10,55% | −17,24% | −3,43% | −9,85% | −7,93% | −15,32% |
| 2022 | −12,94% | 10,01% | −0,99% | −5,55% | 4,35% | 1,78% | −5,08% |
| 2023 | −8,65% | −10,76% | −3,72% | 0,55% | −5,83% | −0,61% | −3,62% |
| 2024 | −11,09% | −2,05% | −7,82% | −0,87% | −5,73% | −5,36% | −7,37% |
| 2025 | 0,74% | 8,69% | −5,52% | −1,06% | 8,76% | −1,90% | −2,21% |
| 2026 · fino al 13 nov | 0,00% | 31,93% | 0,00% | 6,79% | 31,02% | −6,95% | 10,76% |

Le finestre 2010–2012 e 2018–2026 erano già state studiate nel progetto. Il controllo retrospettivo nuovo è luglio–ottobre 2009, su 8.244 barre M15, dopo 2.055 barre di giugno per inizializzare gli indicatori. Il campione 2009 è precedente alla selezione, è parziale e non viene annualizzato. Nei due intervalli lunghi la retroverifica inizializza la finestra da dati precedenti e non riporta a 10.000 USD il conto a ogni gennaio.

## Esecuzione e fonti

Stop fisso a 2,5 ATR a 70 barre per ciascuna regola. Ogni ingresso rischia allo stop fino allo 0,75% del patrimonio e impiega al più l’85% del capitale stimato alla chiusura del segnale. Le quantità vengono arrotondate per difetto a once intere. Alla candela successiva il simulatore compra su ask e vende su bid, tenendo conto dei gap attraverso lo stop. Il modello base applica 0,05 USD/oncia per lato oltre allo spread. Lo stress applica 0,15 USD/oncia per lato e il 4% annuo sul controvalore mantenuto oltre mezzanotte UTC. Swap del broker, liquidità e slittamento effettivi possono differire. [Esecuzione degli ordini secondo TradingView](https://www.tradingview.com/pine-script-docs/concepts/strategies/#orders-and-trades)

Le barre bid/ask provengono da HistData e da uno storico Dukascopy distribuito a una revisione fissa. Per giugno–ottobre 2009 sono stati controllati 2.555.049 tick, la coerenza bid/ask e il fuso del fornitore. I metadati allegati documentano l’allineamento orario, la copertura e gli archivi utilizzati. [Specifiche HistData](https://www.histdata.com/f-a-q/data-files-detailed-specification/) · [Revisione dell’archivio Dukascopy](https://github.com/kevingtlin/Market-Data-Lab/tree/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7)

Il Pine include un selettore di sette regole per il grafico OANDA:XAUUSD a 15 minuti. La modalità iniziale è Impulse da solo. In TradingView usa il feed del grafico e una commissione sostitutiva di 0,25 USD per oncia per lato. Il backtest è stato eseguito in Python. Le condizioni Pine sono state controllate su 9.541 barre dopo il riscaldamento. La compilazione nell’app non è stata verificata. Il calcolo indipendente delle formule, inclusa la media di Hull per convoluzione numerica, e un secondo simulatore hanno riprodotto tutti i 56 registri delle operazioni, i saldi e i drawdown.

## Riproduzione

Dalla cartella estratta dell’archivio dello studio, eseguire con Python 3. L’opzione facoltativa `--ledgers replica/ordini` produce anche i registri dei prezzi di ingresso e uscita.

```bash
mkdir -p replica
python3 confronta_indicatori.py replica/selezione.json xauusd-2013-2021.json.gz --start 2014-01-01 --end 2018-01-01
python3 confronta_indicatori.py replica/anteriore.json riscaldamento-2009.json.gz oro-pre2013.json.gz --start 2010-01-01 --end 2013-01-01
python3 confronta_indicatori.py replica/recente.json xauusd-2013-2021.json.gz aligned-2022-2026.json.gz --start 2018-01-01 --end 2026-11-14
python3 confronta_indicatori.py replica/nuovo.json oro-2009.json.gz --start 2009-07-01 --end 2009-11-01
```
