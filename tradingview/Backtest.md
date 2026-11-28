# Quant Monitor · Impulse + Oracle

Strategia Pine v6 per candele standard OANDA:XAUUSD a 15 minuti, compilata e salvata nella libreria personale di TradingView Desktop il 27 novembre 2026. Il piano Basic ha rifiutato un terzo indicatore sul layout Prova e un secondo layout salvato. L’albero degli oggetti presenta ancora Impulse Marker e The Oracle. Il backtest numerico è stato eseguito fuori da TradingView, con una riproduzione indipendente degli ordini.

## Regola congelata prima della verifica

La direzione proviene dalla media zero-lag a 70 barre con bande di volatilità di Impulse Marker. Il momentum di Oracle è la media di Hull a 50 barre della variazione del prezzo sulle precedenti 50 barre. Entrambe le formule sono ricostruite da indicatori pubblici e confrontate con il grafico originale. La media semplice a 960 chiusure e lo stop costituiscono scelte di questa strategia.

- Il BUY richiede trend rialzista, prezzo sopra la media a 960 barre e momentum sotto zero che attraversa verso l’alto il proprio valore di due barre prima.
- Il SELL richiede trend ribassista, prezzo sotto la stessa media e momentum sopra zero che attraversa verso il basso il proprio valore di due barre prima.
- Il segnale si conferma a candela chiusa. L’ordine simulato entra all’apertura successiva. Lo stop dista 2,5 ATR a 70 barre dal prezzo eseguito. La svolta opposta di Oracle o il cambio di trend di Impulse chiude la posizione. Un ingresso opposto completo ha priorità e inverte la posizione.
- La strategia mostra BUY e SELL sulla candela di conferma. Gli alert sui segnali e quelli sugli ordini eseguiti corrispondono a eventi distinti. Nella libreria personale è presente lo script. Sul layout Prova i due indicatori occupano entrambi gli slot Basic.

Le regole direzionali derivano dalle pubblicazioni di [AlgoAlpha](https://www.tradingview.com/script/tHK4O1Fi-Zero-Lag-Trend-Signals-MTF-AlgoAlpha/) e [BigBeluga](https://www.tradingview.com/script/frV6xCiE-Momentum-Shift-Bigbeluga/).

## Risultati fuori selezione

Capitale di riferimento 10.000 USD, posizione fissa di un’oncia, nessun reinvestimento. Le due finestre annuali iniziano senza posizioni e si chiudono all’ultima quotazione disponibile. Sono valutazioni storiche retrospettive. Il 2026 era già stato esaminato per il solo Impulse Marker.

| Periodo e modello di esecuzione | Operazioni | Risultato USD | Profit factor | Drawdown massimo USD |
|---|---:|---:|---:|---:|
| 2025, bid/ask storico + 0,10 USD per operazione completa | 119 | +152,07 | 1,18 | 207,76 |
| 2026 fino al 13 novembre, stesso modello | 87 | −42,17 | 0,96 | 508,33 |
| 2025, costo fisso 0,50 USD per operazione completa | 118 | +234,84 | 1,29 | 209,99 |
| 2026 fino al 13 novembre, stesso costo fisso | 87 | −31,34 | 0,97 | 503,18 |
| 2025, costo fisso 1 USD | 118 | +175,84 | 1,21 | 213,49 |
| 2026 fino al 13 novembre, costo fisso 1 USD | 87 | −74,84 | 0,94 | 524,68 |
| Deriv, gennaio–26 novembre 2026, costo fisso 0,50 USD | 94 | −130,96 | 0,90 | 383,08 |

Con bid/ask osservato, il totale delle due finestre è +109,90 USD su 206 operazioni. Il 2026 perde su entrambi i feed e il drawdown 2026 sulla serie primaria raggiunge 508,33 USD, circa il 5,08% del capitale iniziale annuale. Il criterio fissato per considerare la strategia profittevole richiedeva un utile in entrambi i periodi, sia a costo fisso sia con spread osservato. Il risultato non soddisfa quel criterio.

Nel modello bid/ask, gli acquisti avvengono su ask e le vendite su bid. Lo stop long si attiva sul minimo bid, quello short sul massimo ask. Uno scavalcamento dello stop all’apertura usa il primo prezzo osservato. Gli 0,10 USD aggiuntivi sono attrito ipotizzato e coprono andata e ritorno. Il modello a costo fisso usa una singola serie di quotazioni più 0,25 USD per lato come il Pine. Rispetto al modello bid/ask, la diversa attivazione degli stop può modificare anche il numero delle operazioni. Swap, slittamento variabile, liquidità disponibile e tariffe effettive Bullwaves restano esclusi. Il drawdown segue le chiusure M15 e gli ordini eseguiti. Il calo all’interno di una candela può essere maggiore.

## Selezione e qualità dello storico

Sul 2022–2024 sono state confrontate quattro combinazioni di trend, segno, pendenza e svolta. Nessuna ha superato la soglia di due anni positivi su tre. È stata quindi aggiunta una sola regola con filtro SMA a 960 barre, prima di aprire i risultati 2025 e 2026. Sullo storico iniziale questa quinta regola ha prodotto +116,53 USD nel 2022, +0,56 nel 2023 e −121,44 nel 2024 a costo fisso. È stata congelata per i test successivi.

Lo storico HistData tra febbraio e luglio 2023 presenta frequenti ore mancanti. Nella verifica di sensibilità con copertura 2023 più completa il risultato del 2023 passa da +0,56 a **−50,43 USD**. Sul campione corretto nessuna delle cinque varianti supera il requisito di selezione. La regola già congelata è stata mantenuta e le conclusioni 2025 e 2026 restano identiche. Un replay indipendente ha riprodotto verso, prezzi e risultati delle operazioni di verifica.

La serie allineata conta 115.118 candele dal 2 gennaio 2022 al 13 novembre 2026. Il 2023 integra dati bid/ask distribuiti come Dukascopy. Questa serie e HistData condividono quasi tutti i prezzi: il loro confronto verifica soprattutto la copertura. Deriv fornisce il controllo di prezzo separato. Le quotazioni dei test esterni possono differire dal feed OANDA dell’app. [Specifiche HistData](https://www.histdata.com/f-a-q/data-files-detailed-specification/) · [Archivio M1 di confronto](https://github.com/kevingtlin/Market-Data-Lab/tree/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7) · [API Deriv](https://developers.deriv.com/docs/data/ticks-history/)

## Riproduzione

L’archivio contiene candele, prezzi di esecuzione per operazione, provenienza dei dati, piano di selezione, risultati e una copia del simulatore e del Pine. Nel registro delle operazioni le colonne sono apertura UTC della candela di entrata e uscita (secondi Unix, stop intrabar assegnato alla sua candela), direzione (+1 o −1), prezzo di entrata, prezzo di uscita, profitto in USD e motivo dell’uscita. La liquidazione a fine finestra è marcata all’estremo finale della candela.

Dalla directory estratta, con Python 3:

```sh
python3 verifica.py training-histdata.json.gz --period train --output selezione.json
python3 verifica.py xauusd-allineato.json.gz --period test --rule E --output risultati.json --trades operazioni.json
python3 verifica.py deriv.json --period test --rule E --single-price --output controllo-deriv.json
```
