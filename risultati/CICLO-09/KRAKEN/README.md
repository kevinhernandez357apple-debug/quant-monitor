# Kraken spot USD · nove date storiche su book nativo

Sulle nove date, 0 dei 324 conti strategia/giorno chiudono sopra la liquidità. Con il riscaldamento aggiuntivo, il conteggio è 0 su 96. Capitale, costi e regole replicati nella stessa giornata costituiscono scenari correlati. I primi del mese da marzo a novembre 2026 erano stati registrati prima del download. Ogni saldo riparte da liquidità e volume commissionale zero alle 00:00 UTC. Un rendimento settimanale, un CAGR e una serie continuativa di giorni vincenti o perdenti richiedono osservazioni nei giorni intermedi.

## Quanto cambia il conto da 1.000 USD

Media in dollari per giornata osservata, costi base. Le colonne realizzato e residuo valutato sommano al P&L medio delle nove date. Il residuo include il costo di liquidazione simulato. Gli eseguiti sono simulati. Il PAC compra sul medesimo book e sostiene gli stessi costi. La liquidità produce zero USD.

| Spot | Regola | Mar–giu | Lug–nov | Realizzato | Residuo | PAC | Giorni sopra PAC | Giri chiusi | Capitale medio impegnato | Peggior DD intraday |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| BTC | PULL60 | -20.27 | -22.63 | -18.97 | -2.62 | -15.14 | 3/9 | 17 | 145.63 | 4.56% |
| BTC | FADE15 | -43.11 | -32.22 | -37.06 | -0.00 | -15.14 | 2/9 | 36 | 144.93 | 7.66% |
| BTC | IMB1 | -90.57 | -141.51 | -116.65 | -2.22 | -15.14 | 1/9 | 274 | 55.21 | 22.40% |
| ETH | PULL60 | -11.95 | -8.72 | -9.13 | -1.02 | -12.89 | 5/9 | 14 | 84.13 | 4.43% |
| ETH | FADE15 | -27.16 | -31.23 | -29.42 | -0.00 | -12.89 | 2/9 | 34 | 119.99 | 6.41% |
| ETH | IMB1 | -130.22 | -103.94 | -115.18 | -0.44 | -12.89 | 0/9 | 380 | 53.62 | 18.15% |

## Capitale, costi e frequenza

Per ciascun conto la tabella riunisce i sei incroci strumento/regola e tutte le nove date. Il massimo realizzato e il massimo netto valutato possono provenire da simulazioni diverse. Il conteggio delle giornate include anche gli zeri.

| Capitale | Scenario | Conti/giorno | Conti piatti | Netto medio USD | Realizzato massimo USD | Netto massimo USD | Giri medi/giorno |
|---:|---|---:|---:|---:|---:|---:|---:|
| 100 | base | 54 | 1 | -14.02 | 0.00 | 0.00 | 13.93 |
| 100 | stress | 54 | 1 | -12.21 | 0.00 | 0.00 | 12.33 |
| 1000 | base | 54 | 1 | -55.45 | 0.00 | 0.00 | 13.98 |
| 1000 | stress | 54 | 1 | -43.37 | 0.00 | 0.00 | 14.89 |
| 10000 | base | 54 | 1 | -120.57 | 0.00 | 0.00 | 13.96 |
| 10000 | stress | 54 | 1 | -74.99 | 0.00 | 0.00 | 14.80 |

La classificazione di regime usa il rendimento del giorno precedente sul mercato Kraken delle transazioni. Le soglie sono +1% e −1%. Il conto della tabella seguente è da 1.000 USD con costi base. Campioni piccoli e giornate che si ripetono fra le tre regole limitano il confronto.

| Regime al via | Date/strumento | PULL60 USD/giorno | FADE15 USD/giorno | IMB1 USD/giorno |
|---|---:|---:|---:|---:|
| bear | 4 | -14.06 | -23.57 | -100.34 |
| bull | 6 | -21.69 | -34.85 | -144.24 |
| sideways | 6 | -10.15 | -38.55 | -96.38 |
| unknown | 2 | -19.22 | -31.81 | -132.68 |

## Quanto si muove il prezzo dopo un segnale

Media in punti base dal primo book ammesso dopo la decisione al termine fisso. La soglia comprende spread, fee del livello iniziale e impatto simulato in entrata e uscita. Il rendimento netto applica i due prezzi e le commissioni ai rispettivi lati. Gli orizzonti possono sovrapporsi. Il conto eseguito applica le fasce taker sulla base del proprio volume e FADE15 può uscire prima dei 90 minuti.

| Spot | Regola | Orizzonte | Segnali valutabili | Movimento lordo | Soglia media | Netto | Troncati a fine giorno |
|---|---|---:|---:|---:|---:|---:|---:|
| BTC | PULL60 | 180 min | 36 | -5.06 | 163.42 | -165.76 | 3 |
| BTC | FADE15 | 90 min | 114 | 12.14 | 163.43 | -148.86 | 2 |
| BTC | IMB1 | 5 min | 1330 | 0.94 | 163.38 | -159.83 | 6 |
| ETH | PULL60 | 180 min | 28 | -10.78 | 163.75 | -171.72 | 6 |
| ETH | FADE15 | 90 min | 101 | 13.46 | 163.74 | -147.86 | 3 |
| ETH | IMB1 | 5 min | 811 | 0.31 | 163.77 | -160.83 | 5 |

## Effetto del riscaldamento H1

PULL60 richiede otto ore complete di book nativo nel test primario. La sensibilità introduce otto chiusure orarie precedenti dal mercato delle transazioni Kraken, poi usa i nuovi midpoint osservati. La tabella confronta soltanto le otto date con storico preliminare disponibile, marzo–ottobre, e il conto da 1.000 USD a costo base.

| Spot | P&L medio primario USD | P&L medio con warm-up USD | Ore verificabili su entrambi | Discordanze di segnale | Segnali aggiunti nelle ore iniziali |
|---|---:|---:|---:|---:|---:|
| BTC | -22.85 | -39.43 | 112 | 0 | 21 |
| ETH | -8.05 | -18.91 | 107 | 0 | 20 |

## Esecuzione, copertura e decisione

I 18 archivi coprono tutti i 25,920 minuti strumento/data. Gli aggiornamenti raggruppati con identico tempo di ricezione sono 15,621,215. Il controllo separato ha ritrovato sul CSV originale 13,276 fill scaglionati fra gli scenari, corrispondenti a 5,213 istanti distinti per strumento e giorno. Scarto massimo sul prezzo simulato 0 USD; scarto massimo nella riconciliazione dei conti 5.46e-12 USD. Regole originali, sede, book, modello commissionale e ipotesi di impatto sono condivisi. [Controllo sul nastro](verifica-nastro.json) · [Registro dei conti](controllo.json.gz)

Un tentativo di ordine simula l’attraversamento del book al primo aggiornamento ricevuto almeno 1 s o 3 s dopo il confine decisionale, entro la finestra del protocollo. La quantità massima è il 10% o il 2% del primo livello registrato. Il costo d’impatto aggiunto per lato è 1 o 4 pb. I prezzi d’impatto sono stime di costo medio per unità, e possono cadere fra due tick ammissibili. La quantità visibile potrebbe essere già stata cancellata al momento di un ordine reale. Il timestamp locale è quello del raccoglitore storico. Non sono disponibili ricevute di un broker. [Specifica](protocollo.json)

Il modello usa il tariffario congelato con fascia taker iniziale dello 0,80% per lato, minimi di 0,00006 BTC o 0,002 ETH e controvalore minimo 0,50 USD. Il costo applicato storicamente a uno specifico conto rimane ignoto. La contabilizzazione è spot in USD, con interessi sulla cassa e finanziamento pari a zero, imposte escluse. [Commissioni Kraken](https://www.kraken.com/pro/fees) · [Specifiche rilevate](specifiche-kraken-oggi.json)

Il campione comprende un giorno di ciascuna di nove settimane ISO. I risultati per giorno, gli ordini, i rifiuti per minimo, i residui, le sequenze di perdite entro la singola giornata e la frequenza per giorno comprensiva degli zeri sono pubblicati per ciascun capitale. Il controllo aggiuntivo non ha accertato un intervallo BBO gratuito continuo. [Dati disponibili senza chiave](https://docs.tardis.dev/downloadable-csv-files/overview) · [Prove di copertura](copertura-continua.json) · [Cambio simbolo BTC](protocollo-simboli.json)

Tutte e tre le famiglie taker restano escluse dalla promozione. FADE15 mostra un piccolo movimento lordo coerente con il segnale, ma la distanza dalla soglia di pareggio resta ampia su entrambi gli strumenti. La replica conserva i segnali già congelati. La prossima verifica pertinente è un campione consecutivo di book raccolto con parametri fissati, comprensivo di warm-up e volume commissionale realmente maturato.

[Tutti i conti e i giorni](accounts.json.gz) · [Sintesi per regola, capitale, costo e coorte](sintesi.json.gz) · [Singoli eseguiti simulati](eseguiti.json.gz) · [Opportunità dopo ogni segnale](midpoint.json.gz) · [Fonti e impronte](fonti-complete.json) · [Protocollo e fonti delle regole](protocollo.json)

Per rigenerare con le impronte congelate, dalla radice del repository eseguire nell’ordine i moduli Python 3 `lean.ciclo09.kraken_data`, `lean.ciclo09.kraken_symbols`, `lean.ciclo09.kraken_run`, `lean.ciclo09.kraken_check` e `lean.ciclo09.kraken_report` con `python3 -m`. L’archivio degli scambi Kraken minuto è richiesto per la sensibilità H1. Una nuova registrazione può usare le specifiche congelate qui pubblicate. Le fonti grezze restano in archivio privato.
