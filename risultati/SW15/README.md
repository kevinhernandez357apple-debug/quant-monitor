# Astra Pro · Il margine di esecuzione di ETH e BTC

**ETH breakout H4 a canale ha il rendimento storico più alto della matrice. Il suo margine sul passivo equivale a circa 5,41 punti base di costo addizionale per lato. BTC momentum a dodici mesi conserva il vantaggio sul periodo completo anche sotto stress, ma nel triennio 2023–2025 rimane 21,47 punti annui sotto BTC passivo. Entrambe le candidate superano il limite del 35% di drawdown.**

Conti simulati da 10.000 USD, dal 1º gennaio 2020 al 31 dicembre 2025, senza versamenti, leva o staking. Il CAGR è al netto degli oneri modellati e prima delle imposte. Il passivo compra sulla stessa sede, con le stesse regole di costo e volume. VT, a quote intere con dividendi, termina a 19.501 USD (+11,77% annuo).

| Strategia | Saldo USD | CAGR | Passivo proprio | DD giornaliero | DD alle chiusure M1 | Cicli chiusi |
|---|---:|---:|---:|---:|---:|---:|
| ETH breakout H4, uscita a canale | 230.757 | 68,71% | 67,49% | 42,36% | 55,17% | 44 |
| BTC momentum D1 a 12 mesi di calendario | 154.139 | 57,74% | 51,22% | 53,23% | 62,43% | 9 |
| ETH EMA 16/64 con controllo della volatilità, miglior CAGR entro DD 35% | 44.321 | 28,16% | 67,49% | 29,10% | 29,80% | 17 |

**Correzione rispetto a SW14.** La precedente classifica di rischio includeva soltanto parte dei riferimenti. Riunendo i precedenti sistemi, ETH EMA con volatilità controllata precede il target fisso su ETH (+12,38%) e il trailing sul momentum BTC (+11,12%). Il limite superiore intraminuto del vincitore è 29,90%. Seguono BTC EMA a metà esposizione (+25,82%, DD giornaliero 29,89%) e forza relativa mensile QQQ/SPY su QQQ fisico (+23,82%, DD 28,22%). Per gli ETF manca il dato al minuto. Nelle due candidate il limite superiore con massimo prima del minimo dentro ogni minuto è 65,67% per ETH e 62,79% per BTC. Per l’ETH a target fisso il DD è 31,81% su chiusure di giornata ma 36,11% sulle chiusure minuto.

Le 161 righe comprendono riferimenti, passivi, controlli di liquidità e alias deduplicati. Riguardano i due asset crypto e i controlli ETF/ETC identificati nel codice; non costituiscono 161 nuove strategie o una graduatoria di tutti i prodotti finanziari. La selezione delle due candidate è precedente a questo lotto, ma utilizza storia già osservata. [Classifica completa](classifica.csv) · [Classifica DD 35%](classifica-dd35.csv) · [Regole e motore](../../lean/sw15/model.py)

## ETH · Quanto costa perdere il vantaggio

Abbiamo ricalcolato entrambe le curve a ogni costo, comprese quantità frazionarie, residui, patrimonio e tariffa successiva. Nel caso base il costo di esecuzione modellato, oltre alla commissione, è 10 punti base per lato. Tenendo il prezzo di riferimento alla chiusura M1 e il tetto allo 0,25% del volume minuto, il primo cambio di segno osservato è tra **15,410 e 15,414 punti base per lato**. Al limite superiore il saldo attivo è 220.696,35 USD e quello passivo 220.696,56 USD. È un intervallo numerico sulla prima inversione rilevata con scansione a un punto base e raffinamento locale. Capienza e arrotondamento possono introdurre discontinuità.

| Convenzione | Acquisto | Vendita | Andata e ritorno |
|---|---:|---:|---:|
| Commissione media ponderata + costo di esecuzione, caso base | 35,83 pb | 34,88 pb | 70,72 pb |
| Stesso modello a scaglioni, al pareggio | 41,37 pb | 40,40 pb | **81,78 pb** |
| Un costo uniforme sostituisce integralmente tariffe e maggiorazione, al pareggio | 42,72–42,73 pb | 42,72–42,73 pb | **85,45 pb** |

L’andata e ritorno somma le aliquote applicate a uguale nozionale. Gli acquisti e le vendite storici hanno nozionali diversi. In base gli acquisti ETH movimentano 6,274 milioni USD con 16.208 USD di commissioni e 6.274 USD di maggiorazione. Le vendite movimentano 6,540 milioni con 16.274 e 6.540 USD. Il passivo paga il suo scaglione e conserva una riserva di vendita sulla posizione aperta. Il tariffario documenta il livello taker iniziale dello 0,80% per lato. Nel conto swing si usano gli scaglioni maturati sul volume spot simulato dei 30 giorni precedenti. Lo storico delle condizioni individuali, i saldi esterni e gli eventuali sconti sulle coppie non sono accertati. La fotografia dei prodotti per l’Italia riporta minimi 0,002 ETH e 0,00006 BTC, controvalore minimo 0,50 USD e otto decimali. [Tariffe Kraken](https://www.kraken.com/pro/fees) · [Specifiche per sede](sede.json) · [Curva del pareggio](curva-costi.csv)

**Spread, slippage e ritardo.** Nei sei anni abbiamo i prezzi negoziati e i volumi M1 di Kraken. I 10 pb base rappresentano un costo congiunto ipotizzato. In stress diventano 25 pb, con acquisti al massimo e vendite al minimo del minuto. L’andamento del prezzo da decisione a esecuzione è già nel saldo. Lo scarto firmato ETH rispetto all’ultima chiusura M1 vale +690 USD di costo aggregato; rispetto alla chiusura che genera l’ordine vale +75.937 USD. Questi due riferimenti descrivono lo stesso percorso e non sono ulteriori commissioni. Il primo eseguito simulato arriva in mediana dopo 60 secondi su entrambi i lati; il 95º percentile è 240 secondi per gli acquisti e 402 per le vendite. Il test con cinque minuti di ritardo addizionale mantiene il 68,68% annuo. L’esecuzione di tutta la quantità può richiedere giorni. La verifica del book recente più sotto misura separatamente spread, profondità e latenza di acquisizione. [Costi per lato](costi-per-lato.csv) · [Scenari di costo, quantità e ritardo](scenari.csv)

## Dal singolo invito al conto

I 101 ticket simulano ciascun invito con un budget autonomo di 500 USD e un solo primo acquisto. La quantità può essere inferiore per la capienza. Nel portafoglio i 101 inviti si spiegano integralmente con **44 nuovi cicli e 57 segnali ricevuti durante una posizione ancora attiva**. I cicli del conto possono distribuire acquisti e vendite su molti minuti.

Il primo invito arriva il 5 gennaio 2020 alle 20:00 UTC. Il ticket ottiene 0,00976351 ETH spendendo 1,36 USD e guadagna 1,02 USD. Il conto dispone di 10.000 USD. Inizia alle 20:01, acquista 70,35393888 ETH tramite 672 eseguiti parziali e impegna sostanzialmente tutta la cassa. Il 13 gennaio un secondo invito guadagna 11,21 USD sul ticket autonomo; il conto ha già 70,35393888 ETH e meno di un centesimo disponibile. Restano sovrapposti anche gli inviti del 29 gennaio, 5 e 12 febbraio. Il 26 febbraio alle 00:00 scatta l’uscita. L’ultimo eseguito simulato arriva alle 14:09 UTC. Il ricavo netto della vendita è 16.669,95 USD, il profitto 6.669,95 USD. Il successivo ingresso del conto, il 3 aprile, parte con 16.669,95 USD. I due registri sono riconciliati su tutti gli inviti. [101 inviti con cassa e quantità](inviti-eth.csv) · [53 cicli ETH e BTC](cicli.csv)

| Portafoglio o ticket | Vincite / perdite | Media vincenti sul capitale acquistato | Media perdenti | Rapporto normalizzato |
|---|---:|---:|---:|---:|
| ETH, conto composto | 19 / 25 | +32,19% | −7,13% | **4,51** |
| ETH, ticket indipendenti | 45 / 56 | +24,75% | −8,83% | 2,80 |
| BTC, conto composto | 6 / 3 | +90,07% | −5,84% | 15,41 |

Il rapporto ETH tra vincita e perdita media in dollari è 2,26. Normalizzando ogni risultato per il patrimonio prima dell’ingresso diventa 4,81. Le tre misure rispondono a denominatori differenti. [Riconciliazione](riconciliazione.json)

## BTC ed ETH alle stesse condizioni

| Finestra e scenario | ETH canale / passivo, CAGR | BTC momentum / passivo, CAGR |
|---|---:|---:|
| 2020–2025, base | 68,71% / 67,49% | 57,74% / 51,22% |
| 2020–2025, costi avversi | 63,02% / 67,38% | 56,77% / 51,14% |
| 2020–2025, volume 0,10% e costi avversi | 55,06% / 66,11% | 58,86% / 51,43% |
| 2020–2022, conto autonomo base | 149,69% / 107,18% | 64,82% / 31,22% |
| 2023–2025, conto autonomo base | 13,31% / 34,42% | 51,87% / 73,34% |
| Gennaio–settembre 2026, base, annualizzato | 3,84% / −15,19% | −1,30% / −8,18% |
| Gennaio 2017–settembre 2026, base | 89,21% / 75,63% | 58,71% / 56,04% |

Sul conto continuo BTC protegge parte del capitale nel 2022 (−14,1% contro −64,2%) e perde buona parte del recupero 2023 (+61,3% contro +155,6%). Nel triennio 2023–25 con capitale ripartito da zero chiude un solo ciclo. Nei nove mesi del 2026 il conto perde 97 USD anche se il passivo perde di più. Nello storico esteso il DD BTC tocca l’80,40% alle chiusure giornaliere. Sul comune i nove cicli generano 10.160 esecuzioni parziali simulate. Le commissioni ponderate sono 38,66 pb in acquisto e 34,30 pb in vendita, più 10 pb per lato di esecuzione modellata.

Con 10.000 USD iniziali e 500 USD mensili, il capitale versato nel 2020–2025 ammonta a 45.500 USD. ETH canale arriva a 330.112 USD contro 324.697 del PAC ETH; BTC momentum a 294.469 USD contro 231.452 del PAC BTC. Il PAC VT arriva a 74.013 USD con gli stessi flussi. [Capitali da 100, 1.000 e 10.000 USD, XIRR e TWR](capitali-versamenti.csv) · [Rendimenti e costi per anno](anni.csv)

## Coinbase · Tutta la sequenza

Per ciascuna esecuzione simulata su Kraken abbiamo cercato la chiusura della **stessa coppia in USD nello stesso minuto UTC** su Coinbase Exchange. Manteniamo quantità e costi Kraken per isolare il prezzo. Se manca la stampa minuto, mostriamo a parte un intervallo ottenuto dal minimo/massimo dell’ora Coinbase, con il verso più favorevole e sfavorevole per ciascun acquisto o vendita.

| | ETH canale | BTC momentum |
|---|---:|---:|
| Minuti con prezzo corrispondente / esecuzioni | 177.163 / 177.264 | 10.085 / 10.160 |
| Cicli con prezzo minuto per ogni esecuzione e segno concorde | 35 / 44 | 8 / 9 |
| Cicli col segno concorde anche nel limite orario sfavorevole | 44 / 44 | 9 / 9 |
| Scarto assoluto mediano delle chiusure abbinate | 2,63 pb | 2,43 pb |
| Quantità Kraken oltre il cap dello 0,25% del volume Coinbase | 10.322 / 177.144 verificabili | 756 / 10.072 verificabili |

Tutti i 101 ticket ETH trovano entrambi gli estremi minuto: la direzione del movimento di prezzo coincide in 101 casi. Ricalcolando anche i segnali con i dati della seconda sede, per ETH coincidono 13.100 obiettivi di esposizione su 13.148 barre H4 comuni. Coinbase genera 46 entrate, Kraken 44, e 42 orari di ingresso coincidono. Cinque intervalli di quattro ore hanno copertura oraria Coinbase incompleta. Su BTC coincidono tutti i 2.192 obiettivi giornalieri e tutti i nove ingressi. Il volume stampato fornisce un controllo di capacità; una quantità in vendita al prezzo richiesto richiede il book contemporaneo. Mancano book storici su tutta la sequenza e conferme del broker. [Confronto per ciclo](coinbase-cicli.csv) · [Intervalli sulle lacune](coinbase-intervalli.csv) · [Capacità e copertura](coinbase-capacita.json) · [Documentazione del feed indipendente](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles)

## Scalp e nuova ipotesi SC15-SPLIT

Kraken Pro, BTC/USD e ETH/USD spot. Il protocollo simula ordini aggressivi che consumano le offerte visibili: ingresso allo snapshot del minuto successivo, uscita cinque minuti dopo, al massimo il 10% dei primi 25 livelli per lato. Quantità e controvalore minimi valgono anche per i figli. La fee iniziale taker è 0,80% sul nozionale di acquisto e sul nozionale di vendita. In totale P&L = ricavo al bid − spesa all’ask − 0,008 × (ricavo + spesa). Il calcolo indipendente dal movimento dei mid sottrae spread, impatto sui livelli e la stessa fee una volta sola e riconcilia ogni ticket prezzabile.

Entro il taglio del lotto sono arrivate 745 ricevute per asset. Su ticket da 1.000 USD, BTC ha 79 casi prezzabili, 0 positivi e −15,71 USD medi; ETH 76, 0 positivi e −15,98 USD medi. Per BTC il movimento lordo aggregato è +20,25 USD mentre le commissioni sono 1.254,07 USD. Per ETH i corrispondenti importi sono +2,20 e 1.206,28 USD. Il ritardo mediano tra le due ricevute è circa 60 secondi. A titolo di esempio la profondità ETH/BTC osservata riguarda soltanto le ore campionate e le quantità su schermo possono scomparire. Due scatti di prezzo non misurano la latenza di un ordine reale. [Spread, profondità, latenza ed esclusioni](scalp-book.csv)

Il lotto separato SC15-SPLIT esegue una nuova ipotesi a quantità invariata: acquistare metà a +1 minuto e metà a +2 conservando la stessa uscita, incidendo una sola volta sulle quote invariate. Il lavoro di Almgren e Chriss motiva il confronto tra impatto e rischio di attesa. La divisione a metà è un adattamento sperimentale. Tra i casi abbinabili da 1.000 USD il guadagno relativo è 0,23 USD per BTC (44 coppie) e 0,27 per ETH (51). **Entrambi i bracci restano in perdita.** In particolare 35 casi BTC e 25 ETH superano il budget con la seconda metà differita. L’esclusione può favorire la media della variante. Le osservazioni raccolte dopo il congelamento hanno un conteggio separato e insufficiente. [Preregistrazione](SC15-SPLIT.json) · [Tutti gli esiti](SC15-risultati.csv) · [Prima ricevuta successiva](SC15-prima-ricevuta.json) · [Almgren e Chriss](https://doi.org/10.21314/JOR.2001.041)

## Osservazione e riproducibilità

Il 30 novembre il monitor BTC preesistente ha registrato il target **liquidità**, saldo simulato 10.000 USD, zero ordini della candidata. Per ETH la finestra congelata va dal **7 dicembre 2026 all’8 marzo 2027 escluso**. La ricorrenza già presente richiama il lettore delle ricevute H4 e del book e archivia i volumi M1. Il primo controllo ha trovato 720 minuti di volume e zero minuti valutabili nella futura finestra. Il collector del book ha una propria scadenza precedente a marzo. Minuti successivi scoperti restano nel denominatore; con copertura congiunta inferiore al 95%, meno di 20 cicli o DD superiore al 35% manca il requisito di promozione. Il riepilogo locale del BTC e i confronti futuri con VT hanno calendari propri. Nessun nuovo monitor di book. [Ricevuta datata](osservazione.json) · [Protocollo dell’audit](protocollo.md) · [Registro](registro.json)

Il controllo offline usa solo Python standard dalla radice del repository.

```sh
python3 -m lean.sw15.verify
(cd risultati/SW15 && sha256sum -c SHA256SUMS)
```

Il replay completo richiede i dati nativi Kraken M1 di CICLO-06/07, gli input ETF del progetto, NumPy, SciPy, requests e un compilatore C++. La seconda sede utilizza l’API pubblica Coinbase, senza credenziali. Le ricevute di origine, i dati grezzi, il book e i contenuti personali rimangono locali. Gli hash e la verifica dei 34 conti originari SW14 e dei 101 ticket sono pubblicati. [Impronte e provenienza](provenienza.json) · [Codice](../../lean/sw15/)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m lean.sw15.matrix
python3 -m lean.sw15.capital
python3 -m lean.sw15.annual
python3 -m lean.sw15.threshold
python3 -m lean.sw15.ledger
python3 -m lean.sw15.coinbase_sequence
python3 -m lean.sw15.coverage
python3 -m lean.sw15.scalp
python3 -m lean.sw15.verify
```
