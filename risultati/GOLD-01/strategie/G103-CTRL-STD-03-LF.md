# G103-CTRL-STD-03-LF · Controllo std di G103-03-LF

Famiglia C. Tipo `paired_control`. Gruppo E, lotto 8.

Ingresso sotto media delle precedenti n chiusure meno z deviazioni standard di popolazione. Nessun ingresso a scala nulla. Uscita al recupero della media mobile precedente o alla quinta D1. D1 UTC feriale con almeno 12 H1 osservate. Decisione alla mezzanotte successiva, esecuzione GOLD sulla prima apertura feriale ammissibile. Target positivi validi 72 ore dalla prima data feriale; flat in attesa della prima opportunità. Si ripetono anche i target uguali a ogni revisione.

**Parametri** `{"holding": 5, "statistic": "std", "window": 60, "z": 2}`

Controllo appaiato: G103-03-LF.

| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| base-500 | 110.153,92 | 167.500,24 | -57.346,32 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -55,90 | 19,64% | 149 | 8,35% | 7.318.053,44 |
| base-0 | 9.716,80 | 19.560,81 | -9.844,01 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -97,93 | 18,30% | 144 | 7,91% | 1.276.305,98 |
| adverse-500 | 110.867,40 | 223.100,80 | -112.233,41 | 5 | 2011, 2012, 2016, 2017, 2019, 2020, 2022, 2023, 2024, 2025 | -60,57 | 19,28% | 153 | 8,36% | 7.357.358,57 |
| adverse-0 | 9.803,85 | 26.777,22 | -16.973,37 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -72,70 | 17,95% | 144 | 7,88% | 1.276.305,98 |
| neutral-500 | 113.820,60 | 272.096,38 | -158.275,78 | 5 | 2011, 2012, 2016, 2017, 2019, 2020, 2022, 2023, 2024, 2025 | -63,85 | 16,39% | 149 | 8,36% | 7.515.949,09 |
| neutral-0 | 10.301,97 | 31.599,56 | -21.297,59 | 5 | 2011, 2012, 2016, 2017, 2019, 2020, 2022, 2023, 2024, 2025 | -62,97 | 15,61% | 144 | 7,80% | 1.292.730,83 |

| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |
|---|---|---:|---:|---:|
| 2010 | Parziale/incompleto | 2,01% | 14,95% | -12,94 |
| 2011 | Intero | 2,42% | 4,31% | -1,88 |
| 2012 | Intero | 0,57% | 1,83% | -1,26 |
| 2013 | Intero | -8,69% | -30,94% | 22,25 |
| 2014 | Intero | -0,53% | -6,60% | 6,07 |
| 2015 | Intero | -3,16% | -14,40% | 11,24 |
| 2016 | Intero | -5,22% | 2,92% | -8,14 |
| 2017 | Intero | 1,64% | 7,57% | -5,93 |
| 2018 | Intero | -0,69% | -6,28% | 5,59 |
| 2019 | Intero | -0,40% | 12,34% | -12,73 |
| 2020 | Intero | 8,99% | 18,67% | -9,68 |
| 2021 | Intero | 2,76% | -8,32% | 11,08 |
| 2022 | Intero | -3,02% | -5,16% | 2,14 |
| 2023 | Intero | -1,31% | 7,49% | -8,80 |
| 2024 | Intero | -0,00% | 20,70% | -20,70 |
| 2025 | Intero | -0,00% | 55,90% | -55,90 |
| 2026 | Parziale/incompleto | 1,97% | -14,19% | 16,16 |

Anni non superati: [2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025]. Anni mancanti/incompleti: []. Differenza saldo USD -57346.32. Vincolo rischio superato.

[Risultato e costi](../jobs/9400831a7b1f0d2b5912ab73/result.json) · [Sei ledger](../jobs/9400831a7b1f0d2b5912ab73/) · [Specifica](../specs/9400831a7b1f0d2b5912ab73.json) · [Codice congelato](../versions/def0b166d7692e733601/lean/gold/) · [Indice](../README.md)
