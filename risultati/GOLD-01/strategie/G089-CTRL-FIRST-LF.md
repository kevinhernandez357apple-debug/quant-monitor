# G089-CTRL-FIRST-LF · Conferma a New York dei livelli londinesi

[Tutte le configurazioni](../README.md)

Controllo diagnostico della famiglia **Intraday e sessioni**. Intervallo **H1**, direzione **LF**.

Come G089-01-LF alle 11 NY dopo la disponibilità di Londra 08,09,10 e NY 09,10 con close H1 fresco entro due minuti. Se la prima H1 NY chiude sopra il massimo delle tre chiusure di Londra, compra entro le 12. Flat dalle 14 NY alla prima quotazione disponibile.

**Parametri** control = first_break, parent_params = {'pattern': 'continuation'}

## Confronto principale

Saldo finale **99.258,42 USD**, PAC **167.500,24 USD**, differenza **−68.241,82 USD**. Il conto supera il PAC in **6 dei 15 anni richiesti**. Drawdown massimo **31,06%**.

**Anni persi o pari** 2011, 2012, 2016, 2017, 2019, 2020, 2023, 2024, 2025. **Peggior scarto annuale** −49,02 punti percentuali.

| Anno | Copertura | TWR strategia | TWR PAC | Δ punti % | Saldo strategia USD | Saldo PAC USD | Apporti nel periodo USD | Esecuzioni strategia |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2010 | Parziale | 0,88% | 14,95% | −14,07 | 13.592,71 | 15.304,85 | 3.500,00 | 24 |
| 2011 | Intero | −0,59% | 4,31% | −4,90 | 19.556,37 | 21.842,80 | 6.000,00 | 122 |
| 2012 | Intero | −1,79% | 1,83% | −3,62 | 25.189,36 | 28.120,44 | 6.000,00 | 176 |
| 2013 | Intero | −6,61% | −30,94% | 24,33 | 29.316,25 | 24.400,59 | 6.000,00 | 184 |
| 2014 | Intero | 0,11% | −6,60% | 6,71 | 35.451,37 | 28.329,72 | 6.000,00 | 218 |
| 2015 | Intero | −2,96% | −14,40% | 11,44 | 40.257,50 | 29.600,53 | 6.000,00 | 182 |
| 2016 | Intero | −8,14% | 2,92% | −11,06 | 42.627,59 | 35.895,69 | 6.000,00 | 210 |
| 2017 | Intero | −4,15% | 7,57% | −11,72 | 46.751,45 | 44.686,02 | 6.000,00 | 214 |
| 2018 | Intero | −2,68% | −6,28% | 3,60 | 51.370,14 | 47.800,80 | 6.000,00 | 228 |
| 2019 | Intero | 1,92% | 12,34% | −10,41 | 58.467,22 | 60.122,61 | 6.000,00 | 214 |
| 2020 | Intero | 1,26% | 18,67% | −17,40 | 65.110,10 | 77.720,01 | 6.000,00 | 228 |
| 2021 | Intero | −5,83% | −8,32% | 2,49 | 67.213,85 | 77.198,01 | 6.000,00 | 188 |
| 2022 | Intero | 1,27% | −5,16% | 6,42 | 74.148,45 | 79.161,78 | 6.000,00 | 206 |
| 2023 | Intero | −4,33% | 7,49% | −11,82 | 76.697,73 | 91.320,72 | 6.000,00 | 110 |
| 2024 | Intero | −1,29% | 20,70% | −21,99 | 81.569,22 | 116.764,42 | 6.000,00 | 226 |
| 2025 | Intero | 6,88% | 55,90% | −49,02 | 93.446,31 | 189.696,43 | 6.000,00 | 208 |
| 2026 | Parziale | 0,35% | −14,19% | 14,54 | 99.258,42 | 167.500,24 | 5.500,00 | 106 |

## Costi, rischio e versamenti

I tre scenari di costo sono applicati a ciascun conto con 500 USD al mese e con zero apporti successivi al capitale iniziale di 10.000 USD. Il finanziamento è un’ipotesi del modello.

| Scenario | Apporto mensile USD | Saldo strategia USD | Saldo PAC USD | Δ USD | Anni vinti | Peggior Δ annuo pp | Drawdown | Esposizione media assoluta |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 99.258,42 | 167.500,24 | −68.241,82 | 6 | −49,02 | 31,06% | 3,46% |
| Base | 0 | 7.803,67 | 19.560,81 | −11.757,14 | 6 | −92,06 | 28,51% | 3,13% |
| Avverso | 500 | 77.232,96 | 223.100,80 | −145.867,84 | 3 | −55,99 | 59,92% | 3,45% |
| Avverso | 0 | 4.784,26 | 26.777,22 | −21.992,95 | 4 | −68,86 | 53,99% | 2,97% |
| Finanziamento zero | 500 | 99.594,76 | 272.096,38 | −172.501,62 | 4 | −56,90 | 30,76% | 3,46% |
| Finanziamento zero | 0 | 7.834,83 | 31.599,56 | −23.764,73 | 4 | −57,13 | 28,21% | 3,13% |

| Scenario | Apporto mensile USD | Spread e maggiorazioni USD | Commissioni USD | Slippage USD | Finanziamento USD | Esecuzioni |
| --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 19.689,61 | 4.606,00 | 4.606,00 | 214,01 | 3044 |
| Base | 0 | 3.170,28 | 738,80 | 738,80 | 31,84 | 3044 |
| Avverso | 500 | 24.334,56 | 7.587,00 | 15.174,00 | 70,27 | 3044 |
| Avverso | 0 | 3.665,16 | 1.122,60 | 2.245,20 | 9,77 | 3012 |
| Finanziamento zero | 500 | 19.727,95 | 4.614,90 | 4.614,90 | 0,00 | 3044 |
| Finanziamento zero | 0 | 3.175,19 | 740,00 | 740,00 | 0,00 | 3044 |

## Scarto annuale sul PAC nei sei confronti

Differenza di TWR in punti percentuali per ciascun anno civile.

| Scenario | Apporto mensile USD | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | −4,90 | −3,62 | 24,33 | 6,71 | 11,44 | −11,06 | −11,72 | 3,60 | −10,41 | −17,40 | 2,49 | 6,42 | −11,82 | −21,99 | −49,02 |
| Base | 0 | −5,15 | −3,40 | 28,86 | 8,43 | 16,92 | −11,73 | −15,36 | 7,41 | −19,77 | −29,76 | 7,42 | 10,17 | −18,47 | −40,36 | −92,06 |
| Avverso | 500 | −11,32 | −9,55 | 18,46 | −1,66 | 4,59 | −19,03 | −19,35 | −4,05 | −17,90 | −25,16 | −3,12 | 0,32 | −16,74 | −28,54 | −55,99 |
| Avverso | 0 | −10,40 | −9,36 | 20,47 | −1,10 | 6,33 | −18,43 | −20,32 | −2,58 | −20,75 | −28,32 | 0,34 | 0,95 | −17,98 | −31,19 | −68,86 |
| Finanziamento zero | 500 | −10,97 | −8,77 | 20,79 | 1,74 | 7,15 | −16,43 | −17,05 | −1,16 | −16,10 | −23,58 | −2,32 | 1,58 | −17,25 | −28,14 | −56,90 |
| Finanziamento zero | 0 | −10,30 | −8,39 | 20,82 | 1,56 | 7,01 | −15,86 | −16,15 | −0,96 | −15,56 | −22,50 | −2,03 | 1,50 | −16,37 | −26,88 | −57,13 |

Esecuzione `741bdc9c623ff2d4ce7710c2` · versione `b39a7e65e58521020d37`.

## File della prova

[Risultato originale](../jobs/741bdc9c623ff2d4ce7710c2/result.json) · [Sei registri di curve e operazioni](../jobs/741bdc9c623ff2d4ce7710c2/) · [Specifica congelata](../specs/741bdc9c623ff2d4ce7710c2.json) · [Codice della versione](../versions/b39a7e65e58521020d37/lean/gold/)
