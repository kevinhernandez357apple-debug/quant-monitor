# Quotazioni FX della campagna FX-01

La simulazione usa EUR/USD, GBP/USD e USD/JPY spot OTC di HistData. Il sito rende disponibili gratuitamente gli archivi Generic ASCII per il backtest. Questi tick contengono prezzi indicativi bid e ask della stessa osservazione. Gli estremi di un lato non sono necessariamente simultanei agli estremi dell’altro. Il fornitore non certifica i prezzi né rende disponibile la profondità eseguibile. I file con le quotazioni restano nella directory privata di Quant Monitor. [Guida, formati e condizioni dichiarate da HistData](https://www.histdata.com/f-a-q/)

Il congelamento al 28 novembre 2026 alle 00 UTC comprende tutti i **957 archivi mensili** da maggio 2000 a novembre 2026, per 6.203.850.678 byte compressi. Contengono 1.099.138.846 tick complessivi. L’ultima ora osservata su ogni coppia inizia il **13 novembre 2026 alle 21 UTC**. Gli orari del CSV sono in UTC−5 fisso, anche in estate. Le candele distribuite alla simulazione iniziano a ore intere UTC. Una barra diventa disponibile per i segnali al termine dell’ora. Per un ordine all’apertura, il file conserva il timestamp effettivo della prima quotazione.

L'aggregazione mantiene l'ordine di arrivo per timestamp identici e riordina le brevi inversioni. Come nel parser M1 del progetto, un'inversione superiore a un secondo oppure un prezzo non positivo, non finito o con ask inferiore al bid invalida il minuto coinvolto. Il manifest registra le esclusioni. Nelle ore prive di un minuto ammissibile non viene emessa alcuna barra. I duplicati adiacenti sono conteggiati e non alterano l'OHLC. Sono presenti contatori dei minuti rappresentati e dell'eventuale primo tick tardivo. Nessun prezzo mancante viene ricostruito. [Manifest privato degli archivi e delle lacune](../../risultati/FX-01/provenienza/fx-h1/fx-manifest.json)

## Inizio utilizzabile e lacune

La regola registrata prima dei risultati prende il primo di sei mesi consecutivi in cui, su ognuna delle tre coppie, almeno il 90% delle ore regolari è presente, almeno il 90% delle aperture osservate in sessione ha spread positivo e almeno il 99% dei tick ha prezzi validi. Le ore regolari vanno dalla domenica alle 17 al venerdì alle 17 di New York e comprendono nelle attese le festività. Il conteggio delle ore usa i mesi UTC. Il conteggio dei tick utilizza il mese dichiarato nel file sorgente in UTC−5.

La finestra comune affidabile comincia il **1° giugno 2009**. Tra gennaio 2008 e aprile 2009 ogni tick delle tre coppie presentava un ask inferiore al bid secondo lo schema ufficiale di HistData. A maggio 2009 la copertura oraria regolare era soltanto del 24%. Da giugno a novembre 2009 la copertura è 99,0–99,8% e tutti i tick passano il controllo sui prezzi. Le osservazioni isolate prima della finestra comune restano nell’archivio per audit. [Controlli per mese e anno](../../risultati/FX-01/provenienza/fx-h1/quality-monthly.json)

| Coppia | Barre dal giugno 2009 | Aperture a spread zero | Minuti esclusi per inversioni oltre 1 s | Uscite delle 16 UTC senza barra, febbraio–luglio 2023 |
|---|---:|---:|---:|---:|
| EUR/USD | 107.828 | 0 | 360 | 53 su 124 sedute VT |
| GBP/USD | 107.801 | 0 | 420 | 56 su 124 |
| USD/JPY | 107.813 | 0 | 420 | 57 su 124 |

Da febbraio a luglio 2023 la copertura mensile scende sotto la soglia iniziale, fino al 67,3% per GBP/USD in aprile. In tutte le 124 sedute VT del semestre sono presenti le cinque barre con apertura tra le 04 e le 08 UTC per ogni coppia. Molte uscite programmate alle 16 UTC devono invece attendere la successiva quotazione. Novembre 2026 è pubblicato solo fino al giorno 13. La ricerca conserva le lacune successive all'inizio affidabile e considera i ritardi nel confronto.

## Riproduzione

Dalla directory del progetto sono sufficienti la venv esistente, un compilatore C++17 e i seguenti comandi. Il primo riusa i download conservati, compila in locale il riduttore dei tick ed esige una directory di destinazione nuova o vuota. Se mancano gli archivi si può aggiungere `--download`. Il manifest registra per ogni ZIP l'URL pubblico, SHA-256 dello ZIP e del CSV originario e le statistiche di qualità.

```bash
FX_ROOT="$HOME/.local/share/quant-monitor/forex"
.venv/bin/python -m lean.forex.fxdata --first 2000-05 --last 2026-11 \
  --as-of 2026-11-28T00:00:00Z --output "$FX_ROOT/fx-h1-replica" --workers 4
.venv/bin/python -m lean.forex.fxquality "$FX_ROOT/fx-h1-replica"
.venv/bin/python -m lean.forex.verify_fxdata "$FX_ROOT/fx-h1-replica" \
  --month 2010-01 --as-of 2026-11-28T00:00:00Z
```

Il controllo indipendente su gennaio 2010 passa per il riduttore Decimal dei tick a M1 già esistente in Quant Monitor. Aggregando quei minuti separatamente sono stati verificati 11.712 prezzi OHLC su entrambi i lati di 1.464 barre, ricavate da 993.045 tick reali. I due percorsi danno gli stessi prezzi. La suite include controlli sul cambio d'ora statunitense, sull'ordine dei tick con timestamp identico, sui prezzi incrociati e sulle inversioni. [Esito del confronto indipendente](../../risultati/FX-01/provenienza/verify-2010-01.json)

QuantConnect descrive i propri dati FOREX cloud come quotazioni OANDA con partenze diverse da gennaio 2007, in UTC. Il cloud pubblicizza accesso gratuito al dataset per backtest; il download in blocco è un prodotto separato. La presente campagna usa i file HistData in locale e non presume una copertura OANDA per singola coppia. Le date OANDA effettive richiedono un'interrogazione del feed interessato. [Dataset FOREX QuantConnect](https://www.quantconnect.com/docs/v2/writing-algorithms/datasets/quantconnect/forex-data) · [Disponibilità cloud](https://www.quantconnect.com/data/quantconnect-forex) · [Download in blocco](https://www.quantconnect.com/docs/v2/lean-cli/datasets/quantconnect/forex)
