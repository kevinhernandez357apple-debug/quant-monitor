# GOLD-01 · Strategie sull’oro e PAC

<!-- gold-astra:inizio -->
Snapshot UTC **2026-11-28T13:08:01+00:00**. **251 configurazioni concluse**, 1506 scenari. Nello scenario base con versamenti, **51** saldi finali sopra il PAC, **200** sotto e **0** pari. Il criterio economico annuale e di rischio nello scenario base è superato da **0** configurazioni.

I due conti partono da 10.000 USD il 21 maggio 2010 e rimangono aperti fino al 13 novembre 2026. Il confronto sul saldo primario include 500 USD al mese. Gli anni completi di valutazione sono 2011–2025. Le sei combinazioni di costo e versamento sono esecuzioni della stessa regola. L’archivio conserva risultati positivi e scarti.

[Stato della coda e reintegri](verifiche/astra/stato-export.json) · [Matrice di copertura](verifiche/astra/matrice-copertura.json) · [Inferenza cumulativa](inferenza.json) · [Sopra il PAC](sopra.md) · [Sotto il PAC](sotto.md) · [Pari](pari.md) · [Cinque lotti misti e tranche successive](verifiche/astra/lotti/) · [Confronto con i controlli](verifiche/astra/confronti-appaiati.md) · [Controlli G088 e G097](verifiche/astra-controlli/README.md) · [Stress M15 e ritardo](verifiche/astra-robustezza/README.md). [Finanziamento storico](../GOLD-FUNDING-01/README.md) · [Report HTML](report.html).

[Checkpoint 139](checkpoint-139/README.md) · [Checkpoint 219](checkpoint-219/README.md).
<!-- gold-astra:fine -->

## Checkpoint storico di 139 configurazioni

**21 configurazioni hanno chiuso sopra il PAC, 118 sotto e nessuna alla pari. Nessuna delle 139 ha superato il PAC in tutti i 15 anni mantenendo il rischio richiesto.**

| Classifica | Configurazioni | Criterio |
| --- | --- | --- |
| [Sopra il PAC](checkpoint-139/sopra.md) | 21 | Saldo finale maggiore del PAC |
| [Sotto il PAC](checkpoint-139/sotto.md) | 118 | Saldo finale minore del PAC |
| [Saldo pari](checkpoint-139/pari.md) | 0 | Saldo finale uguale al PAC |

Seleziona una configurazione nella classifica per vedere i rendimenti netti di strategia e PAC anno per anno, gli anni persi, il drawdown, le operazioni e i costi. La scheda confronta sei scenari di finanziamento, costi e versamenti.

## Conti e periodi

Ricerca su XAU/USD, conto in USD e capitale iniziale di 10.000 USD. Nello scenario principale ciascun conto riceve altri 500 USD al mese per 198 mesi, per un capitale versato di 109.000 USD. Il PAC simulato sullo stesso CFD oro arriva a **167.500,24 USD**. Il conto rimane aperto dal 21 maggio 2010 al 13 novembre 2026. Il confronto annuale usa le 15 annualità complete 2011–2025. Il TWR misura il rendimento al netto dell’effetto temporale dei versamenti.

Il requisito richiede una sola regola sul conto continuo, un rendimento netto superiore al PAC in ciascun anno completo, un saldo finale superiore nello scenario con versamenti, drawdown massimo del 35% e superamento dei controlli di copertura e rischio. Il finanziamento dello scenario base è simulato al 5% annuo long e al 2% short. Tassi diversi possono cambiare l’ordine e il segno dei saldi relativi.

## Famiglie testate

| Famiglia | Meccanismo | Configurazioni eseguite | Sopra sul saldo | Sotto sul saldo |
| --- | --- | --- | --- | --- |
| A | Trend e persistenza | 23 | 10 | 13 |
| B | Breakout e continuazione | 18 | 0 | 18 |
| C | Ritorno alla media | 15 | 0 | 15 |
| D | Intraday e sessioni | 23 | 0 | 23 |
| E | Regimi | 14 | 2 | 12 |
| F | Calendario | 12 | 0 | 12 |
| G | Informazioni esterne | 3 | 0 | 3 |
| H | Modelli predittivi | 10 | 1 | 9 |
| I | PAC e allocazione | 21 | 8 | 13 |

Il totale include il checkpoint iniziale di 107 configurazioni, il lotto di 24 varianti, quattro approfondimenti e quattro controlli diagnostici successivi. La classificazione riguarda il saldo nello scenario base con versamenti. Le altre cinque simulazioni di ciascuna configurazione misurano la sensibilità della stessa regola. Il campione storico è già stato utilizzato nella ricerca; nessuna candidata ha superato la selezione per la conferma prospettica.
