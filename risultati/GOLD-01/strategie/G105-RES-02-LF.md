# G105-RES-02-LF · Durata della fase sotto il massimo mobile

Famiglia I. Tipo `reserve_variant`. Gruppo G, lotto 5.

Stato iniziale 100% dall’inizio del segnale. Ogni D1 dopo n chiusure osservate usa il massimo delle precedenti n esclusa la corrente. Conta chiusure consecutive strettamente inferiori al rispettivo massimo mobile; una chiusura uguale o superiore azzera il contatore. Alla soglia riduci al 50% e memorizza il massimo di riferimento di quel giorno. Mantieni 50% fino alla prima chiusura almeno pari al massimo memorizzato anche se successivamente esce dalla finestra. Al recupero ripristina 100%, azzera il contatore e riprendi i confronti mobili dal giorno seguente. D1 UTC feriale con almeno 12 H1 osservate. Decisione alla mezzanotte successiva, esecuzione GOLD sulla prima apertura feriale ammissibile. Target positivi validi 72 ore dalla prima data feriale; flat in attesa della prima opportunità. Si ripetono anche i target uguali a ogni revisione.

**Parametri** `{"duration": 10, "window": 63}`

Controllo appaiato: G105-01-LF.

| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| base-500 | 160.056,42 | 167.500,24 | -7.443,82 | 7 | 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -20,03 | 30,94% | 316 | 53,96% | 2.180.082,53 |
| base-0 | 16.184,48 | 19.560,81 | -3.376,32 | 7 | 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -69,62 | 29,54% | 114 | 48,18% | 390.206,38 |
| adverse-500 | 186.811,05 | 223.100,80 | -36.289,75 | 7 | 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -21,81 | 27,23% | 340 | 54,06% | 2.440.483,86 |
| adverse-0 | 19.367,86 | 26.777,22 | -7.409,36 | 7 | 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -37,93 | 24,53% | 81 | 49,30% | 359.744,86 |
| neutral-500 | 208.190,20 | 272.096,38 | -63.906,18 | 7 | 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -22,70 | 23,86% | 328 | 54,03% | 2.627.032,84 |
| neutral-0 | 24.559,40 | 31.599,56 | -7.040,16 | 7 | 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -26,80 | 20,14% | 164 | 49,11% | 577.678,93 |

| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |
|---|---|---:|---:|---:|
| 2010 | Parziale/incompleto | 7,22% | 14,95% | -7,73 |
| 2011 | Intero | 11,76% | 4,31% | 7,46 |
| 2012 | Intero | 1,78% | 1,83% | -0,05 |
| 2013 | Intero | -15,95% | -30,94% | 14,99 |
| 2014 | Intero | -2,95% | -6,60% | 3,65 |
| 2015 | Intero | -7,46% | -14,40% | 6,94 |
| 2016 | Intero | 2,09% | 2,92% | -0,83 |
| 2017 | Intero | 3,75% | 7,57% | -3,82 |
| 2018 | Intero | -3,01% | -6,28% | 3,27 |
| 2019 | Intero | 6,13% | 12,34% | -6,21 |
| 2020 | Intero | 9,22% | 18,67% | -9,45 |
| 2021 | Intero | -3,78% | -8,32% | 4,53 |
| 2022 | Intero | -2,38% | -5,16% | 2,78 |
| 2023 | Intero | 0,81% | 7,49% | -6,67 |
| 2024 | Intero | 10,47% | 20,70% | -10,23 |
| 2025 | Intero | 35,87% | 55,90% | -20,03 |
| 2026 | Parziale/incompleto | 1,02% | -14,19% | 15,21 |

Anni non superati: [2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025]. Anni mancanti/incompleti: []. Differenza saldo USD -7443.82. Vincolo rischio superato.

[Risultato e costi](../jobs/c76af1d3f4105854a257c2d1/result.json) · [Sei ledger](../jobs/c76af1d3f4105854a257c2d1/) · [Specifica](../specs/c76af1d3f4105854a257c2d1.json) · [Codice congelato](../versions/def0b166d7692e733601/lean/gold/) · [Indice](../README.md)
