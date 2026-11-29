# OFI degli eventi al miglior bid e ask su Kraken

Il movimento del prezzo durante il minuto con squilibrio è visibile su entrambi gli asset. Nei cinque minuti successivi il vantaggio medio firmato resta compreso fra −1,46 e +0,33 punti base. Sul sottoinsieme di previsioni rialziste acquistabili spot il movimento medio lordo è negativo in tutti e quattro i confronti temporali. Entrambe le regole su questi mercati si fermano allo screening. L'esito riguarda questa soglia, questo orizzonte e queste giornate.

| Asset | Primi giorni dei mesi 2026 | Segnali con quote appaiate | Movimento contemporaneo firmato, bp | Movimento futuro firmato, bp | Futuro medio dei soli segnali di acquisto, bp | Ordini da 100 USD entrati e interamente usciti, stress | Netto medio sul capitale speso per uscita completa, bp |
|---|---|---:|---:|---:|---:|---:|---:|
| BTC | Marzo–giugno | 219 | +9,72 | +0,33 | −0,23 | 35 di 56 entrati | −165,3 |
| BTC | Luglio–novembre | 295 | +6,85 | −0,52 | −1,24 | 53 di 79 entrati | −168,2 |
| ETH | Marzo–giugno | 214 | +11,19 | −0,26 | −0,95 | 23 di 37 entrati | −169,7 |
| ETH | Luglio–novembre | 260 | +8,36 | −1,46 | −0,58 | 15 di 42 entrati | −167,5 |

Il movimento firmato moltiplica la variazione del midpoint per il segno della previsione. Le percentuali di accordo, i valori mediani e le direzioni separate si trovano nel risultato. La tabella impiega la prima quotazione ricevuta da 3 secondi dopo il segnale e la prima da 3 secondi dopo il termine nominale. Due segnali ETH del secondo periodo hanno quote mancanti in almeno uno scenario e restano nel conteggio delle 990 decisioni iniziali.

Con **1.000 USD** i test di stress hanno 14 e 9 uscite intere per BTC con medie di −170,1 e −167,5 bp. ETH ha una sola uscita intera nel primo campione a −172,4 bp e nessuna nel secondo. Con **10.000 USD** soltanto BTC nel primo campione ha uscite intere, due a −173,5 bp in media. La frequenza scende perché il singolo ordine deve poter essere ricevuto entro il 2% del volume esposto al primo ask. Alla rivendita il modello può consumare fino al 2% del bid, il residuo rimane inventario. Le due valutazioni del residuo sono esplicite. Un inventario valutato zero alla scadenza rappresenta un limite pessimista, non una perdita osservata.

Il risultato in USD somma prove indipendenti con capitale disponibile a ogni segnale, senza compounding. I costi includono lo spread effettivo, la commissione taker d'ingresso alla fascia iniziale dello 0,80% per lato e uno slippage aggiuntivo di 4 bp per lato nello stress, 1 bp nel caso base. La tariffa congelata è una proxy per le date storiche. Un conto con volume pregresso potrebbe accedere a fasce diverse. «Interamente uscito» significa che l'intera quantità è compatibile con il limite di volume simulato su entrambi i lati. Nessun eseguito di broker viene presupposto. Il campione consiste in nove giorni UTC discontinui scelti per disponibilità, quattro nel primo gruppo e cinque nel secondo. I file erano già serviti a un altro studio. Qui non c'è una curva patrimoniale continua, una verifica prospettica o una statistica annualizzata.

La formula deriva dai cambiamenti distinti di prezzo e quantità al miglior bid e ask. Il paper introduce una relazione **contemporanea** su azioni statunitensi. La normalizzazione per la profondità del minuto precedente, lo z-score sugli ultimi 60 minuti, la soglia assoluta 2 e la previsione crypto a 5 minuti sono adattamenti di questo progetto. [Cont, Kukanov e Stoikov, §§2.1 e 2.3](https://arxiv.org/pdf/1011.6402)

Il controllo ha letto 15.822.731 righe ricevute. I timestamp, i prezzi e le quantità delle quote di esecuzione sono stati confrontati contro 51.840 ancore minuto/scenario del decodificatore congelato. Le aggregazioni usano l'orologio del ricevente e raggruppano quote aventi lo stesso timestamp prima di calcolare i cambiamenti. I due intervalli fra quote superiori a 60 secondi interrompono la catena. Le prove sintetiche coprono segni, causalità, riscaldamento, assenza di sovrapposizioni, rifiuti e vendite incomplete. Il confronto dei decodificatori condivide il nastro originario Kraken distribuito da Tardis.

- [Protocollo congelato, impronte dei dati e criterio economico](protocollo.json)
- [Esiti per periodo, singola giornata, direzione, costo e capitale](screen.json)
- [Calcolo e controlli su quote, prezzi e quantità](../../../lean/ciclo09/ofi.py)
- [Test sintetici riproducibili](../../../lean/ciclo09/ofi_test.py)
- [Catalogo dei nastri con URL originali e SHA-256](../KRAKEN/fonti-complete.json)

Dal clone, con i file privati previsti dal catalogo presenti, eseguire `python3 -m unittest lean.ciclo09.ofi_test` e `OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo09.ofi`. Una variazione del risultato congelato interrompe il processo.
