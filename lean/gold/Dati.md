# XAU/USD · quotazioni e contratto per GOLD-01

I 213 archivi Generic ASCII pubblicati da HistData da marzo 2009 a novembre 2026 contengono **603.345.926 tick** XAU/USD. La griglia H1 privata contiene **103.932 barre** dal 15 marzo 2009 alle 22 UTC fino al 13 novembre 2026 alle 22 UTC (estremo finale escluso). La griglia M15 separata contiene **412.245 barre**. Il termine comune di raccolta è il 28 novembre 2026 alle 00 UTC. Nel file di novembre il fornitore si ferma due settimane prima di tale data. Lo strumento osservato è oro spot OTC indicativo, espresso in USD per oncia troy. [Catalogo del fornitore](https://www.histdata.com/download-free-forex-historical-data/?/ascii/tick-data-quotes/xauusd) · [Formato e disponibilità delle quotazioni](https://www.histdata.com/f-a-q/)

## Orologi, copertura e qualità

Gli archivi usano UTC−5 fisso durante tutto l’anno. I file normalizzati riportano l’inizio della barra UTC. Il bid e l’ask di apertura provengono dallo stesso primo tick, quelli di chiusura dallo stesso ultimo tick. Per ciascun lato si calcolano massimo e minimo sulle sue quotazioni. Gli estremi dei lati possono avvenire in istanti diversi. Il file contiene gli orari reali dei tick per non anticipare un fill in un’ora che ha iniziato a quotare in ritardo. L’OHLC completo è disponibile a fine intervallo. H4 e D1 del modello usano aggregazioni degli H1. M15 è disponibile per verifiche più fini. La sequenza fra stop e target dentro la medesima barra richiederebbe il replay dei tick conservati.

Il filtro condiviso con la pipeline HistData esistente conserva l’ordine di arrivo fra tick con lo stesso timestamp, riordina inversioni fino a un secondo ed esclude un minuto con prezzo non valido, lati incrociati o ritorno indietro superiore a un secondo. Le barre prive di quotazioni utilizzabili rimangono assenti. I prezzi estremi ammessi non vengono smussati. L’ultimo frammento del mese parziale viene escluso se il tick finale precede il minuto 59. Nel caso effettivo l’ultimo tick è delle 21:59:59 UTC del 13 novembre. I file contengono numero di tick e numero di minuti rappresentati; tali conteggi misurano attività di quotazione, non volume scambiato o liquidità disponibile.

Fino a maggio 2009 il campo ask è spesso inferiore al bid. La copertura nominale in marzo, aprile e maggio è rispettivamente 1,2%, 3,0% e 24,2%. Delle 103.932 barre, 143 precedono l’avvio ammissibile del 1º giugno 2009. Da giugno a novembre 2009 la copertura mensile è compresa fra 98,8% e 99,4%. Il warm-up della campagna usa le prime 252 sedute feriali disponibili da tale avvio. L’archivio esteso resta consultabile per audit.

| Periodo | Ore osservate | Frazione delle ore nominali con una quotazione |
|---|---:|---:|
| 2010 | 6.162 | 98,6% |
| 2011 | 6.155 | 98,8% |
| 2012 | 6.124 | 98,2% |
| 2013 | 6.106 | 97,9% |
| 2014 | 6.019 | 96,8% |
| 2015 | 5.940 | 96,1% |
| 2016 | 5.923 | 95,9% |
| 2017 | 5.944 | 96,3% |
| 2018 | 6.035 | 97,2% |
| 2019 | 5.898 | 95,8% |
| 2020 | 5.906 | 95,6% |
| 2021 | 5.890 | 95,6% |
| 2022 | 5.913 | 96,4% |
| 2023 | 5.152 | 84,2% |
| 2024 | 5.932 | 96,0% |
| 2025 | 5.904 | 95,9% |
| 2026 fino al 13 novembre | 5.159 | 96,1% |

Il numeratore della frazione è il numero di ore osservate che intersecano la sessione indicativa metalli OANDA Global Markets. Il denominatore è il numero delle stesse ore nominali fino all’ultima barra del periodo, con le festività comprese. La seconda colonna comprende anche quotazioni osservate fuori dal calendario teorico. Le regole correnti del broker indicano domenica–venerdì dalle 18:05 alle 16:59 di New York. Questo confronto di qualità applica un solo orario di riferimento a tutti gli anni. Il backtest esegue sulla disponibilità effettiva dei prezzi. Nel marzo–luglio 2023 la copertura scende al 66,2–71,6% per mese. Il 2023 resta un anno richiesto, con un limite sostanziale soprattutto per le strategie intraday. [Orari dei metalli OANDA BVI](https://www.oanda.com/bvi-en/cfds/hours-of-operation/)

## Strumento, costi e trasferibilità

Il motore usa una specifica CFD OANDA XAUUSD dal database simboli LEAN installato. La riga `oanda,XAUUSD,cfd,Gold,USD,1,0.001,1` indica valuta USD, moltiplicatore 1, incremento minimo prezzo 0,001 USD e lotto LEAN di un’unità. Nella simulazione un’unità corrisponde a un’oncia troy. Il lotto standard MetaTrader indicato da OANDA BVI corrisponde a 100 once; la quantità dipende dalla piattaforma. La serie HistData non identifica la controparte di un interesse overnight o la profondità disponibile per un ordine. Le quotazioni e i parametri LEAN servono a un contratto di ricerca esplicito. Il periodo generale documentato per i CFD cloud QuantConnect parte nel 2002, con date disponibili specifiche per strumento. Le misure qui riportate derivano dai file locali. [Scheda del dataset CFD QuantConnect](https://www.quantconnect.com/docs/v2/writing-algorithms/datasets/quantconnect/cfd-data)

OANDA Global Markets considera overnight le posizioni aperte alle 17 di New York. Le aliquote long e short sono distinte e incorporano rettifiche del fornitore e dell’intermediario. Il simulatore utilizza gli scenari di costo del protocollo, comuni al PAC e al conto attivo. Base, avverso e diagnostica a funding zero esprimono assunzioni separate. La serie giornaliera completa dello specifico broker fino al 2009 non è stata verificata. Il calendario dei regolamenti e delle festività e i costi del conto reale possono differire dal modello. [Regole di finanziamento OANDA BVI](https://www.oanda.com/bvi-en/cfds/financing-costs/) · [Parametri di ricerca](protocollo.json)

La distribuzione già disponibile etichettata OANDA, con OHLC a lato singolo e spread sintetico, estende lo storico delle campagne esplorative precedenti. Non consente una prova di prezzi eseguibili antecedente alla finestra bid/ask di questa campagna. I periodi 2005–2026 sono già stati osservati nel confronto oro precedente. Questo limita l’indipendenza di una futura selezione, anche quando il feed o la strategia cambiano. [Campagna PAC oro precedente](../../tradingview/StrategieControPAC.md) · [Revisione della distribuzione a lato singolo](https://huggingface.co/datasets/bunqi/OANDA_XAUUSD_Gold/tree/71613e4b14b01dc7827151571ad12e606be11c80/5)

## Riproduzione e controlli

Dalla radice del repository, il primo comando riusa gli ZIP presenti in `gold/archives` e `market-downloads`. Aggiungere `--download` per acquisire eventuali mesi mancanti. Il costruttore esige una nuova destinazione per la replica. La ricostruzione M15 usa il manifest dello snapshot originale alla sottodirectory `data` e rilegge gli ZIP dopo la verifica SHA-256. La patch di aggregazione, applicata esclusivamente su una copia temporanea del sorgente C++, mantiene il parser dei tick usato da GOLD-H1 e FX-01.

```bash
GOLD_ROOT="$HOME/.local/share/quant-monitor/gold"
nice -n 10 .venv/bin/python -m lean.gold.data --output "$GOLD_ROOT/data-replica" --workers 4
nice -n 12 python3 -m lean.gold.quarters --output "$GOLD_ROOT/data-m15-replica" --workers 2
python3 -m lean.gold.check_data "$GOLD_ROOT/data" \
  "$HOME/.local/share/quant-monitor/lean/data/cfd/oanda/hour/xauusd.zip" \
  "$HOME/.local/share/quant-monitor/lean/data-cloud-period/cfd/oanda/hour/xauusd.zip"
```

Ogni ZIP e CSV grezzo ha un hash nel manifest H1. Il controllo M15 ricompone esattamente **831.456 prezzi** su entrambi i lati di tutte le **103.932 ore**, oltre a primi e ultimi timestamp e quantità di tick. Una seconda verifica usa le barre LEAN già costruite con il parser Decimal M1 del progetto in due intervalli. **21.194 H1 coincidono** direttamente per tutte le otto colonne. Per l’ultima H1 del 13 novembre 2026, il vecchio parser scartava l’intero ultimo minuto del mese parziale, mentre il file GOLD include anche il tick delle 21:59:59. Un’aggregazione indipendente di quella stessa ora dai tick originari ha riprodotto i due esiti esatti con e senza quel minuto. [Manifest H1](../../risultati/GOLD-01/provenienza/dati-H1.json) · [Manifest M15](../../risultati/GOLD-01/provenienza/dati-M15.json) · [Confronto coi dati LEAN del progetto](../../risultati/GOLD-01/provenienza/independent-data-check.json)

## Indicatore ausiliario oro/argento

La fonte HistData XAG/USD comprende 211 mesi pubblicati, da maggio 2009 a novembre 2026, per **262.598.720 tick e 103.858 H1**. Il primo intervallo inizia il 24 maggio 2009 alle 23 UTC. L’ultimo si chiude il 13 novembre 2026 alle 22 UTC. L’argento serve soltanto a calcolare il rapporto fra due prezzi espressi in USD per oncia. Il PAC e le operazioni della strategia rimangono in oro. Gli archivi sono scaricati dal catalogo pubblico per ricerca personale locale, con copie private e hash SHA-256 per mese. [Catalogo tick XAG/USD](https://www.histdata.com/download-free-forex-historical-data/?/ascii/tick-data-quotes/xagusd) · [Formati HistData](https://www.histdata.com/f-a-q/) · [Manifest XAG/USD](../../risultati/GOLD-01/provenienza/dati-XAGUSD.json)

Nel campione completo sono disponibili **4.413 giorni feriali** con un ultimo tick di entrambi i metalli fra le 15:59 e le 16:00 UTC. Le due rilevazioni possono differire di qualche secondo. I giorni comuni sono 256–259 all’anno dal 2010 al 2022 e nel 2024–2025. Nel 2023 scendono a **171**, sotto la soglia annuale di 220 della campagna. Fra il 4 e il 23 maggio 2023 trascorrono 19 giorni di calendario tra due osservazioni utili. Queste lacune incidono direttamente sul segnale e sulla possibilità di valutarlo nell’intero anno, anche quando il PAC oro ha una quotazione. Le regole di G052 indicano un rilascio ritardato della coppia, una scadenza massima del dato e una finestra massima per le 60 osservazioni. Il simulatore considera solo le operazioni autorizzate dalle rilevazioni già disponibili. Il controllo indipendente rilegge i tick originali dell’argento e verifica gli otto prezzi H1 in quattro ore di anni diversi. [Copertura giornaliera abbinata e controllo sui tick](../../risultati/GOLD-01/provenienza/independent-silver-check.json)

Per ripetere la verifica usare `python3 -m lean.gold.check_silver`. Per ricostruire lo snapshot usare `nice -n 12 .venv/bin/python -m lean.gold.silver --root /percorso/nuovo --download` dalla radice del progetto. Il costruttore usa al massimo due worker e rende visibile il file solo al termine dei controlli.

## Controllo esterno dell’ora per XAU/USD

Su 1.697 ore comuni in gennaio e luglio 2023 e 2024, le H1 Exness si allineano con Dukascopy all’ora indicata. Le H1 HistData elaborate dal progetto coincidono temporalmente nei mesi di gennaio e riportano un’ora in più nei mesi di luglio. Quattro campioni dei tick orari originali Dukascopy riproducono tutti i 64 prezzi bid/ask controllati. Le date delle transizioni, la conversione dei timestamp HistData e gli effetti su segnali e finanziamento restano da verificare. I replay pubblicati conservano gli orologi fissati nelle rispettive preregistrazioni. [Protocollo, ore campione e limiti](../../risultati/GOLD-331/orologi/README.md)
