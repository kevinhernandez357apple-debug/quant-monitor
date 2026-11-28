# G103-CTRL-STD-01-LF · Controllo std di G103-01-LF

Famiglia C. Tipo `paired_control`. Gruppo E, lotto 8.

Ingresso sotto media delle precedenti n chiusure meno z deviazioni standard di popolazione. Nessun ingresso a scala nulla. Uscita al recupero della media mobile precedente o alla quinta D1. D1 UTC feriale con almeno 12 H1 osservate. Decisione alla mezzanotte successiva, esecuzione GOLD sulla prima apertura feriale ammissibile. Target positivi validi 72 ore dalla prima data feriale; flat in attesa della prima opportunità. Si ripetono anche i target uguali a ogni revisione.

**Parametri** `{"holding": 5, "statistic": "std", "window": 20, "z": 2}`

Controllo appaiato: G103-01-LF.

| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| base-500 | 112.946,55 | 167.500,24 | -54.553,69 | 7 | 2011, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -47,06 | 37,73% | 251 | 12,80% | 12.027.584,56 |
| base-0 | 7.959,68 | 19.560,81 | -11.601,12 | 7 | 2011, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -90,02 | 35,09% | 243 | 11,39% | 1.620.945,75 |
| adverse-500 | 113.943,69 | 223.100,80 | -109.157,11 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -51,74 | 37,29% | 249 | 12,80% | 12.083.477,58 |
| adverse-0 | 8.242,00 | 26.777,22 | -18.535,22 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -64,87 | 34,88% | 243 | 11,43% | 1.636.741,68 |
| neutral-500 | 118.975,93 | 272.096,38 | -153.120,45 | 4 | 2011, 2012, 2014, 2016, 2017, 2019, 2020, 2022, 2023, 2024, 2025 | -54,77 | 34,20% | 248 | 12,82% | 12.464.401,48 |
| neutral-0 | 8.631,38 | 31.599,56 | -22.968,18 | 4 | 2011, 2012, 2014, 2016, 2017, 2019, 2020, 2022, 2023, 2024, 2025 | -55,35 | 32,71% | 239 | 11,56% | 1.690.154,43 |

| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |
|---|---|---:|---:|---:|
| 2010 | Parziale/incompleto | 1,40% | 14,95% | -13,55 |
| 2011 | Intero | -13,99% | 4,31% | -18,30 |
| 2012 | Intero | 2,31% | 1,83% | 0,48 |
| 2013 | Intero | -7,33% | -30,94% | 23,61 |
| 2014 | Intero | -3,25% | -6,60% | 3,35 |
| 2015 | Intero | -4,66% | -14,40% | 9,74 |
| 2016 | Intero | -8,47% | 2,92% | -11,39 |
| 2017 | Intero | -6,76% | 7,57% | -14,33 |
| 2018 | Intero | 0,86% | -6,28% | 7,14 |
| 2019 | Intero | 1,79% | 12,34% | -10,55 |
| 2020 | Intero | -2,25% | 18,67% | -20,92 |
| 2021 | Intero | 8,35% | -8,32% | 16,67 |
| 2022 | Intero | -2,01% | -5,16% | 3,15 |
| 2023 | Intero | -5,13% | 7,49% | -12,61 |
| 2024 | Intero | 4,00% | 20,70% | -16,70 |
| 2025 | Intero | 8,84% | 55,90% | -47,06 |
| 2026 | Parziale/incompleto | 5,28% | -14,19% | 19,48 |

Anni non superati: [2011, 2016, 2017, 2019, 2020, 2023, 2024, 2025]. Anni mancanti/incompleti: []. Differenza saldo USD -54553.69. Vincolo rischio fallito.

[Risultato e costi](../jobs/f3f7c00ecd862f1b1e984390/result.json) · [Sei ledger](../jobs/f3f7c00ecd862f1b1e984390/) · [Specifica](../specs/f3f7c00ecd862f1b1e984390.json) · [Codice congelato](../versions/def0b166d7692e733601/lean/gold/) · [Indice](../README.md)
