# ETH/USD e BTC/USD · osservazione H1 prospettica

Questa verifica usa le ricevute pubbliche da Kraken già conservate dal monitor A08 sul Debian. La selezione di ETH PULL60 deriva dal ciclo 08. BTC è il controllo di trasferibilità. Abbiamo congelato due conti temporali indipendenti, dal 30 novembre al 9 dicembre 2026 inclusi e dal 10 al 19 dicembre inclusi. I tre capitali, la liquidità e il passivo ripartono ad ogni finestra. Al checkpoint le finestre devono ancora cominciare. [Specifica](protocollo.json) · [Impronta del codice](versione.json) · [Ricevuta di avvio](avvio.json)

Ogni segnale richiede otto osservazioni orarie consecutive acquisite dopo il congelamento. Il prezzo decisionale è il midpoint osservato nel minuto dell’ora UTC. Il replay storico con quote ad ogni evento usava l’ultimo midpoint prima del cambio d’ora. La diversa convenzione di campionamento è dichiarata nel protocollo. Una posizione può aprirsi soltanto a una ricevuta successiva, tenendo conto di disponibilità sul lato opposto del book e dei minimi italiani verificati. Lo stress aumenta il ritardo e lo slippage, riduce la quantità utilizzabile al miglior prezzo e applica la commissione taker dello 0,80% su entrambi i lati. Sono modelli di esecuzione su quotazioni osservate.

Il processo esistente continua a raccogliere il book. La ricorrenza intraday già configurata esegue la seguente elaborazione in sola lettura. Il calcolo è ripetibile dal registro ricevuto e si ferma al minuto completo precedente. Il rapporto locale contiene cassa disponibile, cicli chiusi, risultati delle vendite parziali, quantità residua, NAV stimato e quantità valorizzabile all’ultimo miglior bid osservato. Il gate di copertura richiede almeno il 98% dei minuti e confini orari tutti presenti. Fino al termine non si formula un giudizio su una finestra completa.

```sh
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo09.shadow
```

I riepiloghi della ricorrenza sono in `~/.local/share/quant-monitor/ciclo09/shadow/receipt.json`. Per i costi e la disponibilità dello strumento consultare [sede e condizioni italiane](../sede-italia.json).
