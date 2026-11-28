# G096-CTRL-FULL-LF · Riduzione prima della chiusura settimanale secondo il rischio del gap

[Tutte le configurazioni](../README.md)

Controllo diagnostico della famiglia **Regimi**. Intervallo **H1**, direzione **LF**.

Ogni target G096 viene eseguito all&#x27;identica opportunità del padre; la quota richiesta è sempre uno. Nessuna uscita discrezionale. Mantenere gli stessi ordini di ribilanciamento domenicali e settimanali.

**Parametri** control = target_full, parent_params = {'max_days': 140, 'min_hours': 15, 'weeks': 13}

## Confronto principale

Saldo finale **168.951,94 USD**, PAC **167.500,24 USD**, differenza **1.451,70 USD**. Il conto supera il PAC in **10 dei 15 anni richiesti**. Drawdown massimo **55,95%**.

**Anni persi o pari** 2012, 2015, 2019, 2024, 2025. **Peggior scarto annuale** −0,19 punti percentuali.

| Anno | Copertura | TWR strategia | TWR PAC | Δ punti % | Saldo strategia USD | Saldo PAC USD | Apporti nel periodo USD | Esecuzioni strategia |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2010 | Parziale | 16,07% | 14,95% | 1,12 | 15.414,07 | 15.304,85 | 3.500,00 | 7 |
| 2011 | Intero | 4,32% | 4,31% | 0,01 | 21.959,88 | 21.842,80 | 6.000,00 | 4 |
| 2012 | Intero | 1,64% | 1,83% | −0,19 | 28.193,31 | 28.120,44 | 6.000,00 | 8 |
| 2013 | Intero | −30,89% | −30,94% | 0,05 | 24.466,00 | 24.400,59 | 6.000,00 | 12 |
| 2014 | Intero | −6,47% | −6,60% | 0,13 | 28.427,67 | 28.329,72 | 6.000,00 | 7 |
| 2015 | Intero | −14,56% | −14,40% | −0,16 | 29.636,67 | 29.600,53 | 6.000,00 | 8 |
| 2016 | Intero | 3,19% | 2,92% | 0,27 | 36.028,37 | 35.895,69 | 6.000,00 | 10 |
| 2017 | Intero | 7,63% | 7,57% | 0,06 | 44.851,08 | 44.686,02 | 6.000,00 | 7 |
| 2018 | Intero | −6,20% | −6,28% | 0,09 | 47.997,49 | 47.800,80 | 6.000,00 | 9 |
| 2019 | Intero | 12,31% | 12,34% | −0,03 | 60.329,65 | 60.122,61 | 6.000,00 | 6 |
| 2020 | Intero | 18,71% | 18,67% | 0,04 | 77.991,17 | 77.720,01 | 6.000,00 | 8 |
| 2021 | Intero | −8,30% | −8,32% | 0,01 | 77.456,63 | 77.198,01 | 6.000,00 | 7 |
| 2022 | Intero | −5,15% | −5,16% | 0,01 | 79.412,27 | 79.161,78 | 6.000,00 | 3 |
| 2023 | Intero | 7,54% | 7,49% | 0,06 | 91.636,37 | 91.320,72 | 6.000,00 | 9 |
| 2024 | Intero | 20,63% | 20,70% | −0,07 | 117.080,07 | 116.764,42 | 6.000,00 | 0 |
| 2025 | Intero | 55,75% | 55,90% | −0,15 | 190.012,08 | 189.696,43 | 6.000,00 | 0 |
| 2026 | Parziale | −13,58% | −14,19% | 0,61 | 168.951,94 | 167.500,24 | 5.500,00 | 5 |

## Costi, rischio e versamenti

I tre scenari di costo sono applicati a ciascun conto con 500 USD al mese e con zero apporti successivi al capitale iniziale di 10.000 USD. Il finanziamento è un’ipotesi del modello.

| Scenario | Apporto mensile USD | Saldo strategia USD | Saldo PAC USD | Δ USD | Anni vinti | Peggior Δ annuo pp | Drawdown | Esposizione media assoluta |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 168.951,94 | 167.500,24 | 1.451,70 | 10 | −0,19 | 55,95% | 98,07% |
| Base | 0 | 14.248,56 | 19.560,81 | −5.312,24 | 7 | −49,61 | 52,77% | 91,18% |
| Avverso | 500 | 223.825,56 | 223.100,80 | 724,76 | 7 | −0,18 | 48,05% | 98,40% |
| Avverso | 0 | 23.266,88 | 26.777,22 | −3.510,34 | 7 | −13,06 | 47,22% | 93,94% |
| Finanziamento zero | 500 | 272.017,16 | 272.096,38 | −79,22 | 5 | −0,84 | 43,51% | 98,38% |
| Finanziamento zero | 0 | 31.710,36 | 31.599,56 | 110,80 | 6 | −0,32 | 42,96% | 95,24% |

| Scenario | Apporto mensile USD | Spread e maggiorazioni USD | Commissioni USD | Slippage USD | Finanziamento USD | Esecuzioni |
| --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 30,84 | 5,85 | 5,85 | 52.150,41 | 110 |
| Base | 0 | 13,71 | 2,75 | 2,75 | 7.486,34 | 48 |
| Avverso | 500 | 46,46 | 11,90 | 23,80 | 25.402,36 | 112 |
| Avverso | 0 | 86,35 | 6,90 | 13,80 | 3.982,26 | 62 |
| Finanziamento zero | 500 | 38,00 | 4,80 | 4,80 | 0,00 | 89 |
| Finanziamento zero | 0 | 2,20 | 0,40 | 0,40 | 0,00 | 1 |

## Scarto annuale sul PAC nei sei confronti

Differenza di TWR in punti percentuali per ciascun anno civile.

| Scenario | Apporto mensile USD | 2011 | 2012 | 2013 | 2014 | 2015 | 2016 | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Base | 500 | 0,01 | −0,19 | 0,05 | 0,13 | −0,16 | 0,27 | 0,06 | 0,09 | −0,03 | 0,04 | 0,01 | 0,01 | 0,06 | −0,07 | −0,15 |
| Base | 0 | 0,66 | −0,24 | 4,80 | 3,66 | 6,67 | −1,48 | −4,40 | 4,39 | −10,48 | −13,72 | 4,50 | 4,69 | −8,02 | −20,36 | −49,61 |
| Avverso | 500 | −0,03 | 0,19 | 0,09 | −0,12 | −0,18 | −0,02 | −0,01 | 0,02 | 0,09 | −0,06 | −0,09 | −0,01 | 0,06 | 0,06 | 0,23 |
| Avverso | 0 | −0,07 | 0,15 | 1,86 | 0,61 | 2,12 | −1,22 | −2,09 | 0,62 | −3,00 | −5,83 | 1,42 | 0,63 | −3,21 | −6,61 | −13,06 |
| Finanziamento zero | 500 | −0,84 | 0,01 | −0,02 | −0,00 | −0,02 | −0,23 | 0,04 | −0,10 | −0,02 | −0,24 | −0,14 | −0,04 | 0,13 | 0,21 | 0,15 |
| Finanziamento zero | 0 | −0,09 | −0,06 | 0,21 | 0,02 | 0,11 | −0,10 | −0,14 | 0,01 | −0,18 | −0,21 | 0,02 | 0,00 | −0,09 | −0,17 | −0,32 |

Esecuzione `111ca8438fff052807bcb53c` · versione `b39a7e65e58521020d37`.

## File della prova

[Risultato originale](../jobs/111ca8438fff052807bcb53c/result.json) · [Sei registri di curve e operazioni](../jobs/111ca8438fff052807bcb53c/) · [Specifica congelata](../specs/111ca8438fff052807bcb53c.json) · [Codice della versione](../versions/b39a7e65e58521020d37/lean/gold/)
