# G103-CTRL-STD-02-LF · Controllo std di G103-02-LF

Famiglia C. Tipo `paired_control`. Gruppo E, lotto 8.

Ingresso sotto media delle precedenti n chiusure meno z deviazioni standard di popolazione. Nessun ingresso a scala nulla. Uscita al recupero della media mobile precedente o alla quinta D1. D1 UTC feriale con almeno 12 H1 osservate. Decisione alla mezzanotte successiva, esecuzione GOLD sulla prima apertura feriale ammissibile. Target positivi validi 72 ore dalla prima data feriale; flat in attesa della prima opportunità. Si ripetono anche i target uguali a ogni revisione.

**Parametri** `{"holding": 5, "statistic": "std", "window": 20, "z": 3}`

Controllo appaiato: G103-02-LF.

| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| base-500 | 95.475,80 | 167.500,24 | -72.024,44 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -55,90 | 30,52% | 88 | 4,94% | 4.392.946,17 |
| base-0 | 7.399,40 | 19.560,81 | -12.161,40 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -97,93 | 28,07% | 86 | 4,47% | 632.653,90 |
| adverse-500 | 95.927,10 | 223.100,80 | -127.173,70 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -60,57 | 30,07% | 87 | 4,93% | 4.392.951,41 |
| adverse-0 | 7.448,75 | 26.777,22 | -19.328,47 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -72,70 | 27,64% | 86 | 4,46% | 632.653,90 |
| neutral-500 | 97.207,70 | 272.096,38 | -174.888,68 | 5 | 2011, 2012, 2016, 2017, 2019, 2020, 2022, 2023, 2024, 2025 | -63,85 | 28,06% | 89 | 4,93% | 4.451.094,64 |
| neutral-0 | 7.737,28 | 31.599,56 | -23.862,28 | 5 | 2011, 2012, 2016, 2017, 2019, 2020, 2022, 2023, 2024, 2025 | -62,97 | 24,90% | 86 | 4,42% | 637.888,12 |

| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |
|---|---|---:|---:|---:|
| 2010 | Parziale/incompleto | 0,00% | 14,95% | -14,95 |
| 2011 | Intero | -2,71% | 4,31% | -7,01 |
| 2012 | Intero | -4,48% | 1,83% | -6,31 |
| 2013 | Intero | -8,46% | -30,94% | 22,48 |
| 2014 | Intero | -1,56% | -6,60% | 5,04 |
| 2015 | Intero | -3,85% | -14,40% | 10,55 |
| 2016 | Intero | -3,16% | 2,92% | -6,07 |
| 2017 | Intero | 2,41% | 7,57% | -5,16 |
| 2018 | Intero | 1,20% | -6,28% | 7,48 |
| 2019 | Intero | 0,42% | 12,34% | -11,92 |
| 2020 | Intero | -4,51% | 18,67% | -23,17 |
| 2021 | Intero | 0,75% | -8,32% | 9,06 |
| 2022 | Intero | -2,10% | -5,16% | 3,06 |
| 2023 | Intero | -3,43% | 7,49% | -10,92 |
| 2024 | Intero | 2,78% | 20,70% | -17,92 |
| 2025 | Intero | -0,00% | 55,90% | -55,90 |
| 2026 | Parziale/incompleto | -4,44% | -14,19% | 9,75 |

Anni non superati: [2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025]. Anni mancanti/incompleti: []. Differenza saldo USD -72024.44. Vincolo rischio superato.

[Risultato e costi](../jobs/f89d56042146b1f4453b7426/result.json) · [Sei ledger](../jobs/f89d56042146b1f4453b7426/) · [Specifica](../specs/f89d56042146b1f4453b7426.json) · [Codice congelato](../versions/def0b166d7692e733601/lean/gold/) · [Indice](../README.md)
