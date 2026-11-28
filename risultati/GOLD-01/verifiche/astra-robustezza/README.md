# Sensibilità delle esecuzioni GOLD-01

I segnali restano quelli H1/D1 congelati. Lo stress posticipa di 3.600 secondi il primo istante ammissibile della strategia e conserva la scadenza originale. Il PAC riceve e investe i versamenti ai suoi orari originari. Il confronto M15 usa lo stesso feed HistData. Il drawdown mantiene la frequenza giornaliera del protocollo.

[Criterio congelato prima della valutazione](prereg.json)

La configurazione selezionata è **G104-02-LF**. Ha migliorato l’eccesso annuale del controllo G022-01-LF in 14 anni su 15 sia nel caso base sia a finanziamento zero con versamenti. Soglia di otto anni raggiunta. Il confronto resta post-selezione.

[Tutte le 40 posizioni e i controlli, con parametri e differenze annuali](ranking.json)

## G088-01-LF

Periodo 2010-05-21 – 2026-11-13, 10.000 USD iniziali e 500 USD mensili nella tabella. Il file JSON include anche i conti senza apporti e i quindici eccessi annuali, il sizing verificato e la riconciliazione dei due conti in tutti i 24 casi. [Risultati e verifiche](G088-01-LF.json)

| Esecuzione | Scenario | Eccesso finale USD | Anni sopra PAC | Drawdown EOD | Esecuzioni | Quota top 3 anni positivi |
|---|---|---:|---:|---:|---:|---:|
| H1-lag0 | base-500 | 22750.29 | 9/15 | 28.57% | 82 | 83.54% |
| H1-lag0 | adverse-500 | 970.71 | 7/15 | 27.81% | 82 | 96.01% |
| H1-lag0 | neutral-500 | -19139.25 | 5/15 | 27.36% | 81 | 98.43% |
| H1-lag3600 | base-500 | 21679.88 | 9/15 | 28.69% | 82 | 84.02% |
| H1-lag3600 | adverse-500 | -28.30 | 7/15 | 27.90% | 79 | 96.50% |
| H1-lag3600 | neutral-500 | -20106.59 | 4/15 | 27.19% | 83 | 98.81% |
| M15-lag0 | base-500 | 22977.51 | 9/15 | 28.57% | 82 | 83.54% |
| M15-lag0 | adverse-500 | 1234.72 | 7/15 | 27.81% | 82 | 96.02% |
| M15-lag0 | neutral-500 | -18873.61 | 5/15 | 27.36% | 81 | 98.42% |
| M15-lag3600 | base-500 | 21679.88 | 9/15 | 28.69% | 82 | 84.02% |
| M15-lag3600 | adverse-500 | -28.30 | 7/15 | 27.90% | 79 | 96.50% |
| M15-lag3600 | neutral-500 | -20106.59 | 4/15 | 27.19% | 83 | 98.81% |

## G104-02-LF

Periodo 2010-05-21 – 2026-11-13, 10.000 USD iniziali e 500 USD mensili nella tabella. Il file JSON include anche i conti senza apporti e i quindici eccessi annuali, il sizing verificato e la riconciliazione dei due conti in tutti i 24 casi. [Risultati e verifiche](G104-02-LF.json)

| Esecuzione | Scenario | Eccesso finale USD | Anni sopra PAC | Drawdown EOD | Esecuzioni | Quota top 3 anni positivi |
|---|---|---:|---:|---:|---:|---:|
| H1-lag0 | base-500 | -60856.09 | 6/15 | 9.35% | 234 | 76.91% |
| H1-lag0 | adverse-500 | -118693.81 | 6/15 | 12.44% | 234 | 86.91% |
| H1-lag0 | neutral-500 | -165442.18 | 5/15 | 9.34% | 234 | 93.92% |
| H1-lag3600 | base-500 | -63444.37 | 6/15 | 10.30% | 234 | 76.94% |
| H1-lag3600 | adverse-500 | -121158.15 | 6/15 | 13.65% | 234 | 86.87% |
| H1-lag3600 | neutral-500 | -167960.21 | 6/15 | 10.24% | 234 | 94.51% |
| M15-lag0 | base-500 | -60856.09 | 6/15 | 9.35% | 234 | 76.91% |
| M15-lag0 | adverse-500 | -118693.81 | 6/15 | 12.44% | 234 | 86.91% |
| M15-lag0 | neutral-500 | -165442.18 | 5/15 | 9.34% | 234 | 93.92% |
| M15-lag3600 | base-500 | -63444.37 | 6/15 | 10.30% | 234 | 76.94% |
| M15-lag3600 | adverse-500 | -121158.15 | 6/15 | 13.65% | 234 | 86.87% |
| M15-lag3600 | neutral-500 | -167960.21 | 6/15 | 10.24% | 234 | 94.51% |

Il motore congelato calcola i due conti. Un controllo separato ricalcola le quantità eseguibili, compresi i target con quantità aggiuntiva zero, i flussi, il finanziamento e ogni valutazione giornaliera. La replica a risoluzione più fine cambia le aperture osservate ammissibili e preserva il calendario dei segnali. I risultati quantificano la sensibilità su uno storico già osservato.
