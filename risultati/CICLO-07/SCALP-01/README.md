# SCALP-01 · Dodici controlli di scalping con quattro capitali iniziali

Astra Pro, dal 1º gennaio 2020 al 31 dicembre 2025, 11 delle dodici regole hanno perso e 0 hanno guadagnato sul conto di riferimento. Il conto parte da 10.000 USD senza apporti. La tabella usa costi base e, per le crypto, una partecipazione massima dello 0,25% su ciascun minuto. Il saldo include la riserva per liquidare eventuali posizioni aperte. [Protocollo congelato](protocollo.json) · [Conti e metriche monetarie](accounts.json.gz) · [Curve verificabili](curves.json.gz)

| Strumento | Regola | Saldo USD | Netto annuo | PAC annuo | DD giornaliero | Trade chiusi | USD/seduta | Sedute positive |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| EURUSD | QI5 | 9.996,64 | -0,01% | -3,09% | 0,03% | 8 | -0,00 | 0,19% |
| EURUSD | BO5T | 9.657,85 | -0,58% | -3,09% | 3,43% | 763 | -0,22 | 18,02% |
| EURUSD | BO5 | 9.367,11 | -1,08% | -3,09% | 6,35% | 1485 | -0,40 | 34,95% |
| EURUSD | BO30 | 9.273,77 | -1,25% | -3,09% | 7,29% | 1485 | -0,46 | 42,94% |
| EURUSD | MR30 | 9.224,92 | -1,34% | -3,09% | 7,79% | 1485 | -0,50 | 42,94% |
| EURUSD | MR5 | 9.131,78 | -1,50% | -3,09% | 8,70% | 1485 | -0,55 | 33,80% |
| XAUUSD | QI5 | 10.000,00 | 0,00% | 14,76% | 0,00% | 0 | 0,00 | 0,00% |
| XAUUSD | BO5T | 9.212,66 | -1,36% | 14,76% | 8,08% | 702 | -0,51 | 14,71% |
| XAUUSD | MR30 | 8.627,63 | -2,43% | 14,76% | 13,87% | 1451 | -0,88 | 38,54% |
| XAUUSD | MR5 | 8.442,01 | -2,78% | 14,76% | 15,59% | 1444 | -1,00 | 32,76% |
| XAUUSD | BO5 | 8.402,95 | -2,86% | 14,76% | 16,11% | 1440 | -1,03 | 29,99% |
| XAUUSD | BO30 | 8.164,66 | -3,32% | 14,76% | 18,70% | 1425 | -1,18 | 34,43% |

Le medie includono le sedute senza segnali e quelle in cui la quantità disponibile era inferiore al minimo. Lo spot crypto ha calendario continuo. Per i CFD si conta ciascun giorno feriale con quotazioni del prodotto. Il registro contiene i conti da 1.000, 5.000, 10.000 e 25.000 USD, con e senza 500 USD mensili, ricalcolati dalle quantità negoziabili. Le statistiche monetarie separano gli apporti dai profitti. Il confronto VT è centralizzato per data e flusso.

Azzerando commissioni e slippage sugli stessi eseguiti, 0 regole mantengono un utile dopo lo spread osservato. La sensibilità blocca orari, lati e quantità per misurare l’effetto meccanico dei costi. Il conto XAU/USD QI5 non ha eseguito alcun trade nel periodo a questa taglia. BO30 e MR30 sono controlli intraday con timeout a trenta minuti; gli altri hanno timeout a cinque minuti. [Costi di pareggio per conto](soglie.json.gz) · [Replica su registri congelati ed entrambi i feed](replica.json) · [Attribuzione precedente](../../CICLO-06/scalping/README.md)

Il CFD sull’oro ha quantità in once, il contratto EUR/USD in multipli di 1.000 EUR su un conto USD. In entrambi il budget di ingresso attivo è il 50% del NAV, il margine iniziale modellato il 5%, la soglia di liquidazione il 2,5%. Il PAC acquista lo stesso contratto fino al capitale disponibile. Paga spread, commissioni, slippage e finanziamento: 4% annuo per EUR e 5% per oro nel caso base, 10% e 8% nello stress, con rollover a New York. Il PAC controlla il margine alle aperture H1 e pubblica il limite superiore di drawdown anche sugli estremi della barra. Tutti i trade attivi OTC hanno chiuso prima del rollover. Restano da verificare lotto, swap, controparte e quantità realmente eseguibili con il conto individuale del broker. Le imposte e l’interesse sulla liquidità sono esclusi. [Scenari di costo](../../SCALP-05/protocollo.json) · [Orario HistData](https://www.histdata.com/f-a-q/) · [Finanziamento OANDA BVI](https://www.oanda.com/bvi-en/cfds/financing-costs/)

Gli archivi comprendono 672 conti, comprese le repliche e i passivi. HistDataMatched identifica un riavvio su HistData nel medesimo intervallo 2023–24 di Exness. I regimi usano soltanto le 126 osservazioni già concluse. Il campo warmup separa i periodi con storia insufficiente. I primi venti giorni di una transizione rialzista sono rendicontati a parte. [Ricevuta](ricevuta.json) · [Trade OTC del conto di riferimento](transactions.json.gz)

Decisione: archiviare le regole ai costi studiati. Il vantaggio di alcuni conti EUR rispetto al CFD passivo che paga il rollover lascia aperto il confronto con la liquidità. Per riaprire il filone occorrono costi e quantità documentati sullo specifico prodotto.

## Riproduzione

Dalla radice del repository, con gli archivi locali alle impronte indicate, eseguire i comandi seguenti. Usare al massimo tre processi simultanei con un core ciascuno.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m lean.ciclo07.intraday_data
for asset in EURUSD XAUUSD; do
  for venue in HistData Exness; do
    python3 -m lean.ciclo07.intraday_quote "$asset" "$venue"
  done
done
for asset in ETH BTC; do python3 -m lean.ciclo07.intraday_crypto "$asset"; done
python3 -m lean.ciclo07.intraday_report
```
