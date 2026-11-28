# Diagnosi TradingView per Astra Pro

**Confermata.** Ho riaperto nell’editor Desktop personale sia Bear 2h sia test gartley. La copia corrente di Bear, revisione 10, termina alla riga 86 dentro una richiesta di dati. Impronta e contenuto coincidono con la prima acquisizione. La cronologia nativa contiene dieci revisioni. Ho recuperato un indicatore completo da 444 righe e la precedente strategia short v2 da 808 righe. Ho eseguito la v2 in una copia separata. Per gartley l’unica revisione esposta è la v1 dell’8 dicembre 2023. La riga 51 si ferma su un identificatore indefinito e il sorgente non contiene ordini. Le copie private sono conservate per versione e impronta. [Impronte delle revisioni e catalogo delle 32 voci](pine-risultati.json)

## Otto prove nell’emulatore nativo

| Script e grafico Kraken | Inizio del periodo visualizzato | Capitale iniziale | P&L del report | Vincenti / chiuse | Drawdown |
|---|---|---:|---:|---:|---:|
| ETH Swing 1D, ETH/USD giornaliero | 7 agosto 2015 | 10.000 USD | −3.572,60 USD | 14 / 42 | 36,87% |
| Bear 2h, copia della v2, BTC/USD 2H | 1 gennaio 2025 | 1.000 USD | −16,59 USD | 5 / 18 | 2,02% |
| Bull 1h, BTC/USD 1H | 1 gennaio 2026 | 1.000 USD | +6,02 USD | 5 / 12 | 0,71% |
| GOD STRATEGY 7.1, BTC/USD 1H | 1 gennaio 2026 | 100.000 USD | −33.075,10 USD | 13 / 23 | 38,05% |
| Strategy 1.35, BTC/USD 1H | 1 gennaio 2026 | 150 USD | −10.691,40 USD | 21 / 42 | 2.871,93% |
| BTC HALF GOD BTC 1min, BTC/USD 1m | 23 novembre 2026 | 100.000 USD | +7.285,80 USD | 229 / 280 | 2,48% |
| Study 1.35, BTC/USD giornaliero | 6 ottobre 2013 | 100.000 USD | +29.707,30 USD | 6 / 11 | 24,57% |
| test shorts, SOL/USDT giornaliero | 13 ottobre 2022 | 100.000 USDT | −22,55 USDT | 3 / 4 | 0,27% |

Tutti i report sono stati letti il 28 novembre 2026 durante la seduta. Ogni riga conserva la propria finestra e il proprio capitale. Il pacchetto conserva l’impronta del report nativo. Bull e Bear impostano 0,05% per lato e tre tick di slippage. ETH imposta 0,10% per lato e due tick. Gli altri cinque usano il modello a costo zero. Il conto nativo Strategy 1.35 con 150 USD e ordini da un contratto BTC supera la capacità di acquisto di un conto spot interamente coperto. Per SOL mancano una serie di costi di prestito e la disponibilità storica dello short.

**Sensibilità HALF GOD.** Sul conto a costo zero il guadagno medio del report è 26,02 USD per trade chiuso. Assumendo un BTC per ciascun ingresso e uscita, i 280 trade hanno un controvalore complessivo di almeno 32,04 milioni di USD, usando il minimo delle sei giornate Kraken. Bastano al più **2,27 punti base per lato** per assorbire il profitto indicato. Tenendo gli eseguiti fissi, 3 punti base per lato costano almeno 9.611,40 USD. Un replay con quantità e vincoli di capitale ricalcolati può dare un conto differente. [Fonte OHLC giornaliera Kraken](https://api.kraken.com/0/public/OHLC?pair=XBTUSD&interval=1440)

## Segnali, disponibilità e uscite

- **ETH Swing.** Ho abilitato la colonna del motivo di uscita e verificato tutte le 42 righe dell’emulatore. Quaranta chiusure riportano l’ordine combinato stop/target e due l’inversione del trend. Il trailing ha zero eseguiti. Le due chiamate protettive richiedono la stessa posizione di un ETH. La prima ne riserva la quantità disponibile. Una seconda implementazione è ripartita da 4.126 candele giornaliere indipendentemente dal primo motore. Su 42 operazioni native, ha ritrovato le stesse date di entrata e uscita, entrambi i prezzi entro 0,02 USD e il corretto motivo di uscita per 41. Resta assente localmente l’ingresso nativo del 23 novembre 2016. [Regole sulle quantità riservate](https://www.tradingview.com/pine-script-docs/concepts/strategies/)
- **Bull 1h.** Alla prima, seconda e terza chiusura oraria il filtro 4H live si può ancora modificare. Sullo storico ricaricato arriva il nuovo valore alla quarta chiusura. Ho ricostruito i due calendari dalle OHLC Kraken del 2023–25. Su 6.565 blocchi completi, il regime differisce rispettivamente 260, 288, 301 e **zero** volte per le quattro chiusure. Nove blocchi parziali sono esclusi dal conteggio. Per trasformare una delle 849 divergenze di regime in un diverso ordine devono essere soddisfatte anche le altre condizioni di ingresso e di rischio. La parità degli alert live richiede notifiche raccolte in diretta. [Semantica dei timeframe superiori](https://www.tradingview.com/pine-script-docs/concepts/other-timeframes-and-data/)
- **Pivot.** Venti voci correnti contengono chiamate pivot, con diciannove impronte distinte. La verifica sintattica non ha trovato spostamenti grafici negativi espliciti. In Strategy 1.35 il pivot centrale diventa conoscibile dopo 21 barre sulla destra. Sul grafico 1H servono 21 barre orarie, poi la prima apertura prevista per l’ordine. La famiglia HALF GOD usa anche lunghezze più brevi. Nella variante BTC 1m le istruzioni short sono commentate. Le etichette e gli alert degli studi hanno regole proprie. In una strategia, una chiamata alertcondition da sola non crea una condizione selezionabile per un alert di strategia. [Alert di indicatori e strategie](https://www.tradingview.com/pine-script-docs/concepts/alerts/)
- **Prototipi.** TEST ALEX combina calendario lunare, ordini a pivot e una seconda dichiarazione di script dedicata agli alert UT. L’emulatore segnala errore di compilazione. Test D presenta una parentesi aperta nel parametro MACD e l’editor segnala l’errore alla riga 7. FULL GOD 7.2 dichiara un indicatore e usa chiamate di disegno in blocchi locali. Quest’ultimo riscontro è statico. Per queste tre famiglie e gartley manca un originale eseguibile nella versione esaminata. Una correzione o l’introduzione di uscite darebbe una nuova variante. [Vincoli delle funzioni di disegno](https://www.tradingview.com/pine-script-docs/visuals/plots/)

## Cinque confronti spot con BTC e VT, 2023–2025

**Cambiata per una diversa interpretazione.** Queste prove usano 10.000 USD iniziali, esposizione long interamente finanziata oppure liquidità, ordini al successivo open osservato, incrementi da 0,00000001 BTC, quantità minima 0,00006 BTC e controvalore minimo 0,50 USD. L’ipotesi per BTC è 50 punti base per lato, inclusi commissione ed esecuzione. Il benchmark VT usa la serie total return congelata con una frizione ipotizzata di 10 punti base per lato e valorizzazione alla chiusura disponibile. Ogni conto riceve lo stesso numero di versamenti. Il saldo finale comprende il costo stimato di liquidazione. I minimi dell’ordine vengono dalla scheda Kraken attuale e restano da verificare lungo lo storico.

| Rappresentante e gestione | Saldo senza apporti | Saldo con 500 USD/mese | TWR con apporti | DD con apporti | Esposizione con apporti |
|---|---:|---:|---:|---:|---:|
| TeamUndergroundIndicator, rientro fra bande su barre 7H | 20.762 | 42.200 | +107,35% | 24,53% | 36,96% |
| Study 1.35, incrocio medie giornaliero | 17.992 | 37.223 | +78,87% | 37,84% | 76,80% |
| test 1, ordinamento delle tre medie giornaliere | 18.755 | 42.619 | +86,94% | 26,17% | 41,28% |
| Improved TeamUnderground, segnali EMA/RSI/volume giornalieri | 19.173 | 44.752 | +90,63% | 40,88% | 64,29% |
| Strategy 1.35, pivot 1H con uscita in liquidità | 11.899 | 29.657 | +18,40% | 41,57% | 54,03% |

Il PAC BTC termina a **52.412 USD** senza apporti e **83.121 USD** con apporti. Il PAC VT termina rispettivamente a **17.358 USD** e **40.606 USD**. Con apporti tre delle cinque gestioni chiudono sopra VT e tutte sotto BTC. Il JSON dettaglia i rendimenti annuali depurati dai flussi e i costi dei tre conti per ogni confronto.

**Regole aggiunte.** Per TeamUndergroundIndicator si decide di comprare alla chiusura sotto la banda inferiore precedente e di liquidare sopra la banda superiore precedente. Entrambi gli ordini vengono eseguiti al successivo open. Le barre sono aggregate su UTC con riavvio giornaliero alle 00 e ultima barra abbreviata. La parità delle barre 420 minuti con il grafico TradingView resta aperta. Per test 1 si mantiene BTC quando la media veloce supera quella intermedia e l’intermedia supera quella lenta. Per Improved TeamUnderground si entra sul primo BUY abilitato e si esce sul SELL. Per Strategy 1.35 il segnale short liquida il long. Per Study 1.35 è stata cambiata la quantità investita.

I dati 2023–25 erano già stati esaminati. I periodi del tester variano con grafico e timeframe. Le date di ultima revisione degli script non stabiliscono gli intervalli usati in origine per ottimizzarli. Il controllo pubblico si esegue dalla radice con `python3 -m lean.pine_audit.verify risultati/TRADEX-02`. La modalità `--private PERCORSO_REV2` verifica anche registri visivi, driver e archivi locali. [Dati pubblici Kraken](https://assets.kraken.com/marketing/institutions/OHLCVT_Full_PARTS_SHA256SUMS.txt) · [Conti, parametri e impronte](pine-risultati.json)
