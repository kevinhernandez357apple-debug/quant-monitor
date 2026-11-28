# Canale 55/20 su quattro mercati e sull’oro spot

**La regola non ha raggiunto il 15% in nessuno degli 11 anni completi di verifica del portafoglio.** Dal 2015 al 25 novembre 2026 i 10.000 USD iniziali sono diventati **12.343,96 USD** con la strategia e **23.073,18 USD** mantenendo gli stessi quattro ETF. Il rendimento annuo composto è stato rispettivamente **1,79%** e **7,28%**. Ciascuna delle quattro stagioni trimestrali ha registrato almeno tre periodi in perdita. Questi risultati escludono un rendimento minimo storico universale del 15% per la regola testata.

## Regola congelata prima della verifica

Il protocollo fissa tre alternative e quattro strumenti. La prima alternativa compra sopra la media a 200 sedute e torna liquida sotto la media. La seconda segue le rotture di un canale di prezzo. La terza cerca ritracciamenti di cinque sedute nella direzione della media a 200. Gli ETF rappresentano azioni USA (SPY), titoli di Stato USA a 7–10 anni (IEF), oro (GLD) e materie prime (DBC). Gli indicatori vengono inizializzati con dati precedenti al periodo di selezione.

Nel 2008–2014 il criterio prioritario è il numero di anni del portafoglio a +15% o più, poi vengono il rendimento dell’anno peggiore e il rendimento annuo composto. Solo il canale supera il 15% una volta, nel 2008 (**+17,26%**). La regola viene quindi fissata prima di usare i dati dal 2015 in avanti. Lo studio accademico sul momentum temporale documenta medie storiche su portafogli di mercati, senza stabilire una soglia annua valida per ogni strumento. [Moskowitz, Ooi e Pedersen, *Time Series Momentum*](https://fairmodel.econ.yale.edu/ec439/mosk.pdf)

**BUY** alla chiusura sopra il massimo delle **55 sedute precedenti**. **SELL short** alla chiusura sotto il minimo delle stesse 55 sedute. Il long esce sotto il minimo delle **20 sedute precedenti**. Lo short esce sopra il massimo corrispondente. La seduta corrente è esclusa dal calcolo delle soglie. Gli ordini sono eseguiti alla successiva apertura osservata. [Pine Script](Universale.pine)

## Capitale, rischio e confronti

Il portafoglio parte con quattro quote da 2.500 USD ciascuna, senza trasferimenti fra strumenti o azzeramento a gennaio. Ogni ingresso impegna l’85% del patrimonio della propria quota, calcolato alla chiusura del segnale, con unità frazionarie. Il simulatore rifiuta ingressi con controvalore e commissioni superiori ai fondi disponibili. Se uno short supera o raggiunge il patrimonio alla chiusura, la copertura ha priorità alla prossima apertura. Il capitale liquido rende zero. Il benchmark investe l’85% di ciascuna quota nel rispettivo ETF alla prima apertura e poi mantiene gli strumenti.

I valori finali includono il costo di liquidazione. Il drawdown (DD) misura la massima perdita dal precedente massimo del patrimonio, osservato alle chiusure giornaliere. Il 2026 parziale entra nei saldi finali e nel rendimento composto, ma è escluso dal conteggio degli anni completi.

| Serie | Capitale iniziale → finale (USD) | Rendimento annuo composto | DD massimo | Anni ≥15% / 11 | Peggior anno completo |
|---|---:|---:|---:|---:|---:|
| SPY | 2.500,00 → 2.849,08 | +1,10% | 23,43% | 0/11 | −15,85% |
| IEF | 2.500,00 → 2.865,73 | +1,15% | 13,23% | 0/11 | −3,64% |
| GLD | 2.500,00 → 3.483,57 | +2,83% | 26,46% | 1/11 | −18,42% |
| DBC | 2.500,00 → 3.145,58 | +1,95% | 46,47% | 1/11 | −16,30% |
| Portafoglio base | 10.000,00 → 12.343,96 | +1,79% | 17,85% | 0/11 | −3,93% |
| Portafoglio stress | 10.000,00 → 10.430,86 | +0,36% | 20,10% | 0/11 | −5,35% |
| Portafoglio buy & hold | 10.000,00 → 23.073,18 | +7,28% | 14,38% | 3/11 | −7,40% |
| Oro spot separato | 10.000,00 → 12.056,79 | +1,59% | 26,19% | 1/11 | −14,96% |

Nei 131 periodi mobili di 12 mesi calcolati a fine mese, il portafoglio base raggiunge il 15% **una volta** e il suo periodo peggiore perde **14,20%**. Lo stress supera la soglia una volta e il benchmark 30. Queste finestre si sovrappongono. Sul portafoglio base il drawdown massimo del **17,85%** supera il **14,38%** del benchmark.

### Rendimenti del portafoglio per anno

| Anno | Strategia base | Strategia stress | Buy & hold |
|---|---:|---:|---:|
| 2015 | −2,47% | −4,20% | −7,40% |
| 2016 | +1,03% | −0,57% | +7,78% |
| 2017 | −3,93% | −5,26% | +9,33% |
| 2018 | +5,15% | +3,59% | −3,49% |
| 2019 | +0,31% | −0,74% | +15,78% |
| 2020 | +8,59% | +7,31% | +11,76% |
| 2021 | +2,70% | +1,50% | +12,78% |
| 2022 | −0,79% | −2,73% | −6,17% |
| 2023 | −3,69% | −5,35% | +10,37% |
| 2024 | +2,44% | +1,38% | +15,33% |
| 2025 | +4,08% | +3,04% | +25,04% |
| 2026 fino al 25 novembre | +8,82% | +7,31% | +0,55% |

### Trimestri in perdita

Ogni cella mostra quanti trimestri hanno perso sul totale disponibile per quella stagione. L’ultima colonna riporta il peggior risultato tra tutti i trimestri completi. Il quarto trimestre 2026 è ancora parziale.

| Serie | Gen–mar | Apr–giu | Lug–set | Ott–dic | Peggior trimestre |
|---|---:|---:|---:|---:|---:|
| SPY | 6/12 | 6/12 | 3/12 | 4/11 | −9,94% |
| IEF | 4/12 | 8/12 | 6/12 | 5/11 | −3,76% |
| GLD | 4/12 | 7/12 | 4/12 | 7/11 | −7,92% |
| DBC | 5/12 | 6/12 | 8/12 | 5/11 | −14,70% |
| Portafoglio base | 5/12 | 8/12 | 5/12 | 3/11 | −5,30% |
| Portafoglio stress | 5/12 | 8/12 | 5/12 | 4/11 | −5,65% |
| Portafoglio buy & hold | 2/12 | 2/12 | 3/12 | 3/11 | −7,55% |
| Oro spot separato | 3/12 | 7/12 | 5/12 | 8/11 | −12,39% |

## Dati e condizioni di esecuzione

Per gli ETF si usano aperture, massimi, minimi e chiusure giornalieri rettificati per frazionamenti e distribuzioni, con il rapporto di rettifica applicato a tutti e quattro i prezzi. Sono serie di rendimento complessivo. Quantità e prezzi sono espressi sulla stessa base rettificata. Se uno strumento non quota, nella somma dei quattro patrimoni si mantiene il suo ultimo valore disponibile. La prima data comune del file è il 6 febbraio 2006, l’ultima il 25 novembre 2026. [Metodo di rettifica Yahoo Finance](https://help.yahoo.com/kb/SLN28256.html) · [Calendario delle borse NYSE](https://www.nyse.com/markets/hours-calendars)

Il modello ETF base deduce lo **0,05% per lato** e lo **0,5% annuo** sul controvalore short della precedente chiusura per i giorni di calendario trascorsi. Lo stress applica **0,20% per lato** e **3% annuo** per lo short. Sono ipotesi di costo. Spread e slittamento effettivi dei singoli ordini, disponibilità del prestito titoli, imposte e movimenti all’interno della seduta possono cambiare il risultato.

**L’oro spot è una prova separata a 10.000 USD**, conclusa il 12 novembre 2026. Le quotazioni bid e ask sono aggregate alla chiusura delle 17:00 di New York rispettando l’ora legale. Gli acquisti sono valutati su ask e le vendite su bid, con 0,05 USD per oncia per lato e lo stesso tasso base ipotizzato sullo short. Questa prova usa dati storici Dukascopy e HistData, con un archivio Dukascopy di riferimento anche per la copertura del 2023. I tassi di finanziamento specifici dei broker e le esecuzioni sull’effettivo conto restano da misurare. [Archivio Dukascopy usato per le quotazioni](https://github.com/kevingtlin/Market-Data-Lab/tree/9d19afba6e1a1c2f9c4fbe85cb2fcf2778584dc7) · [Specifiche storiche HistData](https://www.histdata.com/f-a-q/data-files-detailed-specification/)

## Riprodurre il test

Dalla cartella estratta del pacchetto, Python 3 può ripetere la selezione e la verifica usando i due archivi compressi. Il pacchetto contiene anche il protocollo preventivo, la provenienza dei dati e gli esiti di riferimento. La simulazione Python aggrega le quattro quote. Il Pine opera sul singolo simbolo del grafico giornaliero e arrotonda le quantità alle unità consentite, quindi i valori di un singolo Strategy Tester possono differire. [Simulatore](verifica_universale.py)

```bash
mkdir -p replica
python3 verifica_universale.py choose prezzi.json.gz replica/scelta.json
python3 verifica_universale.py test prezzi.json.gz replica/risultati.json --model B --spot spot.json.gz
```

Il primo comando Python seleziona B. Il secondo applica una volta la scelta congelata e salva portafoglio, singoli ETF, benchmark e prova sull’oro spot. Per gli ETF un secondo calcolo indipendente ha riprodotto saldi, rendimenti annui, drawdown, trimestri e minimi mobili.
