# G101-CTRL-MEAN-03-LF · Controllo mean di G101-03-LF

Famiglia A. Tipo `paired_control`. Gruppo C, lotto 8.

Alla stessa revisione usa la media aritmetica degli stessi rendimenti log, long se positiva. Revisione il lunedì 00:00 UTC o il primo giorno lun–ven del mese alle 00:00 UTC. Ultima D1 disponibile prima del confine. Se mancano quotazioni attendere la prima H1 feriale osservata nel periodo; alla nuova settimana/mese ricalcolare dalla nuova informazione.

**Parametri** `{"frequency": "weekly", "statistic": "mean", "window": 126}`

Controllo appaiato: G101-03-LF.

| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| base-500 | 193.991,56 | 167.500,24 | 26.491,32 | 8 | 2012, 2014, 2017, 2020, 2022, 2023, 2024 | -9,74 | 31,06% | 99 | 63,58% | 3.538.124,28 |
| base-0 | 21.094,03 | 19.560,81 | 1.533,23 | 6 | 2012, 2014, 2017, 2019, 2020, 2022, 2023, 2024, 2025 | -43,58 | 29,66% | 64 | 60,69% | 674.563,41 |
| adverse-500 | 233.796,04 | 223.100,80 | 10.695,24 | 7 | 2012, 2014, 2017, 2020, 2021, 2022, 2023, 2025 | -10,15 | 28,26% | 103 | 63,58% | 3.875.141,62 |
| adverse-0 | 27.684,19 | 26.777,22 | 906,97 | 4 | 2011, 2012, 2014, 2017, 2019, 2020, 2021, 2022, 2023, 2024, 2025 | -19,55 | 27,86% | 63 | 61,06% | 779.563,48 |
| neutral-500 | 270.917,13 | 272.096,38 | -1.179,25 | 4 | 2011, 2012, 2014, 2017, 2019, 2020, 2021, 2022, 2023, 2024, 2025 | -10,56 | 26,47% | 95 | 63,64% | 4.168.953,65 |
| neutral-0 | 35.797,19 | 31.599,56 | 4.197,63 | 5 | 2011, 2012, 2014, 2017, 2020, 2021, 2022, 2023, 2024, 2025 | -9,72 | 26,47% | 60 | 62,38% | 861.672,62 |

| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |
|---|---|---:|---:|---:|
| 2010 | Parziale/incompleto | 15,26% | 14,95% | 0,32 |
| 2011 | Intero | 4,51% | 4,31% | 0,20 |
| 2012 | Intero | 0,73% | 1,83% | -1,10 |
| 2013 | Intero | -3,70% | -30,94% | 27,24 |
| 2014 | Intero | -8,78% | -6,60% | -2,18 |
| 2015 | Intero | -0,40% | -14,40% | 14,00 |
| 2016 | Intero | 6,49% | 2,92% | 3,57 |
| 2017 | Intero | 1,30% | 7,57% | -6,27 |
| 2018 | Intero | -2,22% | -6,28% | 4,06 |
| 2019 | Intero | 12,48% | 12,34% | 0,14 |
| 2020 | Intero | 8,92% | 18,67% | -9,74 |
| 2021 | Intero | -8,11% | -8,32% | 0,21 |
| 2022 | Intero | -10,79% | -5,16% | -5,63 |
| 2023 | Intero | 5,12% | 7,49% | -2,36 |
| 2024 | Intero | 20,63% | 20,70% | -0,07 |
| 2025 | Intero | 55,98% | 55,90% | 0,08 |
| 2026 | Parziale/incompleto | -2,86% | -14,19% | 11,33 |

Anni non superati: [2012, 2014, 2017, 2020, 2022, 2023, 2024]. Anni mancanti/incompleti: []. Differenza saldo USD 26491.32. Vincolo rischio superato.

[Risultato e costi](../jobs/3fe30d0a4507aba20157327f/result.json) · [Sei ledger](../jobs/3fe30d0a4507aba20157327f/) · [Specifica](../specs/3fe30d0a4507aba20157327f.json) · [Codice congelato](../versions/def0b166d7692e733601/lean/gold/) · [Indice](../README.md)
