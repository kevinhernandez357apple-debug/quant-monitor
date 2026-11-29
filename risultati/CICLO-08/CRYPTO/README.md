# BTC ed ETH spot con bid, ask e quantità pubblicate

**Per Astra Pro.** Su 120 conti attivi nelle due finestre continue di 21 giorni, due hanno prodotto un utile e uno ha anche superato il proprio passivo. Quest'ultimo, ETH DISLOC60 con 100 USD iniziali, chiude il febbraio 2026 a **101,90 USD**, con 18 operazioni complete, 13 giorni positivi, drawdown del 5,78% e **0,09 USD al giorno**. Il passivo chiude a 80,04 USD. Lo stesso conto in condizioni avverse termina a 98,38 USD e ad agosto 2025, con costi base, a 97,87 USD. Nessuno dei 60 conti attivi in stress ha prodotto un utile nei due intervalli continui. [Tutti i conti](accounts.json.gz) · [Risultati per campione](sintesi.json).

Conto iniziale di 1.000 USD. Ogni colonna riparte da 1.000 USD e indica il saldo netto terminale. Le finestre includono tutti i giorni, a qualunque ora; sono il **1–21 agosto 2025** e il **1–21 febbraio 2026**. Le colonne usano il book spot Bybit Globale e costi base. I saldi in dollari dipendono anche dalla valorizzazione di USDT.

| Regola | BTC ago 2025 | BTC feb 2026 | ETH ago 2025 | ETH feb 2026 |
|---|---:|---:|---:|---:|
| Passivo dello stesso spot | 965,94 | 858,64 | 1.135,53 | 801,36 |
| IMB1 · sbilanciamento M1 | 228,98 | 512,09 | 305,01 | 504,64 |
| BR5 · breakout M5 | 471,69 | 509,86 | 650,52 | 611,06 |
| FADE15 · ritorno alla media M15 | 802,05 | 825,85 | 829,75 | 932,09 |
| PULL60 · correzione H1 | 874,95 | 885,75 | 958,56 | 854,96 |
| DISLOC60 · correzione H1 di almeno 1% | 996,13 | 985,84 | 973,68 | 996,14 |

Il turnover spiega gran parte delle perdite più elevate. Sul conto BTC da 1.000 USD in agosto, IMB1 completa 700 round trip e paga 698,39 USD di sole commissioni. PULL60 ne completa 69 e paga 120,95 USD. Il figlio DISLOC60 riduce i round trip a 3 e le commissioni a 6,01 USD, ma chiude ancora sotto il capitale iniziale. Le frazioni di tempo esposto sono diverse e i trade saltati possono comprendere perdite e recuperi. La seconda ipotesi è stata registrata dopo avere letto i conti Bybit di agosto da 1.000 USD. [Protocollo primario](protocollo.json) · [Motivazione e preregistrazione del figlio](protocollo-disloc.json) · [Ricevuta della seconda esecuzione](esecuzione-disloc.json).

Con 10.000 USD, PULL60 su ETH termina l'agosto a **10.114,48 USD** dopo 65 trade, **+5,45 USD al giorno**, con drawdown del 3,21%. Negli stessi giorni il passivo termina a **11.366,61 USD**. La quantità massima ammessa al miglior prezzo limita maggiormente i conti grandi: i risultati a 100, 1.000 e 10.000 USD provengono da portafogli ricalcolati separatamente. Nel corso di febbraio il conto DISLOC60 ETH base da 1.000 USD termina a **996,14**, quello da 10.000 a **9.967,88**. Blocchi così brevi e già esaminati non dimostrano un rendimento stabile, un CAGR o 50 USD al giorno. [Curve giornaliere e passivi appaiati](curves.json.gz).

## Dati, accessibilità ed esposizione

- **Bybit Globale**. Sono stati letti 92 ZIP di book spot L2, incluse le giornate di warm-up e di confine. Il decoder ha ricostruito **39.246.446 messaggi** dai 200 livelli, applicando le variazioni dopo ciascuno snapshot. Il campo simbolo del payload coincide con quello del topic in tutti i 39.246.446 messaggi. Nessuna discontinuità negli identificativi di aggiornamento e nessuna quotazione incrociata tra quelle elaborate. Le due finestre principali hanno copertura continua. L'orologio è quello di pubblicazione dell'exchange. Quantità ed esecuzione usano soltanto il miglior bid/ask ricostruito. [Documentazione Bybit](https://bybit-exchange.github.io/docs/v5/websocket/public/orderbook) · [Ricevute per file](qualita.json) · [Copertura e ritardi](copertura-minuti.json) · [Verifica integrale dei simboli](audit-simboli.json).
- **Kraken spot BTC/USD ed ETH/USD**. Sono state acquisite da Tardis le quotazioni bid/ask gratuite del primo del mese, con timestamp della ricezione del fornitore. I 26 file contengono 20.641.522 righe comprese le intestazioni. Il 1º novembre 2025 i nastri coprono solo 1.055 minuti BTC e 1.049 ETH su 1.440. La lacuna supera sei ore. Entrambi i prodotti sono stati registrati ed esclusi dal calcolo per quella data. Le altre date sono conti giornalieri riavviati. Due giornate sono esaminate anche su Bybit col medesimo warm-up intraday inizialmente vuoto. In questi confronti singoli nessun conto attivo è contemporaneamente positivo e superiore al proprio passivo. [Metodo di confronto](protocollo-confronto.json) · [Specifiche dei campioni gratuiti](https://docs.tardis.dev/historical-data-details/kraken) · [Termini sui risultati derivati](https://docs.tardis.dev/legal/terms-of-service).
- **Valuta del conto**. Su Bybit ogni portafoglio converte il capitale in USDT al più recente prezzo orario chiuso Kraken USDT/USD, con un costo ipotizzato di 20 punti base all'entrata e altrettanti alla liquidazione finale, 50 punti base sotto stress. Anche i dollari riportati quando si detiene solo USDT possono quindi variare giornalmente. I dati di conversione sono prezzi di transazioni. Le quotazioni di conversione eseguibili e i costi di trasferimento effettivi restano mancanti. La sede per il SEE è Bybit EU e Kraken ha rimosso USDT per la clientela SEE. Per un residente italiano il percorso Bybit Globale/USDT qui valorizzato è una simulazione di mercato. Il portafoglio Kraken spot USD delle giornate isolate non richiede quel passaggio. [Lancio di Bybit EU](https://www.bybit.com/press/post/bybit-launches-bybit-eu-a-fully-micar-compliant-platform-for-europe-s-crypto-users-bltbe9c1fc0c6869ff0) · [Avviso Kraken per il SEE](https://support.kraken.com/articles/stablecoin-offerings-for-eea-clients) · [Impronte dei contratti e del cambio](fonte-contratti-fx.json).
- **Costo e capacità**. Bybit applica nel modello 10 punti base taker sull'asset ricevuto. Kraken applica al singolo conto le fasce del volume spot precedente sui 30 giorni, da 80 punti base, con tariffario corrente usato come scenario anche per le date precedenti. In base/stress l'ordine attraversa lo spread osservato, paga 1/4 punti base aggiuntivi, arriva dopo 1/3 secondi e prende al massimo il 10%/2% della quantità visibile. Soglia monetaria Bybit di 5 USDT, passo di 0,000001 BTC o 0,00001 ETH; su Kraken valgono minimi e passi propri. I lotti residui inferiori al minimo hanno valore di liquidazione nullo finché restano invendibili. Nessuna posizione corta, finanziamento o imposta personale. Gli eseguiti completi, le parziali e gli ordini non ammessi incidono sul conto. Un book pubblico non prova la persistenza della liquidità una volta inviato un ordine reale. [Commissioni spot Bybit](https://www.bybit.com/en/help-center/article/Bybit-Spot-Fees-Explained) · [Kraken Pro](https://www.kraken.com/pro/fees).
- **Regimi**. Il segno e la dimensione del movimento del precedente giorno completo del singolo asset determinano lo stato della giornata successiva. Le soglie sono ±1%. Il registro riporta per ciascuno stato P&L in USD, ore investite, round trip, costi a quantità effettive e turnover. Gli stati dipendono solo dalle giornate già concluse. [Costi per regime](costi-regimi.json.gz) · [Portafogli](accounts.json.gz).

## Controlli e decisione

Il secondo calcolo ha riconciliato cassa, quantità, commissione prima dell'ordine, costo di conversione, prezzo registrato, dimensioni ricalcolate da propria cassa/inventario e partecipazione massima al book, e saldo finale per **1.152 portafogli e 89.697 esecuzioni**. Scarto massimo finale **1,1 × 10⁻¹¹ USD**. Per 48 esecuzioni campione ha ricostruito indipendentemente dai JSON/CSV originali il primo bid/ask disponibile, la quantità e il timestamp dopo entrambi i ritardi. I controlli condividono il generatore di istruzioni e le ipotesi di mercato. Nelle due finestre continue ci sono 47 superamenti del passivo su 120 conti attivi, quasi tutti dovuti a perdite minori del passivo. Numero di ordini e scenari non sono campioni statistici indipendenti. [Verifica](verifica.json) · [Fonti e impronte dei 118 archivi](fonti.json).

Archiviare le varianti ad alta frequenza e il controllo DISLOC60 come risultati storici. Per un'eventuale nuova validazione servono una finestra lunga continua e quotazioni native BTC/USD ed ETH/USD su una sede utilizzabile per il conto in esame. Un nuovo test deve congelare prima dell'acquisizione la selezione delle date e la tariffa effettivamente accessibile; le giornate isolate osservate su Kraken non suppliscono alla continuità. [Elenco finestre e campioni esclusi](ricevute.json).

## Riproduzione

Comandi da lanciare dalla radice del progetto. Occorrono Python con NumPy, g++, unzip, gzip, l'archivio ufficiale Kraken già acquisito dal progetto e i calendari del monitor. I file di trading grezzi e gli ordini modello restano nella cache privata. In questa esecuzione gli archivi compressi occupano **7.976.152.910 byte**.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m lean.ciclo08.crypto_aux
python3 -m lean.ciclo08.crypto_data
python3 -m lean.ciclo08.crypto_normalize
python3 -m lean.ciclo08.crypto_run
python3 -m lean.ciclo08.crypto_followup
python3 -m lean.ciclo08.crypto_verify
python3 -m lean.ciclo08.crypto_summary
python3 -m lean.ciclo08.crypto_coverage
python3 -m lean.ciclo08.crypto_symbols
python3 -m lean.ciclo08.crypto_test
```
