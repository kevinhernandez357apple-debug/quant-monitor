# G101-CTRL-MEAN-01-LF · Controllo mean di G101-01-LF

Famiglia A. Tipo `paired_control`. Gruppo C, lotto 8.

Alla stessa revisione usa la media aritmetica degli stessi rendimenti log, long se positiva. Revisione il lunedì 00:00 UTC o il primo giorno lun–ven del mese alle 00:00 UTC. Ultima D1 disponibile prima del confine. Se mancano quotazioni attendere la prima H1 feriale osservata nel periodo; alla nuova settimana/mese ricalcolare dalla nuova informazione.

**Parametri** `{"frequency": "weekly", "statistic": "mean", "window": 63}`

Controllo appaiato: G101-01-LF.

| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| base-500 | 172.018,20 | 167.500,24 | 4.517,96 | 7 | 2012, 2014, 2017, 2019, 2020, 2022, 2023, 2025 | -8,95 | 39,38% | 128 | 59,46% | 5.204.332,96 |
| base-0 | 16.032,59 | 19.560,81 | -3.528,22 | 6 | 2012, 2014, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -53,08 | 39,04% | 92 | 56,22% | 904.782,68 |
| adverse-500 | 203.286,66 | 223.100,80 | -19.814,14 | 5 | 2012, 2014, 2016, 2017, 2019, 2020, 2021, 2022, 2023, 2025 | -10,11 | 37,55% | 118 | 59,52% | 5.696.648,59 |
| adverse-0 | 21.536,13 | 26.777,22 | -5.241,09 | 4 | 2012, 2014, 2016, 2017, 2019, 2020, 2021, 2022, 2023, 2024, 2025 | -26,66 | 36,30% | 92 | 56,47% | 1.020.260,17 |
| neutral-500 | 231.517,77 | 272.096,38 | -40.578,61 | 5 | 2012, 2014, 2016, 2017, 2019, 2020, 2021, 2022, 2023, 2025 | -10,96 | 34,92% | 117 | 59,46% | 6.190.906,84 |
| neutral-0 | 26.449,53 | 31.599,56 | -5.150,03 | 4 | 2012, 2014, 2015, 2016, 2017, 2019, 2020, 2021, 2022, 2023, 2025 | -14,59 | 35,12% | 88 | 57,54% | 1.157.124,67 |

| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |
|---|---|---:|---:|---:|
| 2010 | Parziale/incompleto | 13,73% | 14,95% | -1,22 |
| 2011 | Intero | 13,16% | 4,31% | 8,85 |
| 2012 | Intero | -0,83% | 1,83% | -2,66 |
| 2013 | Intero | -12,26% | -30,94% | 18,68 |
| 2014 | Intero | -12,57% | -6,60% | -5,97 |
| 2015 | Intero | -11,23% | -14,40% | 3,17 |
| 2016 | Intero | 3,71% | 2,92% | 0,79 |
| 2017 | Intero | -1,38% | 7,57% | -8,95 |
| 2018 | Intero | 3,32% | -6,28% | 9,60 |
| 2019 | Intero | 7,08% | 12,34% | -5,25 |
| 2020 | Intero | 16,09% | 18,67% | -2,58 |
| 2021 | Intero | -7,41% | -8,32% | 0,91 |
| 2022 | Intero | -5,24% | -5,16% | -0,08 |
| 2023 | Intero | 3,86% | 7,49% | -3,62 |
| 2024 | Intero | 21,02% | 20,70% | 0,32 |
| 2025 | Intero | 47,28% | 55,90% | -8,61 |
| 2026 | Parziale/incompleto | -8,19% | -14,19% | 6,01 |

Anni non superati: [2012, 2014, 2017, 2019, 2020, 2022, 2023, 2025]. Anni mancanti/incompleti: []. Differenza saldo USD 4517.96. Vincolo rischio fallito.

[Risultato e costi](../jobs/006ed0da057b171a9194bf3d/result.json) · [Sei ledger](../jobs/006ed0da057b171a9194bf3d/) · [Specifica](../specs/006ed0da057b171a9194bf3d.json) · [Codice congelato](../versions/def0b166d7692e733601/lean/gold/) · [Indice](../README.md)
