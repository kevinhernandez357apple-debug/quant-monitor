# Come verificare i dati di MULTI-03

Il taglio delle osservazioni è il 27 novembre 2026 incluso. Le date indicano prima e ultima osservazione utilizzabile, il warm-up di ciascuna regola sposta il primo ordine. L'analisi usa dati storici ricostruiti alla data dello scaricamento. Precedenti revisioni commerciali e latenza storica del singolo dato rimangono possibili. Identificativi, copertura e impronte delle nove serie sono nel [manifesto primario](fonti.json).

| Strumento in USD | Prima osservazione primaria | Cosa misura | Controllo distinto |
|---|---|---|---|
| BTC | 18-07-2010 | Coin Metrics PriceUSD, fixing composito | Scambi BTC/USD Bitstamp dal 18-08-2011 e Kraken dal 06-10-2013 |
| ETH | 08-08-2015 | Coin Metrics PriceUSD | Kraken dal 07-08-2015, Bitstamp dal 16-08-2017 |
| VT | 26-06-2008 | ETFIQ, indice di rendimento con distribuzioni | Yahoo Finance, barre di mercato e dividendi |
| SPY | 29-01-1993 | ETFIQ, stesso metodo | Yahoo Finance, barre di mercato e dividendi |
| QQQ | 10-03-1999 | ETFIQ, stesso metodo | Yahoo Finance e NAV/distribuzioni dell'emittente Invesco |
| Xetra-Gold | 13-11-2009 | Chiusura EUR di 4GLD.DE × USD/EUR BCE. Dal 27-11-2020 serie dell'emittente congelata | Sovrapposizione di 1.524 sedute, differenza mediana 0,83 pb e massima 339,08 pb |
| EUR posseduti | 04-01-1999 | USD per EUR, BCE | Federal Reserve dal 04-01-1999, bid/ask OTC HistData |
| GBP possedute | 04-01-1999 | USD per EUR diviso GBP per EUR, BCE | Federal Reserve dal 04-01-1971, bid/ask OTC HistData |
| JPY posseduti | 04-01-1999 | USD per EUR diviso JPY per EUR, BCE | Federal Reserve dal 04-01-1971, bid/ask OTC HistData |

### Crypto e capacità di esecuzione

Coin Metrics assegna a ogni giorno UTC la valutazione di chiusura alle 00:00 del successivo. Una candela Bitstamp o Kraken porta la data UTC del suo inizio e registra l'ultimo scambio del giorno. Le chiusure dello stesso giorno sono quindi confrontabili. Il fixing richiede tempo di pubblicazione e l'open immediatamente successivo può già essere trascorso. Il feed composito può includere scambi delle due sedi. Il confronto diretto Bitstamp–Kraken usa libri ordini distinti. Le barre delle sedi includono soltanto giorni con volume positivo. Mancano profondità storica, commissioni per conto e garanzie di esecuzione sull'ultimo prezzo. [Definizione PriceUSD](https://coverage.coinmetrics.io/asset-metrics/PriceUSD) · [Metodologia](https://github.com/coinmetrics/docs-website/blob/master/market-data/methodologies/coin-metrics-prices-methodology.md) · [API Bitstamp](https://www.bitstamp.net/api/) · [Archivio OHLCVT Kraken](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data).

I primi prezzi BTC hanno capacità particolarmente limitata. Su Bitstamp tutti i 106 giorni positivi del 2011 avevano un controvalore giornaliero massimo inferiore a 10.000 USD. Lo stesso vale per 200 giorni del 2012. Il 24-04-2012 è la prima data sulla quale il volume giornaliero per il massimo permette *in teoria* di raggiungere 10.000 USD. Il volume totale giornaliero appartiene all'insieme degli operatori e sovrastima la quantità comprabile da un nuovo investitore all'ingresso. Prima del 18-08-2011 il confronto con queste sedi è indisponibile. I rendimenti massimi di quel tratto sono ipotesi di divisibilità e capienza. [Capienza per anno, SHA e raccordi](fonti-venue.json).

Le altezze BTC 210.000, 420.000, 630.000, 840.000 sono state verificate su due servizi e con doppio SHA-256 dell'intestazione di ogni blocco. Le date UTC sono 28-11-2012, 09-07-2016, 11-05-2020 e 20-04-2024. La serie 2015 attraversa tre eventi e contiene due intervalli completi fra eventi. L'estensione ne contiene tre. Il periodo iniziato nel 2024 è parziale. Per ETH il fork DAO del 20-07-2016 e il Merge del 15-09-2022 delimitano le fasi descrittive. [Intestazioni BTC verificabili](fonti-halving.json) · [Cronologia di Ethereum](https://ethereum.org/ethereum-forks/).

### ETF e oro

Per VT, SPY e QQQ il controllo conserva la data locale di New York, OHLC, quantità di eventi societari e distribuzioni ex-date. Un indice di rendimento reinveste la distribuzione alla chiusura ex-date e trascura la distanza dal pagamento in contanti. I file YAHOO_QUOTES sono prezzi rettificati per split. YAHOO_AS_TRADED ricostruisce il prezzo per azione dell'epoca annullando i successivi split. YAHOO_TR ricalcola l'indice con i dividendi ex-date. La somiglianza estrema fra ETFIQ (attribuzione Tiingo) e Yahoo può riflettere il medesimo mercato consolidato. Le barre indicano prezzi effettivamente battuti, senza comprovare il riempimento di un ordine dell'investitore. [ETFIQ](https://etfiq.com/methodology/) · [Definizione Yahoo](https://help.yahoo.com/kb/SLN28256.html) · [Ricevute e azioni societarie](fonti-etf.json).

Per QQQ il controllo indipendente utilizza il NAV giornaliero di Invesco e 41 distribuzioni dell'emittente. Restano 2.537 sedute dal 25-10-2016 dopo avere eliminato i valori replicati sui giorni di chiusura. Il rendimento cumulato reinvestito è 485,03%, contro 485,27% sulla serie di borsa ETFIQ alle stesse date. Il midpoint di mercato ricostruito dal premio/sconto ufficiale su 437 sedute ha uno scarto mediano di 0,83 pb dalla chiusura Yahoo. Il NAV è una valutazione di portafoglio e la quotazione mediana non contiene le due proposte con le rispettive quantità. [Dati ufficiali e definizioni](https://www.invesco.com/us/en/financial-products/etfs/invesco-qqq-trust-series-1.html) · [Confronto e URL delle tre fonti](fonti-qqq-emittente.json).

Per l'oro dieci record precedenti o sovrapposti sono esclusi quando mancano volume positivo, prezzo o cambio osservato lo stesso giorno. La prima chiusura anteriore alla serie dell'emittente è del 2009, pur essendo il prodotto partito nel 2007. Il cambio BCE precede la chiusura tedesca e produce una valorizzazione composita in USD. L'acquisto effettivo richiederebbe un prezzo in EUR e una quotazione eseguibile di conversione all'ora dell'ordine. [Emittente Xetra-Gold](https://www.xetra-gold.com/en/) · [Raccordo e scarti](fonti.json).

### Forex spot senza leva

L'unità posseduta è sempre valuta estera. Nella sensibilità Fed, USD/JPY è invertito per valutare il possesso di yen. GBP e JPY dispongono di osservazioni ufficiali dal 1971. Il cambio EUR/USD parte nel 1999. La BCE indica il cambio delle banche centrali rilevato intorno alle 14:10 CET e pubblicato generalmente dopo le 16:00. La Fed osserva il mercato a mezzogiorno a New York e oggi distribuisce la serie della settimana precedente con il rilascio H.10 del lunedì pomeriggio. La sensibilità storica impone un ritardo minimo di otto giorni di calendario alla formazione del segnale e una quotazione successiva per l'esecuzione, senza usare il fixing della settimana come informazione istantanea. Le regole precise dei singoli periodi di pubblicazione restano da ricostruire. Gli interessi USD/valuta sono ipotizzati nulli. [BCE](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) · [Fed H.10](https://www.federalreserve.gov/releases/h10/hist/) · [Serie separate](fonti-fed.json).

L'ulteriore controllo HistData usa la prima coppia simultanea bid/ask entro un minuto dalle 16:00 Europe/Berlin. La conversione inversa su USD/JPY compra yen a 1/bid e li vende a 1/ask. Sono esclusi campioni radi, ore con minuti scartati e proposte incrociate. Gli orari dipendono dalla trasformazione del fuso fisso EST dichiarato dal fornitore. Dopo poche osservazioni nel 2004 segue un vuoto pluriennale. Per i controlli con continuità utile si parte dal 25 maggio 2009 su USD/JPY. Il feed OTC è indicativo, senza profondità, e usa un orario differente dal fixing della BCE. [Specifiche HistData](https://www.histdata.com/f-a-q/) · [Copertura per coppia e per anno](fonti-fx-quotazioni.json).

### Diritti e riproduzione

I dati dell'archivio Community di Coin Metrics riportano CC BY-NC 4.0. Per ETFIQ la licenza distingue i calcoli propri dai campi attribuiti a terzi. La BCE indica le proprie condizioni di riuso e attribuzione. Bitstamp prevede accordi per gli impieghi commerciali dei dati di mercato. I prezzi a licenza o titolarità incerta rimangono negli archivi locali del progetto. Il repository riporta URL, impronte, conteggi ed esiti aggregati. [Coin Metrics](https://github.com/coinmetrics/data) · [ETFIQ](https://etfiq.com/license/) · [BCE](https://www.ecb.europa.eu/services/using-our-site/disclaimer/html/index.en.html) · [Bitstamp](https://www.bitstamp.net/api/) · [Yahoo](https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html).

Nel checkout locale che conserva il precedente snapshot MULTI-01, le barre Kraken e gli archivi H1 privati, questi comandi ricostruiscono gli input della matrice.

```sh
python3 -m lean.multi03.sources
python3 -m lean.multi03.sources_venues
python3 -m lean.multi03.sources_checks
python3 -m lean.multi03.sources_fx_quotes
python3 -m lean.multi03.sources_issuer
python3 -m lean.multi03.sources_verify
```

Le istruzioni originali per gli archivi sono in [provenienza MULTI-01](../MULTI-01/data-manifest.json), [pipeline Forex](../../lean/forex/Dati.md) e [archivi Kraken](fonti-venue.json). Le serie si trovano in `~/.local/share/quant-monitor/multi03/data` e `venues` sotto la stessa directory padre. I prezzi giornalieri presentano i campi date, open, high, low, close. I fixing sono close-only. Le osservazioni FX bid/ask e i volumi crypto hanno ciascuno un file proprio. I 47 download nuovi sono congelati con URL, data e SHA-256. La verifica rilegge 33 serie elaborate, i file accessori, gli input precedenti e confronta i rendimenti sulle date osservate in comune. Correlazioni vicine a uno possono dipendere da una fonte ultima condivisa. [Verifica di integrità, confronti e ricevute](fonti-verifica.json).
