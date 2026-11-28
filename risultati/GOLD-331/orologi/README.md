# Quale orologio segue il riferimento Dukascopy?

**A gennaio 2023 e 2024 l’ora di HistData coincide con Dukascopy. Nei due mesi di luglio le barre di HistData portano un orario avanti di un’ora. Exness coincide con Dukascopy in tutti e quattro i mesi.** Il controllo riguarda le barre elaborate dal progetto per quei mesi. Sono stati confrontati sia il livello del prezzo sia il movimento avvenuto durante l’ora. I risultati del checkpoint GOLD-331 sono quelli dei suoi replay originali. [Protocollo mensile](prereg.json) · [Analisi principale sui due feed](../feed/README.md)

| Mese | Ore comuni | HistData, h | Errore open mediano USD/oz | Corr. rendimento orario | Exness, h | Errore open mediano USD/oz | Corr. rendimento orario |
|---|---:|---:|---:|---:|---:|---:|---:|
| Gennaio 2023 | 434 | 0 | 0,0000 | 1,000000 | 0 | 0,0315 | 0,999868 |
| Luglio 2023 | 327 | −1 | 0,0000 | 0,999998 | 0 | 0,0320 | 0,999725 |
| Gennaio 2024 | 457 | 0 | 0,0000 | 1,000000 | 0 | 0,0445 | 0,999675 |
| Luglio 2024 | 479 | −1 | 0,0000 | 1,000000 | 0 | 0,0380 | 0,999799 |

La colonna *h* indica quale ora di Dukascopy corrisponde meglio all’ora *t* della fonte. Per esempio, in luglio la barra HistData etichettata 14:00 segue il mercato osservato da Dukascopy alle 13:00. Usando le etichette originali, a luglio la correlazione HistData scende a −0,095 nel 2023 e −0,008 nel 2024, con errori mediani sull’open di 1,086 e 1,935 USD/oncia. In ciascun mese, tutte e sei le combinazioni di fonte e scostamento usano le stesse ore. Il campione in totale comprende 1.697 ore. [Tutti i risultati a −1, 0 e +1 ora e hash degli input](misure.json)

## Come è stato verificato il riferimento

Il distributore di Dukascopy documenta il download di barre M1 bid e ask a UTC+0 e l’uso di timestamp Unix in millisecondi. Il derivato locale M15 esclude i minuti con entrambi i lati interamente piatti e invariati. Per ogni ora si usa il midpoint della prima apertura e dell’ultima chiusura disponibile. Le ore assenti restano fuori dal confronto. Le differenze sui prezzi sono assolute, la correlazione di Pearson usa i logaritmi dei rapporti close/open. [Documentazione della revisione utilizzata](https://github.com/kevingtlin/Market-Data-Lab/blob/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7/XAUUSD_DUKASCOPY_M1_BID_ASK_README.md)

Prima di interrogare Dukascopy sono state fissate le ore 12:00–12:59 UTC del secondo mercoledì dei quattro mesi. Per ogni file BI5 il timestamp del tick è stato ricostruito dall’offset in millisecondi dentro l’ora richiesta. Ogni confronto usa il primo e l’ultimo tick di ciascun quarto d’ora. Tutti i **64 prezzi** di apertura e chiusura bid e ask coincidono con il mirror, così come tutti i **32 midpoint**, con errore massimo zero. [Protocollo dei quattro campioni](prereg-fonte.json) · [Convenzione UTC e richieste orarie del client](https://www.dukascopy-node.app/downloading-tick-data)

| Ora UTC | Tick di Dukascopy | Prezzi bid/ask coincidenti |
|---|---:|---:|
| 11 gennaio 2023, 12:00 | 9.868 | 16/16 |
| 12 luglio 2023, 12:00 | 20.746 | 16/16 |
| 10 gennaio 2024, 12:00 | 4.601 | 16/16 |
| 10 luglio 2024, 12:00 | 12.677 | 16/16 |

Gli hash SHA-256 degli otto CSV M1 e dei quattro BI5 sono nel file delle misure. Per tre BI5 il collegamento HTTPS del sito Dukascopy ha reindirizzato il trasferimento al sottodominio dati via HTTP, dopo errori temporanei sull’indirizzo HTTPS diretto. Il riscontro indipendente dei valori è ripetibile con i CSV a revisione e hash fissati. [Misure e provenienza per campione](misure.json)

## Cosa resta da verificare

Le due rilevazioni di gennaio e luglio coprono le stagioni campionate. Per datare esattamente il passaggio andrebbero esaminate le settimane dei cambi d’ora USA ed europei. La quasi identità dei prezzi HistData e Dukascopy limita l’indipendenza economica fra queste serie. Exness offre il terzo riscontro con quotazioni proprie. Per attribuire la causa al file HistData originale oppure alla sua normalizzazione occorre ripercorrere la conversione a partire dai timestamp testuali dei tick. L’impatto su ingressi, uscite, finanziamento e PAC richiede una nuova versione separata del backtest. Questo confronto misura gli orologi.

## Ripetizione del confronto

Una seconda esecuzione ha scaricato di nuovo gli otto CSV via HTTPS, ricostruito le barre M15 e riprodotto esattamente tutti i 24 confronti mensili e i quattro riscontri sui tick. [Verifica di riproducibilità](replica.json)

Dal clone, con Python e NumPy, usare gli input privati conservati sul computer di ricerca. Per una replica esterna, il [preparatore M1 → M15](prepara_mirror.py) accetta gli otto CSV della revisione citata e verifica i loro SHA-256 prima del calcolo. Produce `mirror.json.gz` e `mirror-meta.json` per i quattro mesi. L’impronta del file derivato su quattro mesi è specifica di quel file. I quattro campioni BI5 vanno salvati nella directory privata come `YYYY-MM-DDT12.bi5`. [Sorgente del confronto](../../../lean/gold/clock_anchor_331.py) · [Test del segno del ritardo e dei lati delle quotazioni](../../../tests/test_gold_clock_anchor_331.py)

```bash
R=risultati/GOLD-331
C="$HOME/.local/share/quant-monitor/gold"
D="$C/archives/dukascopy-clock"
python3 lean/gold/clock_anchor_331.py \
  --protocol "$R/orologi/prereg.json" --official-protocol "$R/orologi/prereg-fonte.json" \
  --hist "$C/data/XAUUSD.npz" --ex-dir "$C/exness-xauusd/hourly" \
  --ex-manifest "$R/feed/fonti.json" --mirror "$D/duka-mirror-2022-2025.json.gz" \
  --mirror-meta "$D/duka-mirror-2022-2025-meta.json" --tick-dir "$D" --out /tmp/orologi-gold-331.json
python3 -m unittest tests.test_gold_clock_anchor_331
```
