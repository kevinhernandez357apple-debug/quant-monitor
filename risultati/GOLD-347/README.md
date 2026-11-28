# Lotti 27–28 · checkpoint 347

Osservazione 2026-11-28T13:59:45.721487+00:00. 16 job aggiuntivi, ciascuno nei sei scenari. Il conteggio cumulativo sale da 331 a 347 configurazioni e da 1.986 a 2.082 confronti. Il servizio riferisce **idle**. Nella transazione risultano 0 pendenti pronti, 0 attivi, 5 bloccati sui dati e 1 sospesi.

Dal 21 maggio 2010 al 13 novembre 2026, nel caso base con capitale iniziale di 10.000 USD e versamenti di 500 USD mensili, l’incremento registra 2 configurazioni sopra il PAC sul saldo, 14 sotto e 0 pari. Il totale cumulativo registra 77 sopra, 270 sotto e 0 pari. Le promozioni economiche nella base sono 0. La finestra annuale comprende 2011–2025.

## Decisione sulle cinque griglie

Prima di un solo approfondimento fuori griglia richiedere DD EOD ≤35% nel base con e senza apporti, anni vinti non inferiori al genitore in entrambi, almeno +1 pp nel peggior eccesso annuale base-500, peggior eccesso con apporti non inferiore al genitore di oltre 1 pp in avverso e neutro, attriti di esecuzione base-500 ≤110% del genitore (tolleranza 0,01 USD). Se nessuno soddisfa le condizioni chiudere questa griglia; continuare solo con una domanda differente. Eventuali superstiti richiedono replica indipendente e il protocollo annuale originale.

| Griglia | Varianti o controlli | Superstiti della griglia | Decisione |
|---|---:|---|---|
| G131 | 2 | 0 | Chiudere la griglia esaurita. Per proseguire occorre una domanda diversa. |
| G132 | 4 | 0 | Chiudere la griglia esaurita. Per proseguire occorre una domanda diversa. |
| G133 | 4 | 0 | Chiudere la griglia esaurita. Per proseguire occorre una domanda diversa. |
| G134 | 4 | 0 | Chiudere la griglia esaurita. Per proseguire occorre una domanda diversa. |
| G135 | 2 | 0 | Chiudere la griglia esaurita. Per proseguire occorre una domanda diversa. |

## Confronti con i genitori

Le differenze nei peggiori eccessi annuali indicano, in punti percentuali, il peggior eccesso sul PAC del figlio meno quello del genitore. Le due colonne DD si riferiscono al figlio e misurano il drawdown a fine giornata con e senza flussi. Gli anni sono vinti contro il PAC. Gli attriti includono spread osservato, maggiorazione di spread, commissioni e slippage.

| Figlio | Genitore | DD base 500 / 0 | Anni base 500 figlio/genitore | Anni base 0 figlio/genitore | Δ peggiore base 500 | Δ peggiore avverso 500 | Δ peggiore neutro 500 | Attriti base 500 figlio/genitore USD | Criteri mancati |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| [G131-01-LF](jobs/4402189024e25363cb235540/result.json) | G114-04-LF | 26.51% / 23.97% | 6/11 | 7/7 | -29.78 | -32.53 | -34.25 | 324.63/484.25 | wins_base-500, worst_base_500, worst_adverse-500, worst_neutral-500 |
| [G132-01-LS](jobs/78202796acbb1b17ef834710/result.json) | G125-02-LS | 68.23% / 64.73% | 6/7 | 5/5 | +30.92 | +33.95 | +30.67 | 25841.24/31689.58 | dd_base-500, wins_base-500, dd_base-0 |
| [G132-02-LS](jobs/a439afd5fe8b7d52f0417155/result.json) | G125-04-LS | 46.38% / 45.27% | 5/5 | 6/6 | +32.58 | +35.36 | +32.59 | 33493.59/39894.98 | dd_base-500, dd_base-0 |
| [G133-01-LS](jobs/9fbed3f3232ac31a168e80ed/result.json) | G124-02-LS | 70.63% / 65.87% | 4/4 | 5/5 | -9.33 | -9.29 | -9.34 | 46368.85/47587.67 | dd_base-500, dd_base-0, worst_base_500, worst_adverse-500, worst_neutral-500 |
| [G133-02-LS](jobs/67d34d3c5554c390f9be38a8/result.json) | G124-04-LS | 65.43% / 61.07% | 4/3 | 5/5 | -8.83 | -8.87 | -8.85 | 38706.92/40170.57 | dd_base-500, dd_base-0, worst_base_500, worst_adverse-500, worst_neutral-500 |
| [G134-01-LF](jobs/a5d3812984629aa62aa99af3/result.json) | G123-01-LF | 8.98% / 8.42% | 6/7 | 6/7 | +1.14 | +1.12 | +1.00 | 1201.67/2320.94 | wins_base-500, wins_base-0 |
| [G134-02-LF](jobs/ace7e58257667a2dce022986/result.json) | G123-03-LF | 10.70% / 9.40% | 6/7 | 6/7 | +0.00 | +0.00 | -0.00 | 302.96/824.31 | wins_base-500, wins_base-0, worst_base_500 |
| [G135-01-LS](jobs/e170d6b17b95867649231fd3/result.json) | G126-02-LS | 54.39% / 48.94% | 6/6 | 6/6 | -1.31 | -1.53 | -1.16 | 2918.40/3406.31 | dd_base-500, dd_base-0, worst_base_500, worst_adverse-500, worst_neutral-500 |
| [G131-02-LF](jobs/6da6f60d49db88e2fbe2c4b2/result.json) | G114-04-LF | 39.38% / 34.59% | 7/11 | 7/7 | -15.29 | -16.38 | -17.48 | 421.18/484.25 | dd_base-500, wins_base-500, worst_base_500, worst_adverse-500, worst_neutral-500 |
| [G132-03-LS](jobs/1b4be9140d037433a9955233/result.json) | G125-02-LS | 67.32% / 64.13% | 7/7 | 5/5 | +35.07 | +37.85 | +34.59 | 25308.14/31689.58 | dd_base-500, dd_base-0 |
| [G132-04-LS](jobs/528a5f4e8f6bc886eb9289c2/result.json) | G125-04-LS | 42.66% / 41.51% | 5/5 | 5/6 | +36.63 | +40.02 | +36.75 | 32873.41/39894.98 | dd_base-500, dd_base-0, wins_base-0 |
| [G133-03-LS](jobs/b2f5170a41ba150e042465f2/result.json) | G124-02-LS | 62.66% / 59.11% | 4/4 | 5/5 | -6.54 | -6.44 | -6.55 | 48350.18/47587.67 | dd_base-500, dd_base-0, worst_base_500, worst_adverse-500, worst_neutral-500 |
| [G133-04-LS](jobs/ece7b818e2d98d2b7a5da8fd/result.json) | G124-04-LS | 56.49% / 51.13% | 4/3 | 5/5 | -3.47 | -3.47 | -3.47 | 40264.01/40170.57 | dd_base-500, dd_base-0, worst_base_500, worst_adverse-500, worst_neutral-500 |
| [G134-03-LF](jobs/4700b3077abbc48fb083d1f4/result.json) | G123-01-LF | 6.51% / 5.38% | 6/7 | 6/7 | +0.00 | -0.01 | -0.14 | 440.69/2320.94 | wins_base-500, wins_base-0, worst_base_500 |
| [G134-04-LF](jobs/d60131f23f40e0558f799c4c/result.json) | G123-03-LF | 4.68% / 3.75% | 6/7 | 6/7 | -0.00 | +0.00 | -0.00 | 152.10/824.31 | wins_base-500, wins_base-0, worst_base_500 |
| [G135-02-LS](jobs/6c222188188c0d14c8bc6921/result.json) | G126-04-LS | 60.17% / 57.22% | 8/5 | 6/6 | -0.83 | -0.81 | -1.31 | 1477.08/1584.83 | dd_base-500, dd_base-0, worst_base_500, worst_neutral-500 |

[Tutti i risultati e i criteri sui sei scenari](criteri-e-risultati.json) · [Manifest con impronte](manifest.json) · [Specifiche](specs/) · [Registro del preparatore](registro/) · [Versione congelata](versions/) · [Checkpoint precedente](../GOLD-331/manifest.json) · [Programma di verifica](../../lean/gold/review_347.py)
