# Oro spot con segnali esterni, calendario e apprendimento statistico

Sei strategie nuove operano su XAU/USD con candele da 15 minuti. Nel modello di costi base quattro chiudono in utile dal 2017 al 13 novembre 2026. Nel periodo 2011–2016 tutte e sei scendono sotto i 10.000 USD iniziali. La strategia sera–mattina realizza il risultato recente più alto delle sei, con 14.232 USD, un rendimento composto annuo del 3,64% e un drawdown del 16,80%. Nello scenario con costi più alti il saldo scende a 9.833 USD.

## Capitale e rischio

Ciascun conto inizia con 10.000 USD il primo gennaio del rispettivo periodo. Il capitale viene reinvestito e il saldo prosegue da un anno all’altro. «Costi elevati» si riferisce allo stesso segnale con commissione e finanziamento maggiori. L’ultima colonna conta gli anni dal 2017 al 2025, il 2026 è ancora parziale.

| Metodo | Saldo 2011–2016, USD | Saldo 2017–nov 2026, USD | Crescita composta recente | Calo massimo recente | Operazioni recenti | Saldo recente a costi elevati, USD | Anni ≥15% / 9 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Dollaro debole contro euro | 7.842,92 | 12.997,33 | 2,69% | 22,09% | 16 | 11.826,32 | 1/9 |
| Tasso reale in discesa | 9.974,12 | 14.039,94 | 3,50% | 23,75% | 16 | 11.548,83 | 1/9 |
| Dollaro e tasso concordi | 9.930,16 | 6.871,81 | −3,73% | 45,58% | 31 | 6.416,56 | 0/9 |
| Regressione mensile | 9.442,99 | 8.349,36 | −1,81% | 37,67% | 23 | 6.945,12 | 1/9 |
| Tra fine e inizio mese | 9.221,83 | 11.334,28 | 1,28% | 18,34% | 119 | 10.513,10 | 0/9 |
| Sera–mattina | 8.738,32 | 14.232,33 | 3,64% | 16,80% | 2045 | 9.833,22 | 2/9 |
| Momentum oro a sei mesi | 10.216,12 | 18.086,07 | 6,19% | 27,78% | 9 | 14.233,22 | 3/9 |
| Oro mantenuto | 6.908,71 | 24.681,86 | 9,59% | 34,39% | 1 | 20.278,45 | 3/9 |

Le ultime due righe sono riferimenti. Il momentum confronta ogni mese l’oro con il proprio prezzo di 126 sedute prima. Per l’oro mantenuto si acquista una volta sullo stesso prodotto rolling, con lo stesso budget e finanziamento. In questo studio nessun metodo nuovo supera il riferimento passivo per saldo finale nel periodo recente. Tutti i saldi primari riportati includono lo spread osservato.

## Regole ed esecuzione

1. **Dollaro debole contro euro.** Alla prima chiusura feriale delle 16:00 di Londra disponibile nel mese, si compra oro se il cambio USD per EUR è salito rispetto a 63 osservazioni prima. In caso contrario si tiene liquidità. EUR/USD misura il dollaro rispetto al solo euro.
2. **Tasso reale in discesa.** Stessa logica mensile. Si compra oro quando il rendimento reale del Treasury USA a dieci anni è sceso nelle ultime 63 osservazioni disponibili. La relazione storica fra tassi reali e oro motiva questa ipotesi. La Chicago Fed mostra che l’intensità della relazione varia nel tempo. [Studio della Chicago Fed](https://www.chicagofed.org/publications/chicago-fed-letter/2021/464)
3. **Dollaro e tasso concordi.** Si compra se entrambi i movimenti sono favorevoli, si vende allo scoperto se entrambi sono contrari e si torna liquidi se discordano o uno dei due movimenti è nullo.
4. **Regressione mensile.** Ogni mese una regressione ridge stima il prossimo rendimento logaritmico dell’oro da cinque variabili. Usa i rendimenti dell’oro a 21 e 126 sedute, variazione EUR/USD, variazione del tasso reale con segno invertito e volatilità annualizzata delle ultime 21 variazioni giornaliere dell’oro. Il modello stima coefficienti, medie e deviazioni standard solo con gli ultimi 60 esempi validi di cui è già noto l’esito, con almeno 36 osservazioni. Penalità ridge 10, intercetta libera. Una previsione sopra +0,005 produce un long, sotto −0,005 uno short, altrimenti liquidità. Le coppie di mesi attraversate da buchi di quotazione sono escluse.
5. **Tra fine e inizio mese.** Ogni giorno feriale alle 16:00 di Londra il target è long dal 25 del mese fino al 4 incluso. Negli altri giorni è liquidità.
6. **Sera–mattina.** Si acquista alle 16:00 di Londra dal lunedì al giovedì e si chiude alle 08:00 del giorno feriale seguente. Se manca la candela prevista, si esce alla prima opportunità secondo le regole documentate nel codice.

Per ciascuna regola il segnale si forma alla chiusura M15 e si esegue alla prima apertura disponibile, su ask per acquistare e bid per vendere. Il budget iniziale di ciascun ingresso è l’85% del patrimonio liquidabile, con arrotondamento per difetto a once intere. Finché il segnale mantiene il medesimo verso si mantiene la quantità. Nessun rendimento sul contante. Il modello base applica 0,05 USD/oncia per lato e un costo annuo del 3% sul controvalore mantenuto oltre la mezzanotte UTC. Lo stress usa 0,15 USD e il 6%. Sono approssimazioni uguali per tutti. Le tariffe storiche long e short del broker, il suo orario di rollover, le imposte e lo slittamento effettivo potrebbero cambiare i risultati. Il drawdown considera le chiusure M15 e le uscite, quindi eventuali peggiori escursioni intrabar restano escluse.

## Verifica per periodo e ritardo delle informazioni

Le regole sono state fissate prima del calcolo. I prezzi dell’oro nei due periodi erano già stati consultati nel progetto per altre strategie. Nel modello sono state usate quotazioni 2003–2008 e 2010 anche per l’inizializzazione e l’addestramento causale. Il saldo del periodo 2017–2026 è continuo, anche a cavallo del 2021. Le percentuali nelle prime due colonne indicano il rendimento cumulativo di ciascuna parte di quel conto. L’ultima colonna usa gli stessi costi base con un ritardo macro di sette giorni anziché tre.

| Metodo | 2017–2021 | 2022–13 nov 2026 | Peggior anno completo 2017–2025 | Saldo recente con ritardo 7 giorni, USD |
|---|---:|---:|---:|---:|
| Dollaro debole contro euro | −2,52% | 33,33% | −11,53% | 12.803,49 |
| Tasso reale in discesa | 1,78% | 37,94% | −10,54% | 14.229,49 |
| Dollaro e tasso concordi | −28,35% | −4,09% | −17,93% | 6.886,95 |
| Regressione mensile | −24,34% | 10,35% | −12,64% | 7.093,59 |
| Tra fine e inizio mese | −1,13% | 14,64% | −6,16% | — |
| Sera–mattina | −7,06% | 53,13% | −8,65% | — |
| Momentum oro a sei mesi | 13,00% | 60,06% | −8,59% | — |
| Oro mantenuto | 31,75% | 87,34% | −6,12% | — |

Le osservazioni macro incluse nel segnale hanno almeno tre giorni civili. Se un fattore risale a oltre dieci giorni prima della decisione, resta inutilizzato. Il controllo alternativo applica sette giorni di ritardo. Le serie sono il cambio di riferimento BCE e il rendimento DFII10 della Federal Reserve. Si tratta dello storico disponibile alla data di estrazione. Le 2.643 osservazioni sui tassi controllate in 21 archivi annuali ALFRED concordano con i dati attuali. Il confronto copre una parte delle date e riguarda solo il tasso. [Fixing valutari BCE](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) · [Tasso reale USA DFII10](https://fred.stlouisfed.org/series/DFII10) · [Versioni storiche ALFRED](https://alfred.stlouisfed.org/series?seid=DFII10)

## Capacità predittiva e confronto con l’oro passivo

La verifica copre 118 previsioni con esito mensile osservabile, da gennaio 2017 a ottobre 2026. Nei 77 mesi con un segnale long o short il modello indovina il segno in 35 casi (45,5%). L’errore quadratico medio espresso come radice è 4,56 punti percentuali di rendimento logaritmico. Prevedere sempre zero produce 4,32 punti, mentre usare la media degli ultimi rendimenti disponibili produce 4,27 punti. L’ultima decisione di novembre 2026 manca di un esito mensile completo.

Una diagnostica successiva alla simulazione regredisce i rendimenti mensili netti di ogni strategia sui rendimenti netti dell’oro passivo, con intercetta e liquidità a rendimento nullo. Per il metodo sera–mattina la sensibilità stimata al riferimento è 0,26 e l’intercetta annualizzata aritmeticamente è +0,96 punti percentuali. L’intervallo approssimato al 95% va da −3,16 a +5,09. I dati sono compatibili sia con un piccolo vantaggio sia con uno svantaggio, una volta considerata l’esposizione all’oro. Si utilizzano 118 mesi completi e errori standard Newey–West con tre ritardi. Nel file esposizione.json sono riportati gli intervalli individuali e i valori p corretti con il metodo di Holm per le sei regole esaminate in questa prova. Il confronto non corregge per tutte le ricerche precedenti del progetto.

Una seconda implementazione ha replicato i 382 record mensili esportati per i due ritardi, incluse le date delle osservazioni, le posizioni e le previsioni del modello. Una verifica separata dei 40 registri delle operazioni ha riprodotto costi, saldi mensili, rendimenti annuali e drawdown.

## Rendimenti annuali con costi base

| Anno | Dollaro | Tasso | Accordo | Ridge | Fine mese | Notte | Momentum | Oro mantenuto |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2011 | 0,21% | 5,21% | −0,20% | 12,50% | 16,90% | 9,05% | 4,95% | 6,13% |
| 2012 | −6,12% | 2,85% | −6,14% | 4,52% | 1,51% | −1,66% | 0,20% | 3,39% |
| 2013 | −7,65% | −7,81% | 11,55% | −18,01% | −13,01% | −7,41% | −5,02% | −27,99% |
| 2014 | −2,94% | −8,38% | −10,46% | −0,31% | −9,46% | −12,95% | 1,91% | −4,53% |
| 2015 | −10,57% | −0,81% | −2,17% | −5,25% | −9,19% | −1,50% | −0,34% | −12,54% |
| 2016 | 4,00% | 10,02% | 8,49% | 3,70% | 8,67% | 2,64% | 0,71% | 4,73% |
| 2017 | 1,92% | −2,46% | −9,18% | −12,64% | −0,73% | −3,21% | −0,58% | 8,01% |
| 2018 | −0,76% | −4,23% | −4,11% | −5,64% | −6,16% | −8,65% | −6,85% | −3,81% |
| 2019 | −0,12% | 7,06% | −5,09% | −5,90% | −2,86% | 1,77% | 12,26% | 13,00% |
| 2020 | 9,07% | 13,77% | 5,63% | 8,38% | 10,90% | 0,62% | 18,91% | 19,53% |
| 2021 | −11,53% | −10,54% | −17,93% | −10,01% | −1,49% | 2,65% | −8,59% | −6,12% |
| 2022 | 0,91% | −1,16% | −1,57% | −8,65% | 3,50% | −5,78% | −1,29% | −3,16% |
| 2023 | −1,81% | −4,03% | −13,81% | −4,87% | −1,46% | 5,63% | −1,85% | 9,94% |
| 2024 | 7,73% | 13,58% | −1,92% | 5,95% | 9,37% | 15,15% | 17,88% | 24,42% |
| 2025 | 17,43% | 37,96% | 11,32% | 26,45% | 9,90% | 17,76% | 49,32% | 63,83% |
| 2026 parziale | 6,37% | −7,19% | 3,54% | −5,22% | −6,48% | 13,47% | −6,14% | −13,67% |

## Riprodurre i calcoli

Dalla cartella estratta del pacchetto, eseguire con Python 3, NumPy e il database dei fusi orari. I file compressi contengono i bid/ask storici XAU/USD provenienti da archivi Dukascopy ridistribuiti da terzi e i dati recenti HistData aggregati dai tick. I metadati identificano fonti, controlli di fuso e copertura. Tutte le quotazioni per l’inizializzazione sono necessarie per riprodurre il modello statistico.

```bash
mkdir -p replica
python3 studio_macro.py replica/sviluppo.json macro.json oro-2003-2008.json.gz oro-pre2013.json.gz xauusd-2013-2021.json.gz --start 2011-01-01 --end 2017-01-01
python3 studio_macro.py replica/verifica.json macro.json oro-2003-2008.json.gz oro-pre2013.json.gz xauusd-2013-2021.json.gz aligned-2022-2026.json.gz --start 2017-01-01 --end 2026-11-14
python3 esposizione.py replica/verifica.json replica/esposizione.json
```
