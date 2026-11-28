# G114-04-LF · effetto del taglio al 50% su un calendario comune

Astra Pro, dal 21 maggio 2010 al 13 novembre 2026, con 10.000 USD iniziali e 500 USD mensili nello scenario base, il vantaggio di G114 sul PAC è **28.070,20 USD**. Un conto sempre long che ribilancia alle medesime revisioni supera il PAC di **1.801,32 USD**. Il restante **26.268,87 USD** misura il contributo storico del taglio al 50% e dei suoi effetti sulle quantità successive. Il drawdown giornaliero è **50,01%** per G114, **55,84%** per il controllo e **56,09%** per il PAC.

[Preregistrazione](prereg.json) · [Tabelle in JSON](sintesi.json) · [Tutte le annualità, l’esposizione e le riconciliazioni, JSON gzip](dettaglio.json.gz) · [Verifica dei due figli sulla coda](confronto-coda.json) · [Codice riproducibile](../../../lean/gold/g114_diagnostics.py)

## Calendario e conto continuo

Le 4351 richieste includono il warm-up. Entro il conto ci sono 4111 revisioni assegnate e 0 richieste respinte. Il controllo e i due figli riutilizzano le richieste del genitore, comprese scadenze, target ripetuti, filtri intraday e revisioni saltate. Il PAC acquista con la liquidità disponibile alle consuete scadenze. Tutti e sei i ledger PAC e G114 sono stati riprodotti esattamente. I conti restano separati tra gli scenari con e senza versamenti.

| Scenario | G114 − PAC USD | Sempre long − PAC USD | G114 − sempre long USD | Anni G114 > PAC | Anni G114 > sempre long |
| --- | ---: | ---: | ---: | ---: | ---: |
| base-500 | 28.070,20 | 1.801,32 | 26.268,87 | 11/15 | 10/15 |
| base-0 | -42,63 | -5.044,30 | 5.001,67 | 7/15 | 9/15 |
| adverse-500 | 33.703,37 | -20,75 | 33.724,12 | 9/15 | 8/15 |
| adverse-0 | 425,49 | -3.237,61 | 3.663,11 | 7/15 | 9/15 |
| neutral-500 | 40.748,90 | 2,52 | 40.746,38 | 9/15 | 9/15 |
| neutral-0 | 7.288,53 | 0,00 | 7.288,53 | 9/15 | 9/15 |

Sul base con versamenti il P&L lordo di G114 supera il controllo ribilanciato di 29.581,65 USD. I costi aggiuntivi di finanziamento ammontano a 2.857,49 USD. Spread, commissioni e slippage aggiuntivi assorbono 450,14 USD e la differenza della riserva finale 5,14 USD. Rispetto al PAC, G114 paga **2.705,13 USD in più** di finanziamento.

## Once, liquidità e acquisti finanziati dagli apporti

| Scenario | Conto | Once finali | Cassa finale USD | Once medie | Cassa media USD | Esposizione media | Picco in detenzione | Tempo oltre 100% | Finanziamento USD | Once incrementali alla stessa apertura del versamento |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base-500 | G114 | 50 | 1.413,19 | 33,26 | 2.723,70 | 94,97% | 100,20% | 0,70% | 54.992,18 | 27 |
| base-500 | Sempre long | 43 | 2.326,33 | 31,98 | 952,58 | 98,11% | 100,35% | 1,05% | 52.134,69 | 35 |
| base-500 | PAC | 44 | -3.358,14 | 32,02 | 596,92 | 98,41% | 102,14% | 10,24% | 52.287,05 | 36 |
| base-0 | G114 | 5 | 102,45 | 5,93 | 1.348,14 | 88,27% | 100,18% | 0,35% | 8.409,16 | 0 |
| base-0 | Sempre long | 3 | 2.867,07 | 5,35 | 913,38 | 91,01% | 100,06% | 0,22% | 7.409,62 | 0 |
| base-0 | PAC | 8 | -11.504,35 | 8,00 | -4.356,48 | 145,59% | 208,04% | 93,97% | 12.038,75 | 0 |

Quantità, cassa ed esposizione medie pesano lo stato osservato per il tempo fino al successivo evento, includendo chiusure e weekend. Il picco osserva i mark H1 e i rollover. Il tempo oltre il 100% usa nozionale al midpoint diviso per NAV liquidabile e una tolleranza numerica di 10⁻¹². Un conto interamente investito può superare il 100% durante la detenzione quando i rollover erodono la cassa. La soglia di ingresso 1× e il drawdown a fine giornata restano quelli del protocollo.

La colonna sulle once incrementali ricalcola il solo ordine contemporaneo senza l’ultimo versamento, a inventario preesistente identico. La differenza fra i due interi percorsi comprende anche acquisti anticipati, rinviati o ridimensionati. G114 compra cumulativamente 745 once nel base-500 e 189 nel base-0, inclusi i riacquisti dopo riduzioni. Il PAC compra rispettivamente 44 e 8 once. Le serie complete distinguono questo effetto complessivo dal contributo locale.

## Granularità del contratto

Il conto maggiorato parte da 100.000 USD. L’apporto mensile diventa 5.000 oppure resta zero. Per entrambi i conti il lotto minimo resta 1 oncia e ogni costo è proporzionale alle once o al nozionale. Dopo la divisione per dieci, il passo economico equivale a 0,1 oncia. I risultati misurano l’arrotondamento e le sue conseguenze sul cammino delle quantità in questo modello.

| Scenario equivalente | Eccesso G114 − PAC standard USD | Eccesso ×10 normalizzato USD | Differenza USD | Eccesso sempre long − PAC ×10 normalizzato USD |
| --- | ---: | ---: | ---: | ---: |
| base-500 | 28.070,20 | 27.450,14 | -620,06 | 608,28 |
| base-0 | -42,63 | -1.401,69 | -1.359,06 | -5.721,55 |
| adverse-500 | 33.703,37 | 34.155,17 | 451,80 | -152,02 |
| adverse-0 | 425,49 | 2.076,45 | 1.650,96 | -4.154,28 |
| neutral-500 | 40.748,90 | 42.863,68 | 2.114,78 | 40,11 |
| neutral-0 | 7.288,53 | 8.545,40 | 1.256,87 | 0,00 |

## Finanziamento long isolato

Spread, commissione, slippage e tasso short restano quelli del caso base. Il tasso long è costante e ipotetico. Ogni rollover modifica entrambi i conti prima di ogni successivo acquisto. Per ciascuna riga, il costo diretto applica il tasso alle posizioni del percorso a tasso zero. Il residuo economico ricostruisce P&L di mercato, variazione degli attriti, costo dei rollover sulle quantità mutate e riserva.

| Tasso long | Flusso mensile USD | G114 − PAC USD | Sempre long − PAC USD | Taglio 50% vs sempre long USD | Δ G114 vs tasso zero USD | Diretto su once fisse USD | Ridimensionamento USD |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0% | 500 | 40.748,90 | 2,52 | 40.746,38 | 0,00 | 0,00 | 0,00 |
| 2% | 500 | 34.236,01 | 227,75 | 34.008,26 | -55.033,56 | -30.570,22 | -24.463,34 |
| 5% | 500 | 28.070,20 | 1.801,32 | 26.268,87 | -117.274,84 | -76.425,56 | -40.849,28 |
| 0% | 0 | 7.288,53 | 0,00 | 7.288,53 | 0,00 | 0,00 | 0,00 |
| 2% | 0 | 2.730,63 | -3.316,88 | 6.047,51 | -9.373,40 | -5.230,08 | -4.143,32 |
| 5% | 0 | -42,63 | -5.044,30 | 5.001,67 | -19.369,91 | -13.075,19 | -6.294,72 |

## Rischio e segmenti parziali

| Scenario | Eccesso ×0,50 USD | DD ×0,50 | Anni vinti ×0,50 | Eccesso ×0,75 USD | DD ×0,75 | Anni vinti ×0,75 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| base-500 | -17.917,38 | 26,51% | 6/15 | 4.414,25 | 39,38% | 7/15 |
| base-0 | -5.000,89 | 23,97% | 7/15 | -2.579,93 | 34,59% | 7/15 |
| adverse-500 | -52.209,28 | 22,57% | 6/15 | -12.320,37 | 32,85% | 6/15 |
| adverse-0 | -10.044,07 | 21,15% | 6/15 | -5.102,26 | 32,15% | 6/15 |
| neutral-500 | -84.722,08 | 19,61% | 6/15 | -27.351,96 | 28,75% | 6/15 |
| neutral-0 | -12.244,89 | 18,82% | 6/15 | -3.189,21 | 28,02% | 6/15 |

Nel base-500, il target dimezzato porta il drawdown al 26,51% e il saldo 17.917,38 USD sotto il PAC. Il target ×0,75 chiude 4.414,25 USD sopra il PAC con drawdown 39,38%. Nessuna delle due varianti supera il protocollo nei sei scenari.

| Anno | Periodo | Eccesso monetario G114 − PAC USD | Scarto TWR G114 − PAC pp | Eccesso G114 − sempre long USD | Scarto TWR G114 − sempre long pp |
| --- | --- | ---: | ---: | ---: | ---: |
| 2010 | Parziale | 121,06 | 1,11 | 119,86 | 1,10 |
| 2011 | Completo | 14,51 | 0,06 | -55,67 | -0,28 |
| 2012 | Completo | -49,12 | -0,24 | -32,81 | -0,16 |
| 2013 | Completo | 1.297,57 | 4,33 | 1.311,00 | 4,31 |
| 2014 | Completo | 370,77 | 1,50 | 371,99 | 1,49 |
| 2015 | Completo | 1.083,39 | 3,72 | 1.085,19 | 3,72 |
| 2016 | Completo | 493,33 | 1,14 | 399,11 | 0,88 |
| 2017 | Completo | 290,08 | 0,13 | 281,07 | 0,13 |
| 2018 | Completo | 126,78 | 0,67 | 93,56 | 0,58 |
| 2019 | Completo | 829,58 | 0,66 | 823,98 | 0,69 |
| 2020 | Completo | 55,53 | -1,14 | 23,98 | -1,13 |
| 2021 | Completo | -623,49 | -0,31 | -607,64 | -0,31 |
| 2022 | Completo | 2.020,58 | 2,59 | 2.015,21 | 2,57 |
| 2023 | Completo | 2.344,92 | 2,14 | 2.376,84 | 2,20 |
| 2024 | Completo | 1.924,42 | 0,17 | 1.924,42 | 0,21 |
| 2025 | Completo | 5.716,93 | -0,03 | 5.572,15 | -0,07 |
| 2026 | Parziale | 12.053,38 | 6,94 | 10.566,65 | 6,14 |

Nel 2026 parziale il contributo di +12.053,38 USD vale il 42,94% dell’eccesso cumulato sul PAC. Il 2010 parziale contribuisce +121,06 USD. Entrambi restano nel saldo e sono esclusi dal conteggio delle quindici annualità complete.

## Riproduzione

La procedura richiede gli input HistData autorizzati e il congelamento originale nel deposito operativo GOLD. Gli hash della specifica e del segnale e il calendario sono registrati nei metadati. La verifica dei conti comprende NAV e cassa da eseguiti e rollover, P&L da inventario a inizio anno e variazioni di posizione, riserva, esposizione e confronto con le serie originali. Il protocollo misura il drawdown giornaliero. I mark orari descrivono il rischio di detenzione durante lo storico osservato.

```bash
python3 -m lean.gold.g114_diagnostics --output risultati/GOLD-331/g114
python3 -m unittest tests.test_gold_g114_diagnostics -q
```
