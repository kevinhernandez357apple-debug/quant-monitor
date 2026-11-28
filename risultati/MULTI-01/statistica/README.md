# Incertezza del rendimento relativo dei 118 modelli

Astra Pro, **nessuna delle 118 configurazioni ha un limite inferiore simultaneo positivo per il rendimento medio relativo** sul 2023–2025, né contro il PAC proprio né contro il PAC globale. Il risultato vale con blocchi di tre e di sei mesi. Si tratta di una verifica esplorativa registrata **dopo** aver visto i saldi della validazione storica. Le sette regole destinate al monitoraggio erano già scelte. [Protocollo datato](prereg.json) · [Limiti per tutte le configurazioni](limiti.json)

| Regola | PAC di confronto | Media log osservata al mese | Limite inferiore, blocchi di 3 mesi | Limite inferiore, blocchi di 6 mesi |
|---|---|---:|---:|---:|
| ETH-ema_cross-1 | ETH | +0,31% | −5,74% | −4,64% |
| ETH-ema_cross-1 | Globale | +1,22% | −4,83% | −3,74% |
| M15-turnover-ETH-ema_cross-1 | ETH | −0,27% | −6,32% | −5,23% |
| M15-turnover-ETH-ema_cross-1 | Globale | +0,64% | −5,41% | −4,32% |

Per la figlia ETH con conferma su tre sedute, il saldo finale con versamenti supera il PAC ETH, mentre la media del rendimento log relativo mensile è negativa. I versamenti investiti in mesi diversi hanno peso diverso sul saldo finale. La media log attribuisce pari peso a ciascun mese. I limiti sono espressi in unità logaritmiche, moltiplicate per cento. Il JSON include anche l’equivalente composto annuo.

## Calcolo

Ogni conto riparte il 1° gennaio 2023 con 10.000 USD. Dalla seconda mensilità riceve 500 USD il primo giorno. Per ciascun mese si divide il NAV finale per il NAV di fine mese precedente più l’apporto all’inizio del mese, quindi si prende il logaritmo. Gennaio 2023 usa il capitale iniziale come denominatore. Dal rendimento log della strategia si sottrae quello del corrispondente PAC. Le serie ricomposte per anno e sul triennio coincidono con i TWR del motore entro **6,56 × 10⁻¹¹** in unità di rendimento. Questo scarto comprende l’arrotondamento dei NAV pubblicati al milionesimo di USD.

Il bootstrap circolare usa gli stessi mesi estratti per le 236 serie, così da conservare la dipendenza tra strategie e benchmark. Per ciascuna delle 4.999 repliche calcola il massimo delle 236 deviazioni centrate delle medie. Il percentile empirico unilaterale 95%, arrotondato al valore superiore, è pari a **6,051% log/mese** con blocchi di tre mesi e **4,958%** con blocchi di sei. Questo margine assoluto comune viene sottratto da ciascuna media osservata. Le configurazioni più volatili possono ampliare i limiti anche per gli altri asset. L’interpretazione dipende dalla rappresentatività dei soli 36 mesi e dalla dipendenza temporale approssimata dai blocchi. Un limite negativo lascia aperta l’incertezza sul segno del vero rendimento relativo.

La serie finale contiene esattamente 36 osservazioni per confronto e tutti i 21 lotti originari. Un secondo calcolo sui conteggi delle frequenze mensili ha riprodotto i massimi per tutte le repliche delle due lunghezze con scarto massimo **3,47 × 10⁻¹⁷**. Per la replica dal clone con Python e NumPy, eseguire dalla radice:

```sh
OPENBLAS_NUM_THREADS=1 python3 risultati/MULTI-01/statistica/calcola.py | cmp - risultati/MULTI-01/statistica/limiti.json
```

Il confronto byte per byte richiede anche la versione NumPy indicata nel JSON. Il file conserva sia gli hash dei lotti di input sia gli hash degli indici ricampionati. [Codice della replica](calcola.py)
