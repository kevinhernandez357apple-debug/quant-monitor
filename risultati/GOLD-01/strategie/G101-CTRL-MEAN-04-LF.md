# G101-CTRL-MEAN-04-LF · Controllo mean di G101-04-LF

Famiglia A. Tipo `paired_control`. Gruppo C, lotto 8.

Alla stessa revisione usa la media aritmetica degli stessi rendimenti log, long se positiva. Revisione il lunedì 00:00 UTC o il primo giorno lun–ven del mese alle 00:00 UTC. Ultima D1 disponibile prima del confine. Se mancano quotazioni attendere la prima H1 feriale osservata nel periodo; alla nuova settimana/mese ricalcolare dalla nuova informazione.

**Parametri** `{"frequency": "monthly", "statistic": "mean", "window": 126}`

Controllo appaiato: G101-04-LF.

| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| base-500 | 178.194,56 | 167.500,24 | 10.694,32 | 7 | 2012, 2017, 2018, 2021, 2022, 2023, 2024, 2025 | -9,70 | 32,32% | 51 | 60,97% | 2.081.125,80 |
| base-0 | 20.317,06 | 19.560,81 | 756,25 | 7 | 2011, 2012, 2017, 2019, 2020, 2023, 2024, 2025 | -44,14 | 29,96% | 36 | 57,73% | 383.052,22 |
| adverse-500 | 214.258,89 | 223.100,80 | -8.841,92 | 5 | 2011, 2012, 2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025 | -11,22 | 28,23% | 55 | 61,06% | 2.285.480,77 |
| adverse-0 | 25.141,14 | 26.777,22 | -1.636,08 | 4 | 2011, 2012, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025 | -17,13 | 27,22% | 35 | 58,08% | 424.275,28 |
| neutral-500 | 247.188,42 | 272.096,38 | -24.907,96 | 8 | 2012, 2017, 2018, 2019, 2021, 2022, 2023 | -12,54 | 27,35% | 64 | 61,12% | 2.496.926,72 |
| neutral-0 | 32.599,78 | 31.599,56 | 1.000,22 | 5 | 2012, 2017, 2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025 | -12,00 | 27,17% | 32 | 59,95% | 483.398,43 |

| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |
|---|---|---:|---:|---:|
| 2010 | Parziale/incompleto | 10,97% | 14,95% | -3,98 |
| 2011 | Intero | 5,23% | 4,31% | 0,92 |
| 2012 | Intero | 0,08% | 1,83% | -1,75 |
| 2013 | Intero | -6,13% | -30,94% | 24,81 |
| 2014 | Intero | 1,92% | -6,60% | 8,52 |
| 2015 | Intero | 0,36% | -14,40% | 14,76 |
| 2016 | Intero | 9,76% | 2,92% | 6,84 |
| 2017 | Intero | -2,13% | 7,57% | -9,70 |
| 2018 | Intero | -6,45% | -6,28% | -0,17 |
| 2019 | Intero | 12,46% | 12,34% | 0,12 |
| 2020 | Intero | 18,82% | 18,67% | 0,15 |
| 2021 | Intero | -12,30% | -8,32% | -3,98 |
| 2022 | Intero | -8,80% | -5,16% | -3,64 |
| 2023 | Intero | -2,02% | 7,49% | -9,51 |
| 2024 | Intero | 20,60% | 20,70% | -0,10 |
| 2025 | Intero | 55,68% | 55,90% | -0,22 |
| 2026 | Parziale/incompleto | -8,94% | -14,19% | 5,26 |

Anni non superati: [2012, 2017, 2018, 2021, 2022, 2023, 2024, 2025]. Anni mancanti/incompleti: []. Differenza saldo USD 10694.32. Vincolo rischio superato.

[Risultato e costi](../jobs/a29d7be3d3275415f1ee6f70/result.json) · [Sei ledger](../jobs/a29d7be3d3275415f1ee6f70/) · [Specifica](../specs/a29d7be3d3275415f1ee6f70.json) · [Codice congelato](../versions/def0b166d7692e733601/lean/gold/) · [Indice](../README.md)
