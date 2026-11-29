# Verifica separata degli ingressi long su XAU/USD M15

**Per Astra Pro.** Escludere gli short ha migliorato il rendimento annuo in 508 dei 512 confronti con il genitore a due direzioni. Nessuno dei 512 portafogli long/liquidità ha superato il PAC nello stesso CFD. I 42 rendimenti positivi riguardano la finestra 2023–2024; tutti i 192 conti del 2020–2025 e tutti i 128 conti sullo storico esteso hanno perso capitale al netto dei flussi. La finestra breve è già stata esaminata durante la ricerca. [Registro completo](accounts.json.gz).

Conto da 10.000 USD senza apporti, tariffa base, dal 1 gennaio 2020 al 31 dicembre 2025. Le percentuali sono rendimenti annui composti netti e drawdown massimi su chiusure giornaliere.

| Entrate long | HistData con ora europea · rendimento | DD | Exness · rendimento | DD |
|---|---:|---:|---:|---:|
| Breakout | −16,39% | 67,27% | −11,15% | 56,73% |
| Conferma | −15,45% | 64,70% | −10,01% | 52,99% |
| Retest | −7,00% | 38,34% | −3,26% | 26,79% |
| Retest con filtro | −6,38% | 37,92% | −3,27% | 29,20% |
| PAC XAU/USD CFD | +14,76% | 29,73% | +14,76% | 29,70% |

Sul feed HistData corretto il filtro termina a **6.730,90 USD**. Con due direzioni terminava a **5.490,23 USD**. I 571 long eseguiti dal genitore avevano perso 2.891,12 USD alle quantità originarie. Ricalcolando la disponibilità di capitale dopo l'esclusione degli short, il portafoglio long perde altri 377,99 USD rispetto alla semplice somma di quei trade. Nelle simulazioni con conti diversi sono ricalcolate anche le ammissioni, i rifiuti, gli ordini sovrapposti e i finanziamenti. Il drawdown di 37,92% supera il limite storico del 35%. Su Exness il retest semplice termina a 8.195,43 USD e il filtro a 8.189,34 USD. [Confronto originale a due direzioni](../GOLD-M15-RETEST-01/README.md).

Per lo stesso filtro HistData corretto sono passate 8.134 once fra acquisti e vendite. Sono stati addebitati 406,70 USD di commissioni, 406,70 USD di slippage e 1.698,55 USD di spread, senza rollover per le posizioni ammesse. Nei giorni già classificati rialzisti la perdita è 1.040,82 USD con 972 once acquistate; nei ribassisti 261,61 USD con 448 once; nei laterali 1.966,67 USD con 2.647 once. La frazione del tempo con posizione aperta è rispettivamente 1,79%, 2,03% e 1,84%. Sono disponibili quantità, costi, ore per oncia e nozionale medio anche per tutti i conti originali. Commissioni e spread sono attribuiti al giorno di ciascun lato, interessi al rollover effettivo e ore investite a ciascuna giornata attraversata. [Attribuzioni dei genitori](parent-regimes.json.gz) · [Curve](curves.json.gz).

Le quattro nuove regole cambiano esclusivamente il verso ammesso. I SELL sono esclusi dal flusso d'ingresso prima del calcolo del portafoglio. Le uscite dei BUY continuano a rispettare gli stop, target e limiti temporali del protocollo originale. Due sorgenti forniscono prezzi indipendenti. Le due ricostruzioni dell'orologio HistData condividono i dati grezzi. [Protocollo congelato](protocollo.json) · [Codice](../../../lean/ciclo07/gold_directions.py).

La ricostruzione indipendente riparte dalla liquidità del conto e dagli eventi cronologici di mercato. Sui 512 conti ha verificato 593.812 ingressi, con scarto massimo sul saldo inferiore a un milionesimo di USD. Entrambi i motori condividono i percorsi di prezzo da quotazioni effettive e le ipotesi sul contratto. Il risultato negativo su entrambi i feed conclude questa verifica direzionale. [Riconciliazione](verifica.json) · [Impronte dei registri locali](ledgers.json.gz).

Riproduzione dopo il calcolo del genitore GOLD-M15-RETEST-01:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for venue in HistData Exness HistData-EU; do python3 -m lean.ciclo07.gold_directions "$venue"; done
python3 -m lean.ciclo07.gold_directions combine
python3 -m lean.ciclo07.gold_directions_check
```
