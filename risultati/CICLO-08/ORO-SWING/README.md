# Swing sull’oro con finanziamento documentato

Il breakout H4 long/short a 10.000 USD guadagna anche dopo aver pagato il rollover sul periodo JP, ma nello stesso periodo il CFD oro passivo arriva a 20.199,24 USD. I risultati seguenti usano i tick HistData con la correzione del fuso pubblicata in CICLO-07.

| Scenario · BREAK20 long/short | Saldo USD | Passivo CFD USD | Operazioni chiuse | Netto medio per seduta | DD a fine giornata |
|---|---:|---:|---:|---:|---:|
| JP, agosto 2022–dicembre 2025 | 11.557,31 | 20.199,24 | 70 | +1,76 | 6,4% |
| JP, agosto–dicembre 2022 | 9.555,25 | 10.086,27 | 12 | −4,08 | 5,7% |
| JP, 2023–2025 | 12.255,13 | 20.064,84 | 59 | +2,91 | 4,1% |
| BVI, 28/11/2025–12/11/2026 | 10.620,05 | 8.793,43 | 20 | +2,51 | 3,38% |
| BVI, stesso periodo, costi avversi | 10.607,85 | 8.795,30 | 20 | +2,46 | 3,4% |

Ogni riga riparte con capitale e posizione azzerata rispetto al periodo precedente. La liquidità di controllo resta a 10.000 USD. Sul periodo completo BVI lo scenario base genera +26,90 USD per ciclo chiuso. I giorni positivi sono 43 su 247 sedute. Il contributo mark-to-market è di +145,49 USD in rialzo, −134,21 in ribasso e +608,77 in lateralità. Nei 20 cicli ci sono pochi esempi delle due fasi direzionali. La regola supera il proprio CFD su un periodo breve e resta sotto il passivo nella prima metà di quello stesso intervallo. La stima prudente del DD durante le posizioni raggiunge il 5,1% contro il 3,38% alle chiusure.

Il secondo esperimento compra dopo due chiusure in correzione dentro il trend di 63 sedute; la variante bilaterale vende allo scoperto nel caso speculare. Entrambe le famiglie hanno uscite temporali, passo minimo del contratto, budget di volatilità, limiti di margine, bid e ask successivi al segnale e costo di liquidazione. Le fonti sono Carver, *Advanced Futures Trading Strategies*, strategia 21, e Chan, *Algorithmic Trading*, capitolo 4, pp. 93–95. Orari, segnali binari, durata, applicazione all’oro e dimensionamento appartengono all’esperimento. [Regole, formule, dati e ipotesi](protocollo.json)

Il periodo JP ha due feed di prezzo. Sul nastro primario 52 delle 883 sedute mancano di una quotazione ammissibile a mezzogiorno e 77 valorizzazioni con giorno di regolamento positivo usano un prezzo ante-fixing più vecchio di dieci minuti. Su Exness sono rispettivamente 1 e 34. BVI dispone del solo feed primario. I tassi provengono da entità OANDA diverse, le quote dai fornitori indicati e le commissioni sono ipotesi di scenario. Rimangono da osservare quantità offerte e condizioni effettivamente accessibili sullo stesso conto. I risultati sono simulazioni in USD, senza apporti o imposte personali. [Copertura](coverage.json) · [Archivio precedente dei tassi e delle convenzioni](../../GOLD-FUNDING-01/README.md)

Un secondo calcolo ricostruisce dai ticket ammessi finanziamenti, cassa, prezzi successivi al segnale e NAV giornaliero. Controllati 270 conti, 4.966 prezzi di eseguito simulato e 170.880 saldi giornalieri. Scarto massimo 0,000000000028 USD. Quantità, ammissione degli ordini e feed sono comuni ai due calcoli. [Controllo indipendente](verifica.json) · [Operazioni](orders.json.gz) · [Conti](accounts.json.gz) · [Curve](curves.json.gz)

Dalla radice del progetto, con le cache tick e i tassi del progetto disponibili, eseguire `python3 -m lean.ciclo08.gold` e `python3 -m lean.ciclo08.gold_check`.
