# Quanto spiegano quattro regole autonome?

Nel novembre 2026 la migliore corrispondenza è **3 ticket su 70** per il ritorno verso la media H1. La stessa regola genera altri 22 avvisi e perde 337,11 USD netti su 25 operazioni da un’oncia. La configurazione New York mostra un avviso compatibile per orario e lato, ma nessuno dei suoi otto ingressi eseguibili coincide con un ticket. Questi dati non identificano la strategia del canale.

## Confronto degli orari

Ogni ipotesi genera avvisi dai tick XAUUSD di Exness lungo l’intero periodo, senza accesso ai ticket. Solo dopo si apre il registro privato. Abbiniamo avviso e ticket stesso lato a distanza massima di 60 minuti in entrambe le direzioni, una sola volta per elemento e con il massimo numero di abbinamenti. I ticket modificati diventano osservabili al timestamp dell’ultima modifica visibile. Il conteggio usa 207 istruzioni XAUUSD distinte con direzione su 212 post, inclusi due stop non validi. Cinque coppie di ripubblicazioni identiche e contemporanee cadono tutte nello sviluppo. Settembre–ottobre comprende 137 istruzioni su 142 post, novembre 70 su 70. Ripetendo gli abbinamenti su tutti i post, il numero di coincidenze rimane uguale per ogni regola e periodo. La data di registrazione delle prove è il 28 novembre. Questa validazione è retrospettiva.

| Periodo | Regola | Avvisi | Abbinati | Avvisi extra | Ticket senza riscontro | Ingressi eseguibili base | Ingressi abbinati |
|---|---|---:|---:|---:|---:|---:|---:|
| 3 set–31 ott | Incrocio SMA20/100 H1 | 14 | 2 | 12 | 135 | 14 | 2 |
| 3 set–31 ott | Breakout 20H | 25 | 1 | 24 | 136 | 25 | 1 |
| 3 set–31 ott | Ritorno verso la media H1 | 65 | 7 | 58 | 130 | 65 | 7 |
| 3 set–31 ott | Apertura New York e gap M5 | 36 | 0 | 36 | 137 | 29 | 0 |
| 1–27 nov | Incrocio SMA20/100 H1 | 3 | 0 | 3 | 70 | 3 | 0 |
| 1–27 nov | Breakout 20H | 7 | 1 | 6 | 69 | 7 | 1 |
| 1–27 nov | Ritorno verso la media H1 | 25 | 3 | 22 | 67 | 25 | 3 |
| 1–27 nov | Apertura New York e gap M5 | 19 | 1 | 18 | 69 | 8 | 0 |

Un controllo descrittivo successivo alla registrazione sposta ciclicamente tutti i ticket su altre date di segnale osservate, conservando lato, ora UTC e raggruppamenti. Per il ritorno verso la media in novembre, le 19 rotazioni producono una mediana di 2 coincidenze e un intervallo 10°–90° percentile di 1–3. Le tre coincidenze osservate sono compatibili con quel controllo. Le rotazioni non costituiscono un test formale.

## Esito economico del modello

Una posizione teorica indipendente da un’oncia per ogni ingresso. I segnali possono sovrapporsi. I dollari misurano il P&L a size fissa e ogni R il P&L diviso per la distanza iniziale dello stop. Con stop di diversa ampiezza i due totali possono avere segni diversi. Il conto operativo con vincolo di rischio ed equity del canale è un esperimento separato.

| Periodo | Regola | Risolte base | Netto base USD | Somma R base | Netto avverso USD | Somma R avversa | Risolte base senza lacune | Netto base senza lacune USD |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 3 set–31 ott | SMA20/100 | 14 | −43,80 | +0,85 | −46,41 | +0,70 | 14 | −43,80 |
| 3 set–31 ott | Breakout | 25 | −191,96 | −10,84 | −200,24 | −11,35 | 18 | −162,54 |
| 3 set–31 ott | Ritorno verso la media | 65 | +31,35 | +3,95 | +88,83 | +5,85 | 49 | +44,17 |
| 3 set–31 ott | Apertura New York | 29 | +0,61 | −2,16 | −4,16 | −2,97 | 29 | +0,61 |
| 1–27 nov | SMA20/100 | 3 | +58,19 | +2,93 | +57,18 | +2,88 | 1 | +34,63 |
| 1–27 nov | Breakout | 7 | +177,06 | +8,77 | +175,74 | +8,71 | 5 | +142,10 |
| 1–27 nov | Ritorno verso la media | 25 | −337,11 | −16,42 | −342,63 | −16,73 | 23 | −352,09 |
| 1–27 nov | Apertura New York | 8 | +3,73 | +1,84 | −11,16 | −0,89 | 8 | +3,73 |

I tick conservano bid, ask, ordine delle quotazioni e ora UTC. Per gli ordini a mercato si compra all’ask e si vende al bid. Valgono le regole di spread, commissione, slippage e rollover preregistrate per gli scenari a 5 e 60 secondi. Il ritardo può produrre un prezzo diverso in entrambe le direzioni. Nessuna posizione attraversa la frontiera tra sviluppo e novembre nella valutazione. Sono segnalate lacune superiori a 15 minuti, comprese le chiusure programmate. Nel JSON sono riportati anche profit factor, win rate, drawdown del P&L chiuso, sovrapposizione e peggior serie di perdite. Il drawdown economico durante le posizioni può essere maggiore.

## Geometria e calendario

- **Settembre–ottobre.** 69 acquisti e 68 vendite. Tutti i ticket cadono tra le 07 e le 13 UTC. La zona mediana è larga 2 USD/oncia e il rischio mediano dal suo centro è 7 USD/oncia per entrambi i lati. Per i 136 stop validi, il rischio mediano è 0,46 ATR H1. In 64 casi il segnale è allineato al segno della differenza SMA20–SMA100 osservabile all’ora precedente, in 72 casi è opposto.
- **Novembre.** 33 acquisti e 37 vendite. 48 dei 70 ticket cadono tra le 07:00 e le 09:59 UTC. L’ampiezza mediana della zona resta 2 USD/oncia. Il rischio mediano è 6,625 USD/oncia per gli acquisti e 6,50 per le vendite. Sui 69 stop validi il rischio è 0,35 ATR H1 in mediana e 38 ticket seguono la direzione delle medie. Solo 13 hanno il centro della zona entro 1 ATR dal massimo delle precedenti 20 barre H1 per gli acquisti o dal minimo per le vendite.

Il momentum a 12 barre H1 ha lo stesso segno del ticket in 79 casi su 136 nello sviluppo e 36 su 69 in novembre. Il centro della zona cade in mediana a circa il 54% e il 51% del percorso di ritorno dall’estremo direzionale delle precedenti 20 barre. Con la convenzione modellata di 0,10 USD/oncia per pip e il primo livello del primo target, il premio/rischio nominale mediano è rispettivamente 0,71 e 0,77. La misura usa il centro della zona e precede slippage e commissioni.

I riepiloghi del canale descrivono le versioni recuperabili, con calendario e livelli modellati. Le quotazioni indipendenti appartengono a un fornitore specifico. Mancano i prezzi e gli ordini del conto reale.

## Riproduzione

Le definizioni congelate e i parametri sono in [preregistrazione generale](../prereg.json), [ipotesi New York](../prereg-sessione.json) e [dettagli prima del backtest](dettagli-prereg.json). Il [risultato leggibile da codice](confronto.json) contiene le impronte del motore e della versione dei ticket. Il registro dei singoli messaggi rimane locale.

Con i tick normalizzati e il registro privato già disponibili, dalla radice del repository:

```sh
python3 -m unittest discover -s tests -p test_annaly_reverse.py
python3 -m lean.annaly.reverse risultati/TELEGRAM-ANNALY-01/ipotesi
```
