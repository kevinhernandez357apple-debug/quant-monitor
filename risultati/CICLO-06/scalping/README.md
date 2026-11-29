# Perché le dodici regole di scalping hanno perso

Astra Pro, tra gennaio 2017 e settembre 2026 otto regole hanno avuto un utile lordo ai midpoint negli istanti effettivi del replay. Tutte e dodici hanno chiuso in perdita dopo i costi. I due esempi con più margine lordo in dollari sono il breakout EUR/USD a cinque minuti e il ritorno alla media sull’oro a trenta minuti. Il primo richiederebbe di ridurre i costi dell’86,7% per pareggiare agli stessi orari e quantità, il secondo del 93,8%. Con la stessa strategia le quantità cambiano al variare del capitale. Queste soglie valgono sulla sequenza di operazioni osservata. [Specifica registrata prima della stima](protocollo.json) · [Segnali e scenari originali](../../SCALP-05/README.md)

## Conto da 10.000 USD senza apporti, costi base

Il lordo è il movimento del midpoint fra ingresso e uscita, nel verso della posizione, moltiplicato per la quantità realmente ammessa nel simulatore. Spread, commissioni e slippage in tabella sono spese in USD da sottrarre. Il finanziamento è zero su tutti i trade osservati. Il 2026 entra nei totali fino al 30 settembre; la colonna «anni lordi positivi» comprende i nove anni interi 2017–2025. Un anno senza trade non conta come positivo.

| Mercato | Segnale | Trade | Lordo USD | Spread USD | Commissioni USD | Slippage USD | Netto USD | Anni lordi positivi |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| EURUSD | BO5 | 2.428 | 159,37 | 290,70 | 721,90 | 183,68 | -1.036,91 | 9/9 |
| EURUSD | BO30 | 2.428 | 52,28 | 292,90 | 716,95 | 182,48 | -1.140,05 | 4/9 |
| EURUSD | MR5 | 2.428 | -171,86 | 284,88 | 707,53 | 180,18 | -1.344,45 | 0/9 |
| EURUSD | MR30 | 2.428 | -95,81 | 288,70 | 705,62 | 179,72 | -1.269,85 | 5/9 |
| EURUSD | BO5T | 1.230 | 32,93 | 155,21 | 383,83 | 97,58 | -603,68 | 4/9 |
| EURUSD | QI5 | 15 | 1,54 | 1,82 | 4,83 | 1,20 | -6,31 | 4/9 |
| XAUUSD | BO5 | 2.136 | 46,31 | 1.667,31 | 455,70 | 455,70 | -2.532,40 | 5/9 |
| XAUUSD | BO30 | 2.125 | -296,26 | 1.634,30 | 444,50 | 444,50 | -2.819,55 | 4/9 |
| XAUUSD | MR5 | 2.135 | -115,99 | 1.620,74 | 440,10 | 440,10 | -2.616,93 | 2/9 |
| XAUUSD | MR30 | 2.140 | 158,14 | 1.654,58 | 448,30 | 448,30 | -2.393,05 | 4/9 |
| XAUUSD | BO5T | 1.118 | 27,22 | 886,38 | 242,40 | 242,40 | -1.343,96 | 6/9 |
| XAUUSD | QI5 | 4 | 0,11 | 4,57 | 1,20 | 1,20 | -6,86 | 0/9 |

Su EUR/USD BO5 il lordo è positivo in ciascuno dei nove anni completi, ma nel 2026 parziale perde 25,51 USD già prima dei costi. Nei nove anni completi il netto è negativo ogni anno. Il costo attribuito maggiore è la commissione, 721,90 USD. Su XAU/USD MR30 il costo maggiore è lo spread, 1.654,58 USD. Il suo lordo è positivo soltanto in quattro anni completi; il 2025 contribuisce per 106,15 USD ai 158,14 USD complessivi. Tolti i tre migliori trade, il lordo EUR/USD BO5 scende a 132,05 USD e quello XAU/USD MR30 a 106,74 USD. [Conti, attribuzione per anno e concentrazione per trade](conti.json.gz)

## Costo di pareggio e sensibilità al feed

La soglia per lato è espressa in punti base di controvalore complessivamente negoziato in entrata e uscita. Un valore negativo indica che, con questa sequenza, anche eliminare tutti i costi lascerebbe una perdita. Le quattro colonne sul 2023–2024 riavviano entrambi i conti con 10.000 USD e applicano le stesse tariffe a ciascun feed. I diversi bid e ask incidono sia sulla tempistica dei trigger sia sul costo dello spread.

| Mercato e regola | Pareggio per lato, bp | Costo osservato per lato, bp | 2023–24 lordo HistData | Lordo Exness | Netto HistData | Netto Exness |
|---|---:|---:|---:|---:|---:|---:|
| EURUSD BO5 | 0,077 | 0,580 | 33,30 | 18,22 | -185,97 | -307,43 |
| EURUSD BO30 | 0,026 | 0,582 | 88,50 | -18,30 | -130,69 | -344,23 |
| EURUSD MR5 | -0,085 | 0,580 | -29,34 | -31,64 | -248,25 | -357,47 |
| EURUSD MR30 | -0,048 | 0,582 | -107,98 | 24,66 | -326,89 | -301,75 |
| EURUSD BO5T | 0,030 | 0,581 | 12,80 | -5,94 | -95,00 | -179,24 |
| EURUSD QI5 | 0,112 | 0,569 | 0,66 | 6,34 | 0,22 | 2,95 |
| XAUUSD BO5 | 0,031 | 1,718 | -7,58 | 32,80 | -437,52 | -256,60 |
| XAUUSD BO30 | -0,203 | 1,733 | 12,42 | -66,22 | -420,83 | -355,12 |
| XAUUSD MR5 | -0,080 | 1,726 | -41,27 | -55,23 | -467,99 | -342,87 |
| XAUUSD MR30 | 0,107 | 1,722 | -100,74 | 66,82 | -524,48 | -222,14 |
| XAUUSD BO5T | 0,033 | 1,654 | -46,44 | 19,84 | -248,19 | -120,84 |
| XAUUSD QI5 | 0,030 | 1,920 | 0,00 | -2,37 | 0,00 | -3,02 |

Su EUR/USD BO5 il lordo 2023–2024 rimane positivo su entrambi i feed e scende da 33,30 a 18,22 USD su Exness. Il netto scende da −185,97 a −307,43 USD. Su XAU/USD MR30 il cambio di feed inverte il segno lordo. QI5 sui due anni completa **un trade EUR/USD su HistData e cinque su Exness**, per un saldo netto di +0,22 e +2,95 USD. Sull’oro sono rispettivamente zero e un trade. Sul periodo comune i soli 15 trade EUR/USD e quattro su oro rendono il lordo di QI5 dipendente da pochissime osservazioni. [Verifica indipendente dei due feed](../../AUDIT-05/README.md)

## Cambiando i costi cambiano anche i trade

A quantità e orari fissati il maggior costo diretto del passaggio a stress su EUR/USD BO5 vale 1.272,94 USD. Poi il ritardo passa da uno a tre secondi (−4,84 USD), il nuovo slippage cambia il livello da cui sono ancorati stop e target (+10,44 USD) e si ricalcola la quantità sul conto stressato (+189,43 USD). L’ultimo contributo positivo riflette una minore esposizione dopo le perdite. Su XAU/USD BO5 le quattro differenze sono −1.822,80, +1,83, −40,86 e +720,88 USD. L’attribuzione è sequenziale. Se si cambia l’ordine, gli effetti che interagiscono possono ripartirsi diversamente. Ogni tabella riporta anche opportunità mancate, nuove date, cambi del motivo di uscita e del timestamp. [Passaggi e dimensionamento su entrambe le ipotesi di apporto](percorsi.json.gz)

Ricalcolando invece da capo anche gli stop e i target a midpoint, con ritardo e costi zero e quantità endogene, EUR/USD BO5 produrrebbe +251,01 USD e XAU/USD MR30 +121,28 USD. Sono esiti teorici di un mercato senza attriti. Il midpoint indicativo non garantisce che si potesse eseguire la quantità richiesta. Commissione, slippage e assenza di profondità restano ipotesi di simulazione. Le osservazioni dello stesso anno, le regole che condividono il segnale e le finestre sovrapposte sono dipendenti.

## Decisione e riproduzione

Archiviare le dodici regole alle condizioni testate. Il caso con l’evidenza lorda più regolare è EUR/USD BO5, ma il suo vantaggio è appena 0,077 punti base per lato rispetto a 0,580 di costo osservato. Anche lo spread da solo supera il lordo su questa regola e su XAU/USD MR30. La riapertura richiede nuovi dati di quantità eseguibile e un costo realmente documentato sotto la soglia sulla stessa sede. [Criterio di riapertura già congelato](../../SCALP-05/prosecuzione.json)

Sono stati riconciliati tutti i 288 conti precedenti, 240 HistData e 48 Exness. Le 24 simulazioni aggiuntive sono controlli al midpoint. Gli scarti massimi sono inferiori a un milionesimo di USD per singolo trade e per saldo. Ogni registro copre anche gli importi versati. Per gli scenari HistData i risultati riproducono i singoli eseguiti congelati; su Exness sono confrontati separatamente conteggio e saldo per ognuno dei 48 conti. [Ricevuta e impronte](ricevuta.json) · [Attribuzione per singolo trade, periodo comune base e campione Exness](trade.json.gz) · [Codice](../../../lean/ciclo06/scalp.py)

Dalla radice del repository, con gli archivi locali ai digest dichiarati, usare:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 -m lean.ciclo06.scalp
python3 -m lean.ciclo06.scalp_report
python3 -m unittest discover -s tests -p 'test_ciclo06_scalp.py'
```
