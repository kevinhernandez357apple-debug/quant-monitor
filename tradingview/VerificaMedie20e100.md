# Medie a 20 e 100 sedute

Strategia Pine v6 per OANDA:XAUUSD su candele standard di 15 minuti. Il grafico mostra la media veloce a 20 sedute in verde, la lenta a 100 in arancione e un’etichetta BUY o SELL quando cambia la posizione da mantenere.

## Leggere il segnale

Ogni giorno feriale la strategia osserva il prezzo alla chiusura della candela aperta alle 15:45 di Londra. Alle 16:00 locali calcola le medie includendo quella chiusura. BUY indica ingresso in oro quando la media a 20 sedute supera quella a 100 e la strategia era in liquidità. SELL chiude il long quando la media veloce torna uguale o inferiore alla lenta. Anche con un trend già rialzista, la prima osservazione valida dopo la data iniziale può dare il primo BUY del conto. La posizione massima è long. Un versamento mensile con il conto già investito incrementa le once e lascia invariato il segnale.

L’etichetta è sulla candela di conferma. Nel Tester la freccia di esecuzione cade sulla successiva apertura disponibile. Il codice decide solo su candele chiuse, tiene conto dell’ora legale di Londra ed esclude 1 gennaio e 25 dicembre UTC. Un’interruzione di oltre dieci giorni fra due rilevazioni azzera la memoria. Per la prima media lenta servono 100 chiusure. Su grafici corti il codice recupera direttamente dalle barre orarie le chiusure delle 16:00 di Londra per inizializzare le medie. Nelle sedute complete è lo stesso prezzo della candela M15 che finisce a quell’ora. Il codice usa soltanto barre orarie già confermate e passa alle rilevazioni M15 del grafico appena ne ha abbastanza. Se lo storico visibile comincia con una posizione già aperta, il Tester la indica come «Allineamento iniziale». Le etichette BUY/SELL, gli avvisi e la riga «Ultimo segnale» identificano i successivi cambi effettivi. La data nella tabella è quella della chiusura, in ora di Londra. La disponibilità dipende dallo storico fornito dall’app. [Esecuzione degli ordini in Pine](https://www.tradingview.com/pine-script-docs/concepts/strategies/) · [Documentazione TradingView sullo storico intraday](https://www.tradingview.com/support/solutions/43000480679-historical-intraday-data-bars-and-limits-explained/)

## Usare lo script

1. Aprire OANDA:XAUUSD, selezionare candele standard e intervallo 15m. Nel Pine Editor creare una nuova strategia, incollare il file Medie20e100Sedute.pine, salvarla e aggiungerla al grafico.
2. Le impostazioni iniziali continuano a generare segnali fino alla candela più recente. Per riprodurre la finestra dello studio scegliere inizio 1 gennaio 2017 UTC e attivare «Termina il test a una data» con fine esclusa 14 novembre 2026 UTC. Nella tabella controllare il «Primo versamento». L’intero studio parte il 3 gennaio 2017. Uno storico del grafico più corto produce un conto che inizia successivamente.
3. Nella finestra «Crea alert», per un solo avviso per segnale selezionare questa strategia e le sole chiamate alert(). Se interessa il momento di esecuzione simulata nell’emulatore, selezionare i soli riempimenti degli ordini. Scegliendo entrambi si possono ricevere due eventi per la stessa operazione. [Alert nelle strategie Pine](https://www.tradingview.com/pine-script-docs/concepts/alerts/)

Il Tester nativo opera con una posizione di un’oncia per mostrare ingressi e uscite. Il confronto con i versamenti è nella tabella in alto a destra e nella finestra dati. La tabella parte da zero per entrambi i conti, accredita per impostazione predefinita 500 USD al mese alla stessa apertura, paga 0,05 USD per oncia e per lato e usa uno spread totale impostabile (default 0,60 USD/oncia). Considera i prezzi del grafico come prezzi intermedi e arrotonda gli acquisti a 0,001 once. Il saldo è il patrimonio liquidabile, incluse le spese di vendita. Un’eventuale posizione residua alla data finale viene valutata per la tabella. Le statistiche del Tester possono mantenere l’operazione aperta. A fine studio il conto delle medie era in liquidità.

## Verifica del codice e dei saldi

Dal gennaio 2017 al 13 novembre 2026 i due archivi di prezzi hanno dato gli stessi 13 BUY e 13 SELL, con orari coincidenti. Nel registro della strategia compaiono anche 79 acquisti incrementali dovuti ai versamenti. Nella verifica, tutti questi acquisti hanno lasciato invariati etichette e alert di posizione. Il file Pine completo è stato analizzato con PineForge e interpretato localmente da PineTS 0.13.1. Sul campione di 11.900 candele reali che conserva tutti gli istanti di decisione ed esecuzione, marker e alert coincidono con i 26 attesi e i 13 trade simulati da un’oncia hanno gli stessi orari di ingresso e uscita. La contabilità indipendente sulle candele M15 complete ha riprodotto i saldi dei due conti e tutti i 119 valori mensili con lo spread fisso. Su 40 finestre di 5.000 barre le 2.200 osservazioni delle medie e della direzione coincidevano con quelle ottenute avendo lo storico esteso. Verificate anche due finestre di 13.000 barre, candele mancanti e pause oltre dieci giorni.

| Conto continuo con 59.500 USD versati | Strategia | PAC | Differenza |
|---|---:|---:|---:|
| Backtest originale con bid e ask storici | 129.050,83 USD | 126.929,92 USD | +2.120,91 USD |
| Pine locale, midpoint primario e spread fisso 0,60 USD | 128.942,44 USD | 126.917,07 USD | +2.025,37 USD |
| Modello della tabella su secondo archivio e spread fisso 0,60 USD | 128.955,42 USD | 127.154,75 USD | +1.800,67 USD |

I prezzi OANDA mostrati da TradingView e le barre messe a disposizione dal piano possono cambiare il confronto. Nel 2017–2021 il backtest originale con un nuovo conto aveva lasciato le medie 4.189 USD dietro il PAC. Dal 2022 al 13 novembre 2026, ripartendo da zero, la differenza era di +3.686 USD. Le medie 20/100 erano il miglior saldo osservato a posteriori nel decennio fra le 26 regole principali. Il rendimento depurato dai versamenti sul conto originale era 11,28% annuo, contro 13,05% del PAC.

La prima versione, conservata nello ZIP della verifica originaria, lasciava la media lenta vuota sul grafico TradingView che caricava 64 sedute. La versione corrente corregge l’inizializzazione su storico corto. Nel test locale della versione corretta su 4.951 barre M15 dal 1º settembre al 13 novembre 2026, con le 5.000 barre orarie di inizializzazione, compare il SELL del 5 ottobre alle 16:00 di Londra. Il BUY del 27 agosto precede il grafico. L’allineamento alla posizione aperta genera zero alert BUY. Il grafico allegato allo ZIP è una ricostruzione dai dati di mercato.

Ho inoltre eseguito il sorgente integrale su tutte le 247.178 candele del campione con storico di inizializzazione usando il bid come prezzo del grafico. I 26 segnali, i relativi alert e i 13 trade coincidono anche in questa esecuzione.

## I 13 ingressi e le 13 uscite verificati

Date locali di Londra. Tutte le decisioni si sono formate alle 16:00 locali. Nei file di verifica sono presenti anche timestamp e prezzi di esecuzione.

| BUY | SELL |
|---|---|
| 16/02/2017 | 06/07/2017 |
| 10/08/2017 | 13/11/2017 |
| 12/01/2018 | 10/05/2018 |
| 02/11/2018 | 24/04/2019 |
| 11/06/2019 | 21/11/2019 |
| 07/01/2020 | 11/11/2020 |
| 14/05/2021 | 13/07/2021 |
| 16/07/2021 | 09/08/2021 |
| 08/11/2021 | 16/12/2021 |
| 31/12/2021 | 17/05/2022 |
| 24/11/2022 | 30/06/2023 |
| 01/11/2023 | 13/04/2026 |
| 27/08/2026 | 05/10/2026 |

Sul secondo archivio, le successive nove decisioni dal 16 al 26 novembre non hanno generato nuovi segnali. L’ultima candela M5 di quel file chiude il 27 novembre alle 08:45 UTC, prima della decisione londinese del 27. [Archivio pubblico utilizzato per il controllo](https://huggingface.co/datasets/bunqi/OANDA_XAUUSD_Gold/tree/71613e4b14b01dc7827151571ad12e606be11c80/5)

[Grafico con BUY e SELL](../risultati/ricerche-precedenti/medie-20-100/README.md) · [Registri, sorgente e prova riproducibile](../risultati/ricerche-precedenti/medie-20-100/README.md)
