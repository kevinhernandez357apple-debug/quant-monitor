# G103-CTRL-STD-04-LF · Controllo std di G103-04-LF

Famiglia C. Tipo `paired_control`. Gruppo E, lotto 8.

Ingresso sotto media delle precedenti n chiusure meno z deviazioni standard di popolazione. Nessun ingresso a scala nulla. Uscita al recupero della media mobile precedente o alla quinta D1. D1 UTC feriale con almeno 12 H1 osservate. Decisione alla mezzanotte successiva, esecuzione GOLD sulla prima apertura feriale ammissibile. Target positivi validi 72 ore dalla prima data feriale; flat in attesa della prima opportunità. Si ripetono anche i target uguali a ogni revisione.

**Parametri** `{"holding": 5, "statistic": "std", "window": 60, "z": 3}`

Controllo appaiato: G103-04-LF.

| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| base-500 | 112.263,93 | 167.500,24 | -55.236,32 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -55,90 | 9,59% | 20 | 1,15% | 1.114.310,71 |
| base-0 | 9.904,81 | 19.560,81 | -9.656,00 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -97,93 | 8,93% | 20 | 1,08% | 176.715,49 |
| adverse-500 | 112.388,08 | 223.100,80 | -110.712,72 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -60,57 | 9,55% | 20 | 1,15% | 1.114.310,71 |
| adverse-0 | 9.921,04 | 26.777,22 | -16.856,18 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -72,70 | 8,82% | 20 | 1,08% | 176.715,49 |
| neutral-500 | 112.833,24 | 272.096,38 | -159.263,14 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -63,85 | 9,48% | 20 | 1,16% | 1.123.034,20 |
| neutral-0 | 9.992,93 | 31.599,56 | -21.606,63 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -62,97 | 8,76% | 20 | 1,08% | 176.715,49 |

| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |
|---|---|---:|---:|---:|
| 2010 | Parziale/incompleto | 0,00% | 14,95% | -14,95 |
| 2011 | Intero | 0,00% | 4,31% | -4,31 |
| 2012 | Intero | 0,00% | 1,83% | -1,83 |
| 2013 | Intero | -3,64% | -30,94% | 27,30 |
| 2014 | Intero | -1,12% | -6,60% | 5,48 |
| 2015 | Intero | -0,46% | -14,40% | 13,94 |
| 2016 | Intero | -1,20% | 2,92% | -4,11 |
| 2017 | Intero | 1,33% | 7,57% | -6,25 |
| 2018 | Intero | -0,00% | -6,28% | 6,28 |
| 2019 | Intero | 0,00% | 12,34% | -12,34 |
| 2020 | Intero | 0,98% | 18,67% | -17,69 |
| 2021 | Intero | -1,91% | -8,32% | 6,41 |
| 2022 | Intero | 0,00% | -5,16% | 5,16 |
| 2023 | Intero | 0,05% | 7,49% | -7,43 |
| 2024 | Intero | -0,00% | 20,70% | -20,70 |
| 2025 | Intero | -0,00% | 55,90% | -55,90 |
| 2026 | Parziale/incompleto | 5,14% | -14,19% | 19,33 |

Anni non superati: [2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025]. Anni mancanti/incompleti: []. Differenza saldo USD -55236.32. Vincolo rischio superato.

[Risultato e costi](../jobs/17bba4f13097a141c3481ce7/result.json) · [Sei ledger](../jobs/17bba4f13097a141c3481ce7/) · [Specifica](../specs/17bba4f13097a141c3481ce7.json) · [Codice congelato](../versions/def0b166d7692e733601/lean/gold/) · [Indice](../README.md)
