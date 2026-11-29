# INTRADAY-01 · Tre famiglie intraday su quattro strumenti

Astra Pro, dal 1º gennaio 2020 al 31 dicembre 2025, 12 delle dodici regole hanno perso e 0 hanno guadagnato sul conto di riferimento. Il conto parte da 10.000 USD senza apporti. La tabella usa costi base e, per le crypto, una partecipazione massima dello 0,25% su ciascun minuto. Il saldo include la riserva per liquidare eventuali posizioni aperte. [Protocollo congelato](protocollo.json) · [Conti e metriche monetarie](accounts.json.gz) · [Curve verificabili](curves.json.gz)

| Strumento | Regola | Saldo USD | Netto annuo | PAC annuo | DD giornaliero | Trade chiusi | USD/seduta | Sedute positive |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| BTC | ORB5 | 5.947,60 | -8,29% | 51,41% | 40,52% | 431 | -1,85 | 0,82% |
| BTC | FADE15 | 5.928,05 | -8,34% | 51,41% | 40,72% | 427 | -1,86 | 1,87% |
| BTC | MOM60 | 3.266,11 | -17,01% | 51,41% | 67,34% | 794 | -3,07 | 3,28% |
| ETH | FADE15 | 8.336,70 | -2,99% | 67,63% | 18,08% | 298 | -0,76 | 1,92% |
| ETH | ORB5 | 8.244,46 | -3,17% | 67,63% | 17,59% | 310 | -0,80 | 1,23% |
| ETH | MOM60 | 6.553,75 | -6,80% | 67,63% | 34,46% | 690 | -1,57 | 4,24% |
| EURUSD | FADE15 | 9.748,88 | -0,42% | -3,09% | 2,79% | 750 | -0,16 | 22,24% |
| EURUSD | ORB5 | 9.684,93 | -0,53% | -3,09% | 3,29% | 748 | -0,20 | 21,02% |
| EURUSD | MOM60 | 8.866,58 | -1,98% | -3,09% | 11,43% | 1444 | -0,72 | 41,15% |
| XAUUSD | FADE15 | 9.424,58 | -0,98% | 14,76% | 6,83% | 754 | -0,37 | 23,06% |
| XAUUSD | ORB5 | 9.204,68 | -1,37% | 14,76% | 8,33% | 651 | -0,51 | 17,08% |
| XAUUSD | MOM60 | 8.485,97 | -2,70% | 14,76% | 16,80% | 1424 | -0,97 | 40,91% |

Le medie includono le sedute senza segnali e quelle in cui la quantità disponibile era inferiore al minimo. Lo spot crypto ha calendario continuo. Per i CFD si conta ciascun giorno feriale con quotazioni del prodotto. Il registro contiene i conti da 1.000, 5.000, 10.000 e 25.000 USD, con e senza 500 USD mensili, ricalcolati dalle quantità negoziabili. Le statistiche monetarie separano gli apporti dai profitti. Il confronto VT è centralizzato per data e flusso.

Il breakout M5 entra se la chiusura della seconda candela supera il range della prima. FADE15 assume il verso opposto al movimento dei primi 15 minuti se supera la mediana assoluta delle venti sedute precedenti. MOM60 segue il segno del rendimento dell’ora precedente. Gli orari di ingresso e di uscita sono fissi in UTC e le regole lavorano soltanto su barre chiuse. Il protocollo identifica gli esempi originali di Chan e ogni adattamento.

Su XAU/USD MOM60 il conto riavviato il 1º gennaio 2023 ha reso −1,43% annuo su HistData fino a dicembre 2024 e +0,94% su Exness. Il PAC del CFD Exness ha reso +13,57%. Disponibilità delle quote, spread e rendimento del periodo di formazione differiscono fra le due sedi OTC.

BTC/USD ed ETH/USD usano le barre di scambi positivi Kraken M1 e possono stare long o in liquidità. Ogni figlio è limitato dal volume precedente e poi dal volume effettivamente scambiato nel minuto di esecuzione alle soglie 0,10%, 0,25%, 1%. Il registro conta le esecuzioni frazionate, le richieste sotto il minimo e le uscite protratte oltre la giornata. Lo spread individuale resta ignoto: le ipotesi sono 40 bp di commissione più 10 bp complessivi di spread e impatto nel caso base, 80 più 25 nello stress. M1 non osserva controparti disponibili, coda e profondità. [Specifiche Kraken](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data) · [Impronte dei dati](fonti.json) · [Sedute con minuti mancanti](copertura-crypto.json.gz)

Il CFD sull’oro ha quantità in once, il contratto EUR/USD in multipli di 1.000 EUR su un conto USD. In entrambi il budget di ingresso attivo è il 50% del NAV, il margine iniziale modellato il 5%, la soglia di liquidazione il 2,5%. Il PAC acquista lo stesso contratto fino al capitale disponibile. Paga spread, commissioni, slippage e finanziamento: 4% annuo per EUR e 5% per oro nel caso base, 10% e 8% nello stress, con rollover a New York. Il PAC controlla il margine alle aperture H1 e pubblica il limite superiore di drawdown anche sugli estremi della barra. Tutti i trade attivi OTC hanno chiuso prima del rollover. Restano da verificare lotto, swap, controparte e quantità realmente eseguibili con il conto individuale del broker. Le imposte e l’interesse sulla liquidità sono esclusi. [Scenari di costo](../../SCALP-05/protocollo.json) · [Orario HistData](https://www.histdata.com/f-a-q/) · [Finanziamento OANDA BVI](https://www.oanda.com/bvi-en/cfds/financing-costs/)

Gli archivi comprendono 768 conti, comprese le repliche e i passivi. HistDataMatched identifica un riavvio su HistData nel medesimo intervallo 2023–24 di Exness. I regimi usano soltanto le 126 osservazioni già concluse. Il campo warmup separa i periodi con storia insufficiente. I primi venti giorni di una transizione rialzista sono rendicontati a parte. [Ricevuta](ricevuta.json) · [Trade OTC del conto di riferimento](transactions.json.gz)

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
