# Replay dei segnali e validazione temporale

Gli strumenti lavorano sul Debian con i dati già acquisiti. Il motore riceve quote bid/ask a un minuto per XAU/USD. Il codice usa il simbolo CFD del mercato OANDA in LEAN per rappresentare l’oro spot. L’archivio convertito è HistData e registra le quotazioni effettive della sua fonte. I tick ASCII sono messi a disposizione per scaricamento gratuito e backtest personali. Raw, livelli privati e risultati restano nei percorsi locali. [FAQ HistData](https://www.histdata.com/f-a-q/) · [Download gratuito](https://www.histdata.com/download-free-forex-historical-data/)

## Segnali già raccolti

Dalla radice del progetto, l’esportatore legge i cinque JSON numerici del precedente studio oppure le revisioni autorizzate del database. Le due modalità scrivono archivi separati. L’esportazione conserva lo strumento XAU/USD, la sala, l’identificatore, la direzione, la zona di entrata, lo stop, TP1 e il momento in cui la versione diventa utilizzabile. Il file dei dati porta i digest SHA-256 degli input retrospettivi ed è leggibile solo dall’utente.

```bash
DATA="$HOME/.local/share/quant-monitor/lean/data"
RUNS="$HOME/.local/share/quant-monitor/lean/results"
python3 lean/research.py export-signals --archive /tmp/qm-strategie.K3tmDz7w --data "$DATA"
.venv/bin/python lean/research.py export-signals --database --data "$DATA"
python3 ops/lean-local --algorithm lean/strategies/segnali_quant_monitor/main.py \
  --data "$DATA" --output "$RUNS/replay-esempio" \
  --param room=NINJA --param signal-set=archive --param start=2026-10-27 --param end=2026-11-13
```

Il primo comando è necessario soltanto per rigenerare `custom/quant-monitor/signals.json` dagli export di studio. La copia persistente normalizzata è sufficiente per ripetere i backtest anche dopo la pulizia di `/tmp`. Per i segnali del servizio usare `--param signal-set=observed` dopo avere aggiornato l’esportazione PostgreSQL. Questa modalità conserva la prima versione completa ricevuta per post e adotta il più tardo fra pubblicazione, modifica e acquisizione locale. Nel precedente archivio ricostruito a posteriori la disponibilità si stima dalla pubblicazione o ultima modifica osservabile. Restano sconosciuti la forma delle versioni anteriori, i post cancellati e la latenza originale. Tag dei reply, esiti dichiarati e TP successivi sono esclusi.

Il replay consente una posizione da un’oncia per sala. Ogni nuova apertura è utilizzabile solo a una chiusura al minuto strettamente successiva al timestamp, sul lato ask per comprare o bid per vendere. Il prezzo deve trovarsi nella zona. TP1 e stop attivano uscite a mercato quando il lato eseguibile chiude oltre il livello. Dopo quattro ore dalla disponibilità si chiude alla prima quotazione disponibile. Intrabar e gap possono cambiare esiti e prezzi rispetto al precedente replay sui tick. Quando una posizione è aperta, i concorrenti vengono conteggiati come occupati. Il rapporto distingue anche ingressi, scadenze, quotazioni disponibili e posizioni ancora aperte alla fine. La commissione ipotizzata è 0,05 USD/oncia per lato, oltre allo spread del feed. Il modello assume swap e slippage aggiuntivo pari a zero.

## Ottimizzazione e fuori campione

Fissare prima dell'esecuzione la famiglia di medie, l'ordine per gli spareggi, la dimensione delle finestre, il numero minimo di trade e i giorni di embargo. Il selettore confronta gli Sharpe LEAN solo sul training, con la prima coppia dichiarata come riferimento di ripiego per training insufficiente. Per ogni finestra esegue il test di una sola coppia scelta. Le finestre OOS sono distinte; il conto riparte con il capitale iniziale in ciascuna finestra. Le medie possono usare prezzi antecedenti per l’inizializzazione. L'ultimo resto inferiore alla durata di un test completo è escluso. La scelta originaria della strategia è avvenuta dopo aver già esaminato l'oro del periodo. Queste finestre retrospettive servono a verificare il processo. Una validazione prospettica richiede quotazioni arrivate dopo il congelamento del modello.

```bash
python3 lean/research.py walk-forward --data "$DATA" --output "$RUNS/walk-esempio" \
  --start 2026-04-01 --end 2026-11-13 --train-days 100 --test-days 60 \
  --embargo 1 --min-trades 2 --candidates 20/100,30/100
python3 lean/research.py metrics "$RUNS/replay-esempio/QuantMonitor-summary.json"
python3 lean/dashboard.py --runs "$RUNS" \
  --dashboard "$HOME/.local/share/quant-monitor/reports/saldi-operazione-per-operazione-27-novembre-2026.html"
```

Il selettore registra tutte le prove di training, la decisione e i risultati OOS in `walk-forward.json`. Il pannello LEAN è inserito prima del selettore delle sale della dashboard attuale e si aggiorna ripetendo l’ultimo comando. Mostra rendimento, numero di trade chiusi, win rate, profit factor, Sharpe, drawdown e commissioni dalle statistiche native, con collegamenti ai riepiloghi. Il profit factor è vuoto in assenza di perdite e lo Sharpe è vuoto quando la volatilità è nulla. I test OOS con pochissimi trade hanno scarsa forza statistica. [Statistiche LEAN](https://www.quantconnect.com/docs/v2/writing-algorithms/statistics/algorithm-statistics) · [Walk-forward in QuantConnect](https://www.quantconnect.com/docs/v2/writing-algorithms/optimization/walk-forward-optimization)

## Esecuzione verificata sul Debian

L’archivio normalizzato contiene **589 aperture XAU/USD**. APEX ne conta 135, AURUM 5, NINJA 408 e SNIPER 41. I 22 segnali TITAN sono su altre coppie valutarie. PostgreSQL conteneva zero aperture operative osservate delle cinque sale al momento dell’esportazione. Le righe seguenti usano quindi l’archivio retrospettivo. L’ultimo minuto del feed verificato è il 13 novembre 2026, 21:58 UTC. I cinque segnali AURUM partono il 20 novembre e non hanno copertura.

| Replay dal 27 ottobre al 13 novembre, 10.000 USD iniziali | Trade chiusi | Saldo finale USD | Vincenti | Profit factor | Sharpe | Drawdown | Commissioni USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| NINJA | 124 | 9.918,57 | 61,29% | 0,7984 | −8,9565 | 1,10% | 12,40 |
| APEX | 57 | 9.938,07 | 61,40% | 0,7569 | −6,3285 | 0,80% | 5,70 |
| SNIPER | 5 | 9.985,47 | 60,00% | 0,5411 | −6,1374 | 0,30% | 0,50 |

Walk-forward della strategia delle medie con griglia 20/100 e 30/100, training di 100 giorni, embargo di 1 giorno e test di 60 giorni. Nel primo training entrambe le coppie chiudono un trade e nel secondo zero. In entrambi i casi si applica il riferimento 20/100 prestabilito per training con meno di due trade chiusi. Il primo periodo OOS, 11 luglio–8 settembre, ha reso −2,11% con la posizione ancora aperta alla fine, Sharpe −2,5246 e drawdown 3,2%. Il secondo, 9 settembre–7 novembre, ha reso −2,63% e chiuso un trade, con Sharpe −2,7516 e drawdown 3,1%. Il campione ha poca informazione per ottimizzare queste medie. [Riepilogo completo delle finestre](../risultati/LEAN/walk-forward-20260401-20261113-h1-fed/walk-forward.json)

La serie Fed in USD e il benchmark H1 ottenuto dalle stesse quote M1 alimentano i run aggiornati. I run iniziali con benchmark e tassi incompleti sono conservati per audit. Il file `archived-runs.json` nella cartella dei risultati indica quali cartelle escludere dalla dashboard e il motivo.
