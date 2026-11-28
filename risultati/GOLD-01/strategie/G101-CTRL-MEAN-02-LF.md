# G101-CTRL-MEAN-02-LF · Controllo mean di G101-02-LF

Famiglia A. Tipo `paired_control`. Gruppo C, lotto 8.

Alla stessa revisione usa la media aritmetica degli stessi rendimenti log, long se positiva. Revisione il lunedì 00:00 UTC o il primo giorno lun–ven del mese alle 00:00 UTC. Ultima D1 disponibile prima del confine. Se mancano quotazioni attendere la prima H1 feriale osservata nel periodo; alla nuova settimana/mese ricalcolare dalla nuova informazione.

**Parametri** `{"frequency": "monthly", "statistic": "mean", "window": 63}`

Controllo appaiato: G101-02-LF.

| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| base-500 | 193.024,82 | 167.500,24 | 25.524,58 | 6 | 2012, 2014, 2015, 2016, 2017, 2019, 2020, 2023, 2025 | -15,12 | 49,05% | 62 | 57,53% | 2.601.463,54 |
| base-0 | 16.359,79 | 19.560,81 | -3.201,02 | 6 | 2012, 2014, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -62,75 | 47,72% | 55 | 53,61% | 460.455,34 |
| adverse-500 | 227.294,01 | 223.100,80 | 4.193,20 | 6 | 2012, 2014, 2015, 2016, 2017, 2019, 2020, 2023, 2025 | -15,91 | 45,19% | 72 | 57,53% | 2.851.164,45 |
| adverse-0 | 21.271,62 | 26.777,22 | -5.505,60 | 6 | 2012, 2014, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -33,38 | 43,81% | 51 | 54,17% | 504.373,03 |
| neutral-500 | 255.253,49 | 272.096,38 | -16.842,89 | 4 | 2012, 2014, 2015, 2016, 2017, 2019, 2020, 2021, 2023, 2024, 2025 | -16,99 | 42,92% | 76 | 57,49% | 3.054.646,93 |
| neutral-0 | 25.051,72 | 31.599,56 | -6.547,84 | 4 | 2012, 2014, 2015, 2016, 2017, 2019, 2020, 2021, 2023, 2024, 2025 | -21,91 | 41,70% | 50 | 54,16% | 539.357,82 |

| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |
|---|---|---:|---:|---:|
| 2010 | Parziale/incompleto | 13,00% | 14,95% | -1,95 |
| 2011 | Intero | 11,68% | 4,31% | 7,37 |
| 2012 | Intero | -5,60% | 1,83% | -7,43 |
| 2013 | Intero | -6,95% | -30,94% | 23,99 |
| 2014 | Intero | -17,05% | -6,60% | -10,45 |
| 2015 | Intero | -14,69% | -14,40% | -0,29 |
| 2016 | Intero | -4,89% | 2,92% | -7,81 |
| 2017 | Intero | -3,27% | 7,57% | -10,85 |
| 2018 | Intero | 3,91% | -6,28% | 10,19 |
| 2019 | Intero | 7,03% | 12,34% | -5,31 |
| 2020 | Intero | 18,23% | 18,67% | -0,43 |
| 2021 | Intero | -6,11% | -8,32% | 2,21 |
| 2022 | Intero | 0,81% | -5,16% | 5,97 |
| 2023 | Intero | 5,83% | 7,49% | -1,66 |
| 2024 | Intero | 20,85% | 20,70% | 0,15 |
| 2025 | Intero | 40,78% | 55,90% | -15,12 |
| 2026 | Parziale/incompleto | 5,38% | -14,19% | 19,57 |

Anni non superati: [2012, 2014, 2015, 2016, 2017, 2019, 2020, 2023, 2025]. Anni mancanti/incompleti: []. Differenza saldo USD 25524.58. Vincolo rischio fallito.

[Risultato e costi](../jobs/099f79e7b3b7381971966877/result.json) · [Sei ledger](../jobs/099f79e7b3b7381971966877/) · [Specifica](../specs/099f79e7b3b7381971966877.json) · [Codice congelato](../versions/def0b166d7692e733601/lean/gold/) · [Indice](../README.md)
