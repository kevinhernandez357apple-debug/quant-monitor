# Copertura delle regole crypto con tariffa per volume

Questo registro completa le celle mancanti della matrice SWING-TIER al capitale di 10.000 USD, zero apporti, ipotesi di prezzo base e cap per ordine dello 0,25% del volume M1. Ci sono 78 conti e 78 curve su due finestre. I PAC necessari come confronti rimangono disponibili in ciascuna raccolta. Insieme ai conti della [prima verifica per volume](../SWING-TIER/README.md) si ottengono **44 identità distinte per finestra** su ETH e BTC D1/H4, compresi quattro passivi associati ai rispettivi timeframe. La deduplica usa asset, timeframe, regola, costi, date e capitale.

| Periodo | Criterio | Risultato osservato | Netto annuo | PAC del prodotto | DD giornaliero |
|---|---|---|---:|---:|---:|
| 2020–2025 | Massimo incluse alternative passive | PAC ETH | 67,45% | 67,45% | 79,33% |
| 2020–2025 | Massimo attivo | ETH D1 media EMA e breakout | 64,28% | 67,45% | 65,78% |
| 2020–2025 | Massimo con DD ≤35% | ETH D1 EMA con volatilità controllata | 28,21% | 67,45% | 29,02% |
| 2017–30/09/2026 | Massimo | ETH H4 EMA16/64 | 90,83% | 75,63% | 59,90% |
| 2017–30/09/2026 | Massimo con DD ≤35% | ETH D1 EMA con volatilità controllata | 36,93% | 75,63% | 28,92% |

Entrambe le finestre erano state osservate nella ricerca. La contabilità usa le soglie del tariffario Kraken corrente sul volume mobilitato nei trenta giorni precedenti. L'implementazione a commissione fissa riproduce il saldo dei 78 conti originari con scarto nullo. I diversi scenari tariffari rappresentano controlli dello stesso segnale.

[Specifiche](prereg.json) · [Risultati](accounts.json.gz) · [Curve ricostruite](curves.json.gz) · [Ricevuta](ricevuta.json). Per riprodurre usare `python3 -m lean.ciclo07.swing_tier_grid`. I conti con ulteriori importi, apporti e livelli di stress per le finaliste sono nella [verifica principale](../SWING-TIER/README.md).

### Costi per fase

I [registri giornalieri aggregati per regime](costi-regimi.json.gz) coprono ogni curva esportata. Per ogni fase sono riportati eseguiti, controvalore, commissioni, costo di esecuzione simulato o conversione, custodia, scarto firmato rispetto al prezzo di riferimento e variazione della riserva di liquidazione. I primi costi sono addebiti effettivi del modello. Lo scarto di prezzo è già incorporato negli eseguiti e la riserva è una stima per chiudere il conto. I costi di tutte le fasi si riconciliano con quelli dell’intero conto, con scarto inferiore a 0,000001 USD. Riproduzione con `python3 -m lean.ciclo07.swing_regime_costs`.
