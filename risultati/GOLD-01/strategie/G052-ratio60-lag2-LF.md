# G052-ratio60-lag2-LF · Oro e argento

[Tutte le configurazioni](../README.md)

Configurazione della famiglia **Informazioni esterne**. Intervallo **D1**, direzione **LF**.

Ore 16:00 UTC nei feriali. Usare log(mid XAU/mid XAG) solo con le due ultime quotazioni H1 delle 15 UTC nell&#x27;ultimo minuto della barra. Long sul riattraversamento rialzista del quartile inferiore empirico delle 60 osservazioni precedenti mentre z&lt;0; uscita a z&gt;=0 o dopo 10 osservazioni. Sorgente D+3 alle 00 UTC, ritardo minimo 56 ore, cutoff 120 ore, storia 60 osservazioni in massimo 110 giorni. Tutti gli ordini e i costi sono esclusivamente XAUUSD.

**Parametri** max_age_hours = 120, max_holding = 10, wait_full_days = 2, window = 60

## Confronto principale

Saldo finale **108.820,38 USD**, PAC **167.500,24 USD**, differenza **−58.679,86 USD**. Il conto supera il PAC in **7 dei 15 anni richiesti**. Drawdown massimo **13,92%**.

**Anni persi o pari** 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025. **Peggior scarto annuale** −51,65 punti percentuali.

Copertura incompleta per questa configurazione nel 2023. L’anno compare in tabella ed è escluso da qualsiasi conferma di superiorità sull’intero periodo.

| Anno | Copertura | TWR strategia | TWR PAC | Δ punti % | Saldo strategia USD | Saldo PAC USD | Apporti nel periodo USD | Esecuzioni strategia |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2010 | Parziale | 3,14% | 14,95% | −11,81 | 13.858,73 | 15.304,85 | 3.500,00 | 4 |
| 2011 | Intero | 4,36% | 4,31% | 0,06 | 20.634,81 | 21.842,80 | 6.000,00 | 9 |
| 2012 | Intero | −3,55% | 1,83% | −5,39 | 25.722,71 | 28.120,44 | 6.000,00 | 8 |
| 2013 | Intero | 3,14% | −30,94% | 34,08 | 32.681,68 | 24.400,59 | 6.000,00 | 4 |
| 2014 | Intero | −0,06% | −6,60% | 6,54 | 38.668,34 | 28.329,72 | 6.000,00 | 3 |
| 2015 | Intero | −4,40% | −14,40% | 10,00 | 42.769,79 | 29.600,53 | 6.000,00 | 10 |
| 2016 | Intero | −3,14% | 2,92% | −6,06 | 47.332,78 | 35.895,69 | 6.000,00 | 10 |
| 2017 | Intero | 0,24% | 7,57% | −7,33 | 53.410,64 | 44.686,02 | 6.000,00 | 10 |
| 2018 | Intero | −3,86% | −6,28% | 2,42 | 57.242,23 | 47.800,80 | 6.000,00 | 7 |
| 2019 | Intero | 6,37% | 12,34% | −5,96 | 67.032,07 | 60.122,61 | 6.000,00 | 14 |
| 2020 | Intero | 0,71% | 18,67% | −17,96 | 73.481,31 | 77.720,01 | 6.000,00 | 8 |
| 2021 | Intero | 0,13% | −8,32% | 8,45 | 79.421,07 | 77.198,01 | 6.000,00 | 8 |
| 2022 | Intero | −1,64% | −5,16% | 3,52 | 84.177,51 | 79.161,78 | 6.000,00 | 17 |
| 2023 | Limitata | 2,88% | 7,49% | −4,60 | 92.618,98 | 91.320,72 | 6.000,00 | 6 |
| 2024 | Intero | 1,86% | 20,70% | −18,84 | 100.313,10 | 116.764,42 | 6.000,00 | 15 |
| 2025 | Intero | 4,25% | 55,90% | −51,65 | 110.820,03 | 189.696,43 | 6.000,00 | 18 |
| 2026 | Parziale | −6,53% | −14,19% | 7,66 | 108.820,38 | 167.500,24 | 5.500,00 | 10 |

## Costi, rischio e versamenti

I tre scenari di costo sono applicati a ciascun conto con 500 USD al mese e con zero apporti successivi al capitale iniziale di 10.000 USD. Il finanziamento è un’ipotesi del modello.

| Scenario | Apporto mensile USD | Saldo strategia USD | Saldo PAC USD | Δ USD | Anni vinti | Peggior Δ annuo pp | Drawdown | Esposizione media assoluta |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 108.820,38 | 167.500,24 | −58.679,86 | 7 | −51,65 | 13,92% | 12,57% |
| Base | 0 | 10.004,82 | 19.560,81 | −9.555,99 | 6 | −96,39 | 13,74% | 11,52% |
| Avverso | 500 | 111.398,00 | 223.100,80 | −111.702,81 | 5 | −55,52 | 13,43% | 12,58% |
| Avverso | 0 | 10.429,15 | 26.777,22 | −16.348,07 | 6 | −69,17 | 13,47% | 11,61% |
| Finanziamento zero | 500 | 116.127,05 | 272.096,38 | −155.969,33 | 4 | −57,92 | 12,85% | 12,58% |
| Finanziamento zero | 0 | 11.499,41 | 31.599,56 | −20.100,15 | 5 | −56,99 | 12,53% | 11,70% |

| Scenario | Apporto mensile USD | Spread e maggiorazioni USD | Commissioni USD | Slippage USD | Finanziamento USD | Esecuzioni |
| --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 1.286,66 | 260,00 | 260,00 | 6.890,97 | 161 |
| Base | 0 | 194,95 | 41,60 | 41,60 | 969,59 | 154 |
| Avverso | 500 | 1.958,80 | 526,60 | 1.053,20 | 2.797,76 | 163 |
| Avverso | 0 | 299,54 | 84,60 | 169,20 | 395,49 | 155 |
| Finanziamento zero | 500 | 1.338,07 | 269,20 | 269,20 | 0,00 | 163 |
| Finanziamento zero | 0 | 209,05 | 44,20 | 44,20 | 0,00 | 156 |

## Scarto annuale sul PAC nei sei confronti

Differenza di TWR in punti percentuali per ciascun anno civile.

| Scenario | Apporto mensile USD | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 0,06 | −5,39 | 34,08 | 6,54 | 10,00 | −6,06 | −7,33 | 2,42 | −5,96 | −17,96 | 8,45 | 3,52 | −4,60 | −18,84 | −51,65 |
| Base | 0 | −0,48 | −5,45 | 38,22 | 8,28 | 15,80 | −7,13 | −11,37 | 6,22 | −15,64 | −30,86 | 13,36 | 7,37 | −12,19 | −38,23 | −96,39 |
| Avverso | 500 | −3,97 | −8,01 | 32,21 | 3,47 | 7,48 | −9,27 | −10,20 | −0,26 | −8,95 | −21,29 | 5,87 | 0,97 | −8,00 | −22,20 | −55,52 |
| Avverso | 0 | −3,49 | −8,32 | 33,30 | 3,88 | 8,92 | −9,86 | −11,85 | 0,45 | −12,36 | −25,44 | 6,85 | 1,17 | −10,46 | −28,31 | −69,17 |
| Finanziamento zero | 500 | −5,50 | −9,95 | 30,93 | 1,70 | 6,15 | −10,81 | −12,09 | −1,95 | −10,70 | −23,59 | 4,30 | −0,32 | −9,83 | −24,11 | −57,92 |
| Finanziamento zero | 0 | −5,13 | −9,83 | 30,52 | 1,67 | 5,99 | −10,62 | −11,50 | −1,75 | −10,13 | −22,80 | 3,79 | 0,13 | −9,89 | −23,85 | −56,99 |

Esecuzione `1a6fd14663b8080f0eac289d` · versione `bdf6a6167f38abe5020e`.

## File della prova

[Risultato originale](../jobs/1a6fd14663b8080f0eac289d/result.json) · [Sei registri di curve e operazioni](../jobs/1a6fd14663b8080f0eac289d/) · [Specifica congelata](../specs/1a6fd14663b8080f0eac289d.json) · [Codice della versione](../versions/bdf6a6167f38abe5020e/lean/gold/)
