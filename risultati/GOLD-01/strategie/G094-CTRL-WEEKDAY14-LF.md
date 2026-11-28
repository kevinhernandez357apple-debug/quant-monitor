# G094-CTRL-WEEKDAY14-LF · Finestra londinese di fine mese

[Tutte le configurazioni](../README.md)

Controllo diagnostico della famiglia **Calendario**. Intervallo **H1**, direzione **LF**.

Alle 14 Londra nei giorni lun–ven, target long, ingresso valido un&#x27;ora. Flat dalle 16 Londra alla prima quotazione disponibile.

**Parametri** control = all_weekdays, parent_params = {'entry_london_hour': 14}

## Confronto principale

Saldo finale **48.918,81 USD**, PAC **167.500,24 USD**, differenza **−118.581,43 USD**. Il conto supera il PAC in **3 dei 15 anni richiesti**. Drawdown massimo **86,50%**.

**Anni persi o pari** 2011, 2012, 2014, 2016, 2017, 2018, 2019, 2020, 2021, 2023, 2024, 2025. **Peggior scarto annuale** −66,52 punti percentuali.

| Anno | Copertura | TWR strategia | TWR PAC | Δ punti % | Saldo strategia USD | Saldo PAC USD | Apporti nel periodo USD | Esecuzioni strategia |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2010 | Parziale | −17,63% | 14,95% | −32,58 | 11.372,93 | 15.304,85 | 3.500,00 | 320 |
| 2011 | Intero | −19,85% | 4,31% | −24,15 | 14.197,67 | 21.842,80 | 6.000,00 | 518 |
| 2012 | Intero | 1,13% | 1,83% | −0,70 | 20.188,07 | 28.120,44 | 6.000,00 | 518 |
| 2013 | Intero | −19,90% | −30,94% | 11,04 | 21.601,33 | 24.400,59 | 6.000,00 | 518 |
| 2014 | Intero | −12,08% | −6,60% | −5,48 | 24.463,41 | 28.329,72 | 6.000,00 | 514 |
| 2015 | Intero | −12,96% | −14,40% | 1,44 | 26.994,57 | 29.600,53 | 6.000,00 | 518 |
| 2016 | Intero | −14,08% | 2,92% | −17,00 | 28.373,49 | 35.895,69 | 6.000,00 | 516 |
| 2017 | Intero | −12,60% | 7,57% | −20,17 | 30.331,69 | 44.686,02 | 6.000,00 | 514 |
| 2018 | Intero | −10,76% | −6,28% | −4,48 | 32.768,88 | 47.800,80 | 6.000,00 | 516 |
| 2019 | Intero | −8,58% | 12,34% | −20,92 | 35.709,57 | 60.122,61 | 6.000,00 | 516 |
| 2020 | Intero | −8,84% | 18,67% | −27,50 | 38.176,25 | 77.720,01 | 6.000,00 | 514 |
| 2021 | Intero | −11,29% | −8,32% | −2,98 | 39.491,19 | 77.198,01 | 6.000,00 | 514 |
| 2022 | Intero | −0,79% | −5,16% | 4,37 | 45.154,53 | 79.161,78 | 6.000,00 | 516 |
| 2023 | Intero | −7,38% | 7,49% | −14,86 | 47.597,93 | 91.320,72 | 6.000,00 | 412 |
| 2024 | Intero | −6,02% | 20,70% | −26,72 | 50.502,21 | 116.764,42 | 6.000,00 | 518 |
| 2025 | Intero | −10,63% | 55,90% | −66,52 | 50.660,28 | 189.696,43 | 6.000,00 | 516 |
| 2026 | Parziale | −13,57% | −14,19% | 0,62 | 48.918,81 | 167.500,24 | 5.500,00 | 450 |

## Costi, rischio e versamenti

I tre scenari di costo sono applicati a ciascun conto con 500 USD al mese e con zero apporti successivi al capitale iniziale di 10.000 USD. Il finanziamento è un’ipotesi del modello.

| Scenario | Apporto mensile USD | Saldo strategia USD | Saldo PAC USD | Δ USD | Anni vinti | Peggior Δ annuo pp | Drawdown | Esposizione media assoluta |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 48.918,81 | 167.500,24 | −118.581,43 | 3 | −66,52 | 86,50% | 5,69% |
| Base | 0 | 2.231,91 | 19.560,81 | −17.328,90 | 5 | −97,93 | 77,82% | 4,01% |
| Avverso | 500 | 32.849,61 | 223.100,80 | −190.251,19 | 1 | −75,86 | 97,09% | 5,63% |
| Avverso | 0 | 1.419,96 | 26.777,22 | −25.357,26 | 3 | −72,70 | 85,97% | 2,62% |
| Finanziamento zero | 500 | 48.932,08 | 272.096,38 | −223.164,30 | 1 | −74,46 | 86,50% | 5,69% |
| Finanziamento zero | 0 | 2.231,91 | 31.599,56 | −29.367,65 | 1 | −62,97 | 77,82% | 4,01% |

| Scenario | Apporto mensile USD | Spread e maggiorazioni USD | Commissioni USD | Slippage USD | Finanziamento USD | Esecuzioni |
| --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 33.167,75 | 7.799,10 | 7.799,10 | 6,98 | 8408 |
| Base | 0 | 4.218,74 | 944,50 | 944,50 | 0,00 | 7050 |
| Avverso | 500 | 35.098,61 | 10.936,20 | 21.872,40 | 1,86 | 8408 |
| Avverso | 0 | 3.942,26 | 1.123,00 | 2.246,00 | 0,00 | 4720 |
| Finanziamento zero | 500 | 33.168,28 | 7.799,20 | 7.799,20 | 0,00 | 8408 |
| Finanziamento zero | 0 | 4.218,74 | 944,50 | 944,50 | 0,00 | 7050 |

## Scarto annuale sul PAC nei sei confronti

Differenza di TWR in punti percentuali per ciascun anno civile.

| Scenario | Apporto mensile USD | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | −24,15 | −0,70 | 11,04 | −5,48 | 1,44 | −17,00 | −20,17 | −4,48 | −20,92 | −27,50 | −2,98 | 4,37 | −14,86 | −26,72 | −66,52 |
| Base | 0 | −23,52 | −0,33 | 16,27 | −3,74 | 9,33 | −17,45 | −21,41 | 1,06 | −29,10 | −37,36 | 4,81 | 8,35 | −20,94 | −42,45 | −97,93 |
| Avverso | 500 | −35,62 | −12,54 | 0,36 | −18,76 | −11,35 | −30,24 | −32,71 | −16,88 | −32,66 | −38,83 | −12,55 | −6,26 | −23,49 | −36,04 | −75,86 |
| Avverso | 0 | −32,64 | −12,61 | 2,36 | −13,98 | −7,23 | −20,65 | −27,06 | −12,18 | −26,85 | −26,10 | 6,27 | 2,66 | −13,19 | −29,84 | −72,70 |
| Finanziamento zero | 500 | −30,23 | −5,85 | 7,44 | −10,45 | −2,89 | −22,39 | −25,55 | −9,27 | −26,70 | −33,69 | −7,79 | −0,50 | −20,34 | −32,89 | −74,46 |
| Finanziamento zero | 0 | −28,67 | −5,31 | 8,15 | −10,54 | −0,61 | −21,65 | −22,22 | −7,31 | −24,97 | −30,12 | −4,67 | −0,32 | −18,91 | −29,07 | −62,97 |

Esecuzione `93fafac5f847722a27fde1cd` · versione `b39a7e65e58521020d37`.

## File della prova

[Risultato originale](../jobs/93fafac5f847722a27fde1cd/result.json) · [Sei registri di curve e operazioni](../jobs/93fafac5f847722a27fde1cd/) · [Specifica congelata](../specs/93fafac5f847722a27fde1cd.json) · [Codice della versione](../versions/b39a7e65e58521020d37/lean/gold/)
