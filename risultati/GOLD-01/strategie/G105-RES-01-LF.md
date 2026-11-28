# G105-RES-01-LF · Durata della fase sotto il massimo mobile

Famiglia I. Tipo `reserve_variant`. Gruppo G, lotto 4.

Stato iniziale 100% dall’inizio del segnale. Ogni D1 dopo n chiusure osservate usa il massimo delle precedenti n esclusa la corrente. Conta chiusure consecutive strettamente inferiori al rispettivo massimo mobile; una chiusura uguale o superiore azzera il contatore. Alla soglia riduci al 50% e memorizza il massimo di riferimento di quel giorno. Mantieni 50% fino alla prima chiusura almeno pari al massimo memorizzato anche se successivamente esce dalla finestra. Al recupero ripristina 100%, azzera il contatore e riprendi i confronti mobili dal giorno seguente. D1 UTC feriale con almeno 12 H1 osservate. Decisione alla mezzanotte successiva, esecuzione GOLD sulla prima apertura feriale ammissibile. Target positivi validi 72 ore dalla prima data feriale; flat in attesa della prima opportunità. Si ripetono anche i target uguali a ogni revisione.

**Parametri** `{"duration": 30, "window": 63}`

Controllo appaiato: G105-01-LF.

| Scenario | Saldo USD | PAC USD | Differenza USD | Anni vinti | Anni persi o pari | Peggior scarto pp | Drawdown | Esecuzioni | Esposizione media | Turnover USD |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|
| base-500 | 181.863,20 | 167.500,24 | 14.362,95 | 7 | 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -12,20 | 35,91% | 291 | 57,32% | 1.580.255,01 |
| base-0 | 17.807,45 | 19.560,81 | -1.753,35 | 7 | 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -58,00 | 33,90% | 96 | 51,35% | 267.298,92 |
| adverse-500 | 216.004,53 | 223.100,80 | -7.096,27 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -12,95 | 30,56% | 313 | 57,51% | 1.803.378,58 |
| adverse-0 | 21.776,83 | 26.777,22 | -5.000,39 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -27,98 | 30,06% | 35 | 53,50% | 201.693,18 |
| neutral-500 | 241.751,38 | 272.096,38 | -30.345,00 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -13,56 | 28,67% | 338 | 57,58% | 1.959.161,73 |
| neutral-0 | 27.203,51 | 31.599,56 | -4.396,05 | 6 | 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025 | -14,17 | 26,76% | 80 | 52,29% | 289.465,02 |

| Anno | Copertura | TWR strategia | TWR PAC | Differenza pp |
|---|---|---:|---:|---:|
| 2010 | Parziale/incompleto | 11,04% | 14,95% | -3,91 |
| 2011 | Intero | 6,10% | 4,31% | 1,79 |
| 2012 | Intero | 0,74% | 1,83% | -1,09 |
| 2013 | Intero | -15,88% | -30,94% | 15,06 |
| 2014 | Intero | -2,92% | -6,60% | 3,68 |
| 2015 | Intero | -7,12% | -14,40% | 7,28 |
| 2016 | Intero | 1,94% | 2,92% | -0,98 |
| 2017 | Intero | 3,79% | 7,57% | -3,78 |
| 2018 | Intero | -2,95% | -6,28% | 3,34 |
| 2019 | Intero | 6,16% | 12,34% | -6,18 |
| 2020 | Intero | 8,85% | 18,67% | -9,81 |
| 2021 | Intero | -3,78% | -8,32% | 4,53 |
| 2022 | Intero | -2,38% | -5,16% | 2,78 |
| 2023 | Intero | 2,21% | 7,49% | -5,27 |
| 2024 | Intero | 18,43% | 20,70% | -2,26 |
| 2025 | Intero | 43,70% | 55,90% | -12,20 |
| 2026 | Parziale/incompleto | 1,57% | -14,19% | 15,76 |

Anni non superati: [2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025]. Anni mancanti/incompleti: []. Differenza saldo USD 14362.95. Vincolo rischio fallito.

[Risultato e costi](../jobs/996e7a5bb1cd20d70a421455/result.json) · [Sei ledger](../jobs/996e7a5bb1cd20d70a421455/) · [Specifica](../specs/996e7a5bb1cd20d70a421455.json) · [Codice congelato](../versions/def0b166d7692e733601/lean/gold/) · [Indice](../README.md)
