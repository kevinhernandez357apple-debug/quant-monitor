# G090-CTRL-NOSPREAD-LF · Rientro dopo normalizzazione dello spread a New York

[Tutte le configurazioni](../README.md)

Controllo diagnostico della famiglia **Intraday e sessioni**. Intervallo **H1**, direzione **LF**.

Ore 10 NY feriali. La H1 precedente delle 09 deve avere primo e ultimo tick entro due minuti dai bordi e un close midpoint sotto il suo open. Devono esistere 20 precedenti barre 09 fresche in 45 giorni. Long entro le 11. Target zero dalle 12 NY alla prima quotazione disponibile, come G090.

**Parametri** control = no_spread, parent_params = {'spread_multiple': 1.25}

## Confronto principale

Saldo finale **77.666,55 USD**, PAC **167.500,24 USD**, differenza **−89.833,70 USD**. Il conto supera il PAC in **4 dei 15 anni richiesti**. Drawdown massimo **56,21%**.

**Anni persi o pari** 2011, 2012, 2014, 2016, 2017, 2018, 2019, 2020, 2023, 2024, 2025. **Peggior scarto annuale** −54,08 punti percentuali.

| Anno | Copertura | TWR strategia | TWR PAC | Δ punti % | Saldo strategia USD | Saldo PAC USD | Apporti nel periodo USD | Esecuzioni strategia |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2010 | Parziale | −0,18% | 14,95% | −15,13 | 13.517,77 | 15.304,85 | 3.500,00 | 56 |
| 2011 | Intero | −5,85% | 4,31% | −10,16 | 18.388,66 | 21.842,80 | 6.000,00 | 202 |
| 2012 | Intero | −0,64% | 1,83% | −2,47 | 24.115,29 | 28.120,44 | 6.000,00 | 272 |
| 2013 | Intero | −7,20% | −30,94% | 23,74 | 28.223,11 | 24.400,59 | 6.000,00 | 284 |
| 2014 | Intero | −14,78% | −6,60% | −8,18 | 29.415,16 | 28.329,72 | 6.000,00 | 270 |
| 2015 | Intero | −7,83% | −14,40% | 6,57 | 32.803,03 | 29.600,53 | 6.000,00 | 292 |
| 2016 | Intero | −5,31% | 2,92% | −8,22 | 36.809,34 | 35.895,69 | 6.000,00 | 240 |
| 2017 | Intero | −4,05% | 7,57% | −11,62 | 41.169,32 | 44.686,02 | 6.000,00 | 276 |
| 2018 | Intero | −7,60% | −6,28% | −1,32 | 43.828,53 | 47.800,80 | 6.000,00 | 244 |
| 2019 | Intero | −3,33% | 12,34% | −15,67 | 48.220,89 | 60.122,61 | 6.000,00 | 268 |
| 2020 | Intero | −9,08% | 18,67% | −27,74 | 49.563,41 | 77.720,01 | 6.000,00 | 244 |
| 2021 | Intero | −1,04% | −8,32% | 7,28 | 55.030,61 | 77.198,01 | 6.000,00 | 254 |
| 2022 | Intero | 1,83% | −5,16% | 6,99 | 62.129,15 | 79.161,78 | 6.000,00 | 238 |
| 2023 | Intero | −0,08% | 7,49% | −7,57 | 67.993,64 | 91.320,72 | 6.000,00 | 152 |
| 2024 | Intero | −1,58% | 20,70% | −22,27 | 72.822,56 | 116.764,42 | 6.000,00 | 264 |
| 2025 | Intero | 1,81% | 55,90% | −54,08 | 80.265,61 | 189.696,43 | 6.000,00 | 236 |
| 2026 | Parziale | −9,94% | −14,19% | 4,25 | 77.666,55 | 167.500,24 | 5.500,00 | 112 |

## Costi, rischio e versamenti

I tre scenari di costo sono applicati a ciascun conto con 500 USD al mese e con zero apporti successivi al capitale iniziale di 10.000 USD. Il finanziamento è un’ipotesi del modello.

| Scenario | Apporto mensile USD | Saldo strategia USD | Saldo PAC USD | Δ USD | Anni vinti | Peggior Δ annuo pp | Drawdown | Esposizione media assoluta |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 77.666,55 | 167.500,24 | −89.833,70 | 4 | −54,08 | 56,21% | 2,64% |
| Base | 0 | 5.078,24 | 19.560,81 | −14.482,57 | 5 | −96,51 | 51,11% | 2,31% |
| Avverso | 500 | 59.753,79 | 223.100,80 | −163.347,02 | 3 | −61,14 | 78,76% | 2,63% |
| Avverso | 0 | 2.981,09 | 26.777,22 | −23.796,13 | 4 | −72,32 | 71,20% | 2,00% |
| Finanziamento zero | 500 | 77.666,55 | 272.096,38 | −194.429,83 | 4 | −62,03 | 56,21% | 2,64% |
| Finanziamento zero | 0 | 5.078,24 | 31.599,56 | −26.521,32 | 4 | −61,55 | 51,11% | 2,31% |

| Scenario | Apporto mensile USD | Spread e maggiorazioni USD | Commissioni USD | Slippage USD | Finanziamento USD | Esecuzioni |
| --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 20.361,79 | 4.951,90 | 4.951,90 | 0,00 | 3904 |
| Base | 0 | 3.273,99 | 764,00 | 764,00 | 0,00 | 3900 |
| Avverso | 500 | 24.573,79 | 7.928,80 | 15.857,60 | 0,00 | 3904 |
| Avverso | 0 | 3.659,04 | 1.119,40 | 2.238,80 | 0,00 | 3584 |
| Finanziamento zero | 500 | 20.361,79 | 4.951,90 | 4.951,90 | 0,00 | 3904 |
| Finanziamento zero | 0 | 3.273,99 | 764,00 | 764,00 | 0,00 | 3900 |

## Scarto annuale sul PAC nei sei confronti

Differenza di TWR in punti percentuali per ciascun anno civile.

| Scenario | Apporto mensile USD | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | −10,16 | −2,47 | 23,74 | −8,18 | 6,57 | −8,22 | −11,62 | −1,32 | −15,67 | −27,74 | 7,28 | 6,99 | −7,57 | −22,27 | −54,08 |
| Base | 0 | −10,25 | −2,45 | 28,05 | −5,61 | 12,01 | −8,96 | −15,59 | 3,16 | −24,32 | −38,46 | 11,57 | 10,86 | −14,84 | −40,24 | −96,51 |
| Avverso | 500 | −17,88 | −10,31 | 15,69 | −16,69 | −2,47 | −16,89 | −20,47 | −8,92 | −23,87 | −35,05 | 0,60 | 0,38 | −13,12 | −29,10 | −61,14 |
| Avverso | 0 | −16,59 | −10,42 | 17,94 | −15,50 | 1,16 | −15,79 | −20,29 | −7,82 | −24,69 | −36,59 | 3,48 | 1,40 | −14,71 | −33,89 | −72,32 |
| Finanziamento zero | 500 | −16,23 | −7,62 | 20,13 | −13,14 | 2,23 | −13,61 | −17,00 | −6,11 | −21,45 | −33,93 | 2,46 | 2,12 | −13,05 | −28,44 | −62,03 |
| Finanziamento zero | 0 | −15,41 | −7,43 | 19,93 | −12,41 | 2,07 | −13,17 | −16,40 | −5,21 | −20,19 | −31,22 | 2,09 | 2,19 | −12,81 | −26,86 | −61,55 |

Esecuzione `04c14eb1666f408a724adb31` · versione `b39a7e65e58521020d37`.

## File della prova

[Risultato originale](../jobs/04c14eb1666f408a724adb31/result.json) · [Sei registri di curve e operazioni](../jobs/04c14eb1666f408a724adb31/) · [Specifica congelata](../specs/04c14eb1666f408a724adb31.json) · [Codice della versione](../versions/b39a7e65e58521020d37/lean/gold/)
