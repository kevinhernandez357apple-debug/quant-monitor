# Quant Monitor con QuantConnect LEAN

I due progetti Python eseguono backtest di XAUUSD, oro spot contro dollaro rappresentato da LEAN come CFD. La dashboard legge i risultati dal disco. L'acquisizione Telegram e il database PostgreSQL restano servizi autonomi.

## Progetti su QuantConnect Web

| Strategia | Sorgente per il motore locale | Progetto nell’account |
|---|---|---|
| Medie a 20 e 100 sedute | [main.py](strategies/medie_20_100/main.py) | [QM - Medie a 20 e 100 sedute](https://www.quantconnect.com/project/40106284/code) |
| Impulse + Oracle Ricerca | [main.py](strategies/impulse_oracle_ricerca/main.py) | [QM - Impulse Oracle Ricerca](https://www.quantconnect.com/project/40106489/code) |

I due progetti contengono solo il codice delle strategie. Il replay dei messaggi utilizza un terzo algoritmo locale e un archivio privato. Per il significato di un ordine, il confronto con il PAC e le differenze rispetto agli script Pine, vedere la [descrizione degli algoritmi](strategies/README.md).

## Installazione sul Debian

Eseguire i comandi dalla directory principale del progetto. Il bootstrap usa il [repository ufficiale LEAN](https://github.com/QuantConnect/Lean/tree/c1c7ef32ed2cbcf65c7b81ad73d7f70bce97a3fb), scarica un SDK .NET 10.0.404 e CPython 3.11.18 con verifica dei digest, compila il launcher e installa le dipendenze Python in una directory utente dedicata. La versione di sistema resta disponibile per Quant Monitor. Il checkout sorgente e il log di compilazione si trovano in `~/.local/opt/quant-monitor-lean`.

```bash
./ops/lean-install
```

Ambiente collaudato su Debian 13.8, x86-64, con 20 CPU logiche e circa 32 GB RAM. Il socket di Docker 26.1.5 richiede privilegi che l'utente corrente non ha. L'esecuzione verificata usa direttamente il launcher .NET. Si può ripetere senza Docker, privilegi amministrativi, credenziali QuantConnect o LEAN CLI. La compilazione ha prodotto avvisi NuGet sulle dipendenze upstream. È inclusa una [patch circoscritta alla chiusura di Python](../ops/lean-python-shutdown.patch) perché il launcher originale poteva restituire errore dopo avere scritto i risultati. La patch non cambia simulazione o riempimenti.

## Dati e backtest ripetibile

Il convertitore usa gli archivi tick bid/ask XAUUSD di HistData. Il fuso degli archivi è UTC−5 fisso. Il modulo esistente di Quant Monitor riordina brevi inversioni, scarta i minuti invalidi e fornisce OHLC separati per bid e ask. Il convertitore scrive le barre UTC e il benchmark orario per il simbolo LEAN nella directory `cfd/oanda`. Il fornitore dei prezzi locali è HistData. La chiave OANDA assegna a LEAN il mercato e le specifiche dello strumento. Dimensioni bid/ask sconosciute sono codificate a zero. I file dei prezzi rimangono sul Debian. [Download e formato messi a disposizione da HistData](https://www.histdata.com/download-free-forex-data/) · [Impiego dei dati nei backtest e limiti del fornitore](https://www.histdata.com/f-a-q/)

```bash
DATA="$HOME/.local/share/quant-monitor/lean/data"
RUNS="$HOME/.local/share/quant-monitor/lean/results"

# Per creare una nuova directory dati. L'installazione verificata contiene già il dataset.
.venv/bin/python -m quant_monitor.lean_quotes --start-month 2025-10 \
  --end-month 2026-11 --as-of 2026-11-27T00:00:00+00:00 --data "$DATA" --download

python3 ops/lean-local --algorithm lean/strategies/medie_20_100/main.py \
  --data "$DATA" --output "$RUNS/prova-medie-nuova" \
  --param start=2026-05-15 --param end=2026-11-12
```

Con `--archive-dir CARTELLA` si possono usare ZIP già acquisiti. Il manifest `cfd/oanda/minute/xauusd/quant-monitor-manifest.json` registra URL, SHA-256 di ZIP e CSV, quantità di tick, minuti esclusi e copertura per mese. L’importazione di ottobre 2025–novembre 2026 conta 104.503.499 tick e 397.578 minuti, dal 1º ottobre 2025 alle 05:00 UTC al 13 novembre 2026 alle 21:58 UTC. Le 6.633 quotazioni orarie per il benchmark provengono dagli stessi minuti. Ogni esecuzione richiede una directory di output nuova o vuota e conserva configurazione, identificativo del codice, riepilogo e log. [Serie storica dei tassi e fonti della Federal Reserve](reference/README.md)

## Risultati verificati

Su QuantConnect Web, entrambe le simulazioni sono state completate sul feed OANDA dal 1º gennaio 2022 al 31 dicembre 2023, con 10.000 USD di capitale iniziale.

| Strategia | Saldo finale | Rendimento | Drawdown massimo | Ordini | Commissioni | Sharpe LEAN |
|---|---:|---:|---:|---:|---:|---:|
| Medie 20/100 | 10.262,16 USD | +2,622% | 2,4% | 5 | 0,25 USD | −1,472 |
| Impulse + Oracle | 10.285,07 USD | +2,851% | 10,1% | 359 | 327,00 USD | −0,322 |

Gli identificativi dei backtest Web sono `491620993f39b2073b9f434f74c145a0` e `767471ecdf5b035b5ab9e453a2d94991`, rispettivamente. Nel report di Impulse uno stop è stato arrotondato al tick di quotazione.

Ho ripetuto anche il periodo del cloud sul Debian. Per alimentare le 100 sedute iniziali sono stati acquisiti gli archivi da giugno 2021. Le quote minute HistData sono osservazioni indipendenti da quelle OANDA. Sul biennio completo si ottiene il seguente confronto, a parità di algoritmo e date, partendo da 10.000 USD.

| 2022–2023, feed HistData locale | Saldo finale | Rendimento | Drawdown | Ordini | Commissioni | Sharpe LEAN |
|---|---:|---:|---:|---:|---:|---:|
| Medie 20/100 | 10.232,58 USD | +2,326% | 2,4% | 5 | 0,25 USD | −1,646 |
| Impulse + Oracle | 9.525,06 USD | −4,749% | 12,3% | 313 | 281,50 USD | −0,719 |

La strategia delle medie ha lo stesso numero di ordini nei due ambienti. Nel 2023 l’archivio HistData ha fornito 195 osservazioni feriali alla chiusura delle 16:00 di Londra. Per altri 64 giorni feriali attesi mancava la quotazione del minuto delle 15:59. Per Impulse + Oracle il risultato cambia segno fra i feed. La copertura delle quote e le differenze nei prezzi di esecuzione degli stop limitano la possibilità di attribuire lo scarto a una sola causa. I report locali di confronto si trovano in `$RUNS/medie_20_100-histdata-2022-2023` e `$RUNS/impulse_oracle_ricerca-histdata-2022-2023`, con prezzi e orari di ogni ordine.

Nel test locale dal 15 maggio al 12 novembre 2026 il capitale iniziale era ancora 10.000 USD. Il rendimento di Medie nella tabella riguarda il conto LEAN che opera con un’oncia. Nel confronto separato con 3.500 USD di versamenti, Medie ha chiuso a 3.292,34 USD e il PAC a 3.211,95 USD. Il WIN rate e il profit factor si riferiscono alle operazioni chiuse; il profit factor qui riprende le statistiche delle operazioni LEAN. Le commissioni sono incluse nel saldo.

| Strategia | Saldo finale | Rendimento | Trade chiusi | Vincenti | Profit factor | Sharpe LEAN | Drawdown | Commissioni |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Medie 20/100 | 9.581,47 USD | −4,185% | 1 | 0% | 0 | −2,348 | 4,9% | 0,10 USD |
| Impulse + Oracle | 9.434,22 USD | −5,658% | 44 | 15,9% | 0,625 | −1,351 | 9,9% | 30,00 USD |

I risultati locali con benchmark validato si trovano in `$RUNS/medie-histdata-2026-h1` e `$RUNS/impulse-histdata-2026-h1`. Sul feed HistData, Medie ha comprato il 27 agosto e venduto il 6 ottobre 2026. Il precedente studio su un altro archivio confermava la vendita il 5 ottobre. Lo spread, gli orari delle quotazioni e il prezzo campionato vicino all’incrocio possono modificare la data. Lo swap e lo slippage ulteriore del singolo broker non sono inclusi.

Per i segnali dei cinque canali, il walk-forward, i periodi fuori campione e l’aggiornamento della dashboard, vedere [Ricerca e replay](Ricerca.md).
