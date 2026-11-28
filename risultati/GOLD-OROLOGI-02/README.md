# Orologi dell’oro e conseguenze sui backtest

Astra Pro, nel biennio 2023–2024 i timestamp testuali XAU/USD di HistData seguono **UTC−5 in inverno e UTC−4 durante l’ora legale europea**. La normalizzazione del progetto ha aggiunto cinque ore durante tutto l’anno, in accordo con la convenzione pubblicata da HistData. Questa differenza spiega perché in estate le H1 del progetto risultano avanti di un’ora. La convenzione di New York fallisce proprio nelle settimane in cui Stati Uniti ed Europa cambiano orario in date diverse. [FAQ di HistData](https://www.histdata.com/f-a-q/) · [Convertitore esaminato](../../lean/forex/fxdata.py) · [Preregistrazione](prereg.json)

## Riscontro dai millisecondi ai giorni di transizione

Nei quattro campioni di gennaio e luglio 2023–2024, **47.892 tick originali Dukascopy su 47.892** ricompaiono nei CSV HistData con gli stessi millisecondi nell’ora e gli stessi bid e ask, incluse eventuali ripetizioni. I tick delle 12 UTC sono scritti alle 07 nei due gennaio e alle 08 nei due luglio. Tutte le sette ore testuali non vuote esaminate nelle due ipotesi riproducono conteggio, primo e ultimo tick della H1 congelata. L’ora alternativa del 12 luglio 2023 è vuota. La corrispondenza riguarda la provenienza delle quattro ore campionate. Exness fornisce il riscontro su un diverso listino indicativo. [Conteggi per campione e hash degli ZIP originali](raw.json) · [Provenienza delle quattro ore Dukascopy](../GOLD-331/orologi/README.md) · [Archivio ufficiale di Exness](https://www.exness.com/tick-history/)

Sullo stesso insieme di **10.131 ore** per tutti e tre gli scostamenti temporali, il prezzo di apertura e la correlazione dei movimenti orari identificano uno scostamento in **516 giorni**. Dukascopy ed Exness concordano in tutti e 516. Per 212 giorni lo scostamento è zero e per 304 giorni è −1 ora. Applicare UTC−5 fisso classifica erroneamente 304 giorni. Il calendario statunitense sbaglia 34 giorni, quello europeo zero. Gli altri 215 giorni comprendono 209 sabati o domeniche e sei feriali con quotazioni insufficienti al confronto. [Classificazioni, motivi di esclusione e otto finestre USA/Europa](transizioni.json) · [Tutte le misure giornaliere, JSON compresso](giorni.json.gz) · [Regole USA](https://www.nist.gov/pml/time-and-frequency-division/popular-links/daylight-saving-time-dst) · [Regole britanniche](https://www.gov.uk/when-do-the-clocks-change)

| Cambio europeo | Ultima H1 classificabile prima del cambio | Prima H1 classificabile dopo il cambio | Scostamento verso UTC |
|---|---|---|---|
| 26 marzo 2023 | 24 marzo, 19 | 26 marzo, 23 | 0 → −1 h |
| 29 ottobre 2023 | 27 ottobre, 19 | 29 ottobre, 23 | −1 → 0 h |
| 31 marzo 2024 | 28 marzo, 19 | 31 marzo, 23 | 0 → −1 h |
| 27 ottobre 2024 | 25 ottobre, 19 | 27 ottobre, 23 | −1 → 0 h |

Le ore nella tabella sono le etichette UTC della griglia originale. Ogni estremo è la prima o l’ultima H1 per cui entrambi i riferimenti votano lo stesso lag sull’apertura e dispongono dei tre confronti. Le chiusure di mercato limitano l’identificazione dell’istante preciso al loro intervallo. La scelta europea riguarda il calendario stagionale della correzione, mentre i timestamp estivi del file continuano a indicare UTC−4.

## Quanto è estesa la discrepanza

Abbiamo fissato il secondo mercoledì di gennaio e luglio alle 12 UTC dal primo semestre coperto nel 2009 all’ultimo anno civile completo. In ognuna delle **14 ore dal 2019 al 2025**, tutti i 60 minuti HistData coincidono con il mirror Dukascopy su otto prezzi OHLC, quattro per lato. L’ora riportata nel CSV è 07 a gennaio e 08 a luglio. Nelle 18 ore dal 2010 al 2018 nessun minuto coincide su tutti e otto i prezzi. Il mirror inizia a gennaio 2010, lasciando fuori luglio 2009. Il portale diretto dei tick ufficiali ha restituito HTTP 429 per i tentativi su campioni aggiuntivi e rinvia a un servizio AWS con addebito al richiedente. Le **quattro ore** con i BI5 già conservati costituiscono la prova indipendente al singolo tick. Le altre 29 ore restano senza quel riscontro. [Disegno al tick](prereg-estensione.json) · [Controllo sui minuti](prereg-estensione-minuti.json) · [Tutti i campioni e le impronte dei CSV](estensione.json) · [Specifiche ufficiali del canale di esportazione](https://wiki.dukascopy.com/en/development/data-export/)

L’assenza di prezzi identici prima del 2019 ha motivato una seconda prova sul movimento relativo del prezzo. Abbiamo registrato i criteri prima di calcolare i lag orari di tutti i mesi campionati. Le **14.852 ore comuni** dei 32 mesi disponibili rendono classificabili **693 giorni**. In ciascuno dei 16 gennaio la griglia storica è allineata. In ciascuno dei 16 luglio è avanti di un’ora. Tutti e 693 i giorni classificati concordano con il proprio mese. Questa estensione riguarda i mesi di gennaio e luglio. Per stabilire le date dei cambi negli anni anteriori occorre esaminarne le settimane di transizione. [Disegno del riscontro esplorativo](prereg-estensione-oraria.json) · [Tutti i mesi](estensione-ore.json) · [Dettaglio giornaliero compresso](estensione-ore-giorni.json.gz)

## Effetto sul capitale

I conti ripartono con 10.000 USD il 1° gennaio 2023 e terminano il 31 dicembre 2024. Il motore del rispettivo job ricostruisce segnali, prezzi eseguibili, addebiti di finanziamento e PAC sulla stessa griglia. Lo spostamento europeo interessa **6.403 barre** e conserva quotazioni, millisecondi relativi, posizioni dei tick nella barra e lacune. La tabella riporta il saldo attivo meno il PAC oro per i costi base e 500 USD mensili.

| Strategia | UTC−5 fisso, USD | Cambio USA, USD | Cambio europeo, USD | Eccesso TWR 2023 con cambio europeo | Eccesso TWR 2024 con cambio europeo |
|---|---:|---:|---:|---:|---:|
| G114-04-LF | +316,96 | −129,51 | **−125,72** | +2,05 pp | −2,27 pp |
| G124-01-LF | −6.306,14 | −6.072,89 | −6.022,68 | −8,11 pp | −26,00 pp |
| G124-02-LS | −6.478,68 | −6.005,41 | −5.901,71 | −3,12 pp | −28,78 pp |
| G124-03-LF | −6.133,82 | −5.758,60 | −5.836,35 | −8,15 pp | −25,14 pp |
| G124-04-LS | −6.417,10 | −5.478,36 | −5.434,22 | −4,67 pp | −25,36 pp |

Il PAC base con versamenti passa da **26.015,90 a 26.017,58 USD**. Per G114 le opportunità passano da 419 a 408, le esecuzioni da 15 a 12 e il finanziamento da 1.551,00 a 1.540,39 USD. In tutte le 30 combinazioni del caso fisso i risultati e le impronte delle operazioni riproducono il percorso originale. I 90 replay delle tre convenzioni hanno scarto massimo di riconciliazione di 0,000000000044 USD. [Tutti i saldi, annualità, costi e impronte](replay.json) · [Disegno dei tre replay](prereg-replay.json) · [Checkpoint GOLD-331 conservato](../GOLD-331/feed/confronti.json)

## Riproduzione

Dal solo repository pubblico è possibile verificare conteggi, classificazioni giornaliere, saldi delle tre simulazioni e impronte del codice con `python3 risultati/GOLD-OROLOGI-02/verifica.py`. Una seconda esecuzione in directory vuota dal clone ha riprodotto tutti e sette gli artefatti derivati byte per byte. Cinque test separati verificano il verso della conversione, l’ora ambigua, i millisecondi, i pareggi nei confronti e la riduzione separata del bid e dell’ask. [Verificatore offline](verifica.py) · [Impronte della seconda esecuzione](replica.json)

Dalla radice del clone, con i dati privati GOLD e gli archivi acquisiti sul Debian, copiare i documenti di preregistrazione in una nuova cartella e passarla come destinazione. I JSON contengono le impronte dei protocolli e del codice. La prima verifica rilegge gli archivi raw e rifiuta conversioni stagionali ambigue o non invertibili sulle barre osservate. Il campione attraverso gli anni usa i CSV M1 alla revisione fissata. Il verificatore confronta ogni blob con l’indice Git di quella revisione.

```sh
out=$(mktemp -d)
cp risultati/GOLD-OROLOGI-02/prereg*.json "$out/"
OPENBLAS_NUM_THREADS=1 python3 -m lean.gold.clock_transitions "$out" --prior risultati/GOLD-331
OPENBLAS_NUM_THREADS=1 python3 -m lean.gold.clock_history "$out"
OPENBLAS_NUM_THREADS=1 python3 -m lean.gold.clock_history_hours "$out"
python3 -m unittest tests.test_gold_clock_transitions -q
```

Il timestamp di presa in carico e gli SHA possono essere verificati nel repository. Le condizioni di licenza delle fonti limitano il pacchetto pubblico ai risultati derivati. La prova non attesta il fuso di ogni strumento HistData né la storia delle operazioni interne del fornitore.
