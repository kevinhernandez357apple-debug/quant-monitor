# Verifica indipendente del replay Annaly

Un secondo simulatore ha riletto direttamente i CSV compressi Exness e ha riprodotto l’orario e il prezzo di tutti e sei gli ingressi campionati, insieme alle undici uscite totali per scenario. La replica usa la sequenza originale dei tick, inclusi quelli con lo stesso millisecondo. Il controllo comprende costi base e avversi. I primi due ticket utilizzabili di ciascun mese UTC sono stati scelti per data di pubblicazione prima di consultare gli esiti. [Criterio registrato](prereg.json) · [Risultati del confronto](verification.json)

Nelle sei finestre i 6.945.573 record controllati, contando più volte le finestre sovrapposte, coincidono con la conversione binaria del motore per timestamp, bid e ask. Entrambi i metodi classificano come non verificabili le sei dichiarazioni associate. Il campione verifica l’esecuzione del software su un singolo feed. Per stabilire se il trader abbia eseguito le operazioni occorrerebbero ricevute o estratti del broker.

## Seconda fonte sulle 14 dichiarazioni contraddette

Per **11 delle 14** affermazioni contraddette da Exness, almeno un controllo su un'altra fonte di quotazioni conferma che l’escursione favorevole era insufficiente. Per tre affermazioni i controlli aggiuntivi restano inconcludenti. Il denominatore comprende soltanto i casi già contraddetti nella simulazione principale. [Riscontri e impronte delle fonti](venue-check.json)

| Controllo sulla seconda fonte | Contraddizioni confermate | Limite |
|---|---:|---|
| HistData al singolo tick | 2 di 14 | L’intera ora è esclusa in presenza di tick fuori sequenza o prezzi incrociati. Serve anche un allineamento orario distinguibile dai lag alternativi. |
| HistData, estremo più favorevole dei minuti completi | 10 di 14 | Per quattro finestre fallisce il controllo orario o quello sulla qualità delle quotazioni. |
| Mirror storico Dukascopy, estremo più favorevole dei minuti completi | 8 di 14 | Per sei finestre il mirror non contiene tutti i minuti necessari. Cinque riguardano novembre, oltre la copertura della revisione fissata. |

Il limite per un acquisto parte dal minimo della zona pubblicata e arriva al più alto bid dell’intervallo. Per una vendita usa il massimo della zona e il più basso ask. Entrambi includono l’intero minuto iniziale e finale, anche se il messaggio cade a metà minuto, e consentono un millesimo di dollaro per l’arrotondamento. Se l’obiettivo resta fuori portata anche con questi vantaggi, i prezzi contraddicono il numero dichiarato. L’uso degli estremi permette di includere minuti in cui due righe HistData differiscono nell’ordine per meno di un secondo. I controlli richiedono minuti completi, prezzi validi e un orologio verificato.

Il riscontro sull’orologio confronta le variazioni al minuto HistData ed Exness, usando la convenzione stagionale già verificata nel progetto e confrontandola con scostamenti di un’ora in entrambi i versi. Diciotto delle 22 ore richieste superano la soglia registrata. Sui 720 minuti presenti sia in HistData sia nel mirror Dukascopy, 707 coincidono su tutti gli otto prezzi OHLC bid/ask. Questa sovrapposizione limita l’indipendenza fra i due controlli aggiuntivi. La fonte diretta Dukascopy per i tick orari ha risposto con HTTP 429 al primo archivio richiesto. L’attribuzione a Dukascopy per il periodo esaminato si basa quindi sul mirror M1 a revisione fissata. [Verifica precedente degli orologi](../../GOLD-OROLOGI-02/README.md) · [Disegno originario](duka-design.json) · [Regole sulle fonti disponibili](venue-fallback-design.json) · [Controllo supplementare HistData](histdata-bound-design.json) · [Mirror del fornitore a revisione fissata](https://github.com/kevingtlin/Market-Data-Lab/tree/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7)

## Effetto dell’arrotondamento

Il conto sperimentale può negoziare solo once intere. Il modello primario assegna l’eventuale resto alla terza tranche. Nello scenario di sensibilità si assegna la prima oncia residua al TP1 e la seconda al TP2. Con le medesime regole di rischio, un diverso saldo intermedio può cambiare anche la quantità acquistata nei ticket successivi. L’alternativa è stata definita dopo il primo replay. [Regola registrata prima del ricalcolo](tranche-design.json) · [Metriche complete](accounts.json)

| Costi | Apporto mensile | Capitale versato | Replica primaria | Tranche bilanciate | PF bilanciato | DD bilanciato |
|---|---:|---:|---:|---:|---:|---:|
| Base | 0 USD | 10.000 USD | 9.189,34 USD | 9.414,97 USD | 0,786 | 9,16% |
| Base | 500 USD | 11.000 USD | 10.120,67 USD | 10.400,02 USD | 0,789 | 8,69% |
| Avversi | 0 USD | 10.000 USD | 8.905,28 USD | 9.311,23 USD | 0,753 | 8,92% |
| Avversi | 500 USD | 11.000 USD | 9.870,39 USD | 10.183,29 USD | 0,722 | 9,44% |

La replica contabile usa tutti i percorsi della campagna deduplicata. Riproduce per i quattro conti il saldo finale, le aperture e chiusure, le esclusioni per rischio, il win rate, il profit factor, il drawdown campionato al minuto, il TWR, le commissioni e il finanziamento. Nel conto primario base senza versamenti, 85 delle 148 posizioni hanno una quantità indivisibile per tre. In 17 casi la quantità è inferiore a tre once. Entrambe le convenzioni finiscono sotto il capitale versato in tutti e quattro i confronti.

Il PAC oro con lotti interi si chiude a 8.218,52 USD senza apporti e a 9.218,52 USD con apporti nello scenario base. Con i costi avversi i saldi sono 8.159,82 e 9.159,82 USD. La seconda contabilità riproduce tutti e quattro i valori.

## Ripetizione del controllo

I test sintetici si possono eseguire dalla radice del repository. Le repliche storiche richiedono gli archivi Exness e il registro privato della campagna sul computer di ricerca.

```sh
python3 -m unittest discover -s tests -p test_annaly_replay.py
python3 -m lean.annaly.qa_replay risultati/TELEGRAM-ANNALY-01
python3 -m lean.annaly.qa_accounts risultati/TELEGRAM-ANNALY-01
python3 -m lean.annaly.qa_venues risultati/TELEGRAM-ANNALY-01
```

Le regressioni controllano i due lati della quotazione, i limiti temporali, l’ordinamento di tick con timestamp uguali, le lacune prima e dopo l’ingresso, gli aggiornamenti, le dichiarazioni sui pips, le uscite parziali e la contabilità del rischio e dei costi. [Casi sintetici](../../../tests/test_annaly_replay.py)
