# Astra Pro · Swing, scalping e confronto con il passivo

Dal 1 gennaio 2017 al 30 settembre 2026 la regola ETH giornaliera a doppia conferma ed esposizione variabile, già congelata, ha il CAGR storico più alto. Con il limite del 35% di drawdown giornaliero, guida **QQQ investito quando il suo rendimento a 252 sedute supera quello di SPY**, con revisione mensile. VT è il benchmark globale. Lo scarto di QQQ sul proprio PAC dipende in gran parte dal 2022. Tutti gli esiti in tabella sono simulazioni storiche, in USD con 10.000 iniziali, costi base e zero versamenti successivi. [Classifiche con deposito e costi selezionabili](dashboard.html) · [Classifica allargata ai precedenti esperimenti](classifica-archivio.json.gz)

| Mercato | Strategia | Periodo | Ann. netto | PAC proprio | VT | DD giornaliero | Operazioni chiuse/anno | Durata media | Costi cumulati USD | Verifica |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| ETH spot | EMA 16/64, 2 chiusure e peso variabile | gen 2017–set 2026 | 109,28% | 79,74% | 12,44% | 59,81% | 2,05 | 104,3 g | 1.272.719 | Genitore congelato, ordini replicati |
| ETH spot | Breakout 40/20 | gen 2017–set 2026 | 105,28% | 79,74% | 12,44% | 72,38% | 2,36 | 76,8 g | 713.362 | Nuova regola, due sedi e test di capacità |
| QQQ | Momentum relativo mensile rispetto a SPY | gen 2017–set 2026 | 23,27% | 21,38% | 12,44% | 28,56% | 0,51 | 452 g | 118 | Conti riconciliati, replica a prezzi d’apertura |
| EUR/USD CFD | Breakout iniziale, 5 minuti | gen 2017–set 2026 | −1,12% | −3,91% | 12,44% | 10,39% | 249,11 | 4,34 min | 1.196 | Tick bid/ask e secondo feed su 2023–24 |

La classifica comprende i passivi sullo stesso strumento. I costi in dollari nelle righe ETH si applicano a capitali che nel modello arrivano a milioni. Il NAV considera anche il costo stimato di liquidare l’ultima posizione aperta. I flussi successivi entrano a inizio mese con lo stesso calendario. Nei derivati i costi netti comprendono il funding incassato o pagato e le commissioni di liquidazione addebitabili al collaterale. Le imposte personali restano escluse. Il file analitico contiene CAGR, TWR cumulato, XIRR, saldo, capitale apportato, rendimenti per anno, peggior anno, recupero, costi, esposizione e ordini. [608 righe per date e scenari](classifiche.json.gz) · [Modello contabile di ciascuna riga](../../lean/ciclo05/report.py)

![Patrimonio simulato e drawdown di ETH e QQQ nel confronto comune](percorsi.png)

## Dove regge il vantaggio

**ETH.** Sul periodo comune il breakout batte il PAC in cinque dei nove anni completi. Dal 2020 il suo CAGR scende al 73,62% con DD del 57,83%, contro 56,62% del PAC ETH e 12,37% di VT. Gli eseguiti del modello dipendono dalla quantità disponibile al prezzo d’apertura. Con tetto dell’1% del volume precedente la strategia prevale; con lo 0,10% rende 79,48% contro 77,12%; con lo 0,01% rende 56,42% contro 64,24%. Dal 2018 il breakout rende 56,67% su Kraken e 46,99% su Bitstamp. La doppia conferma con peso variabile rende rispettivamente 49,85% e 49,94%. Anche l’ordinamento tra le due strategie cambia sede. Il test annuale walk-forward del filone swing ETH D1 rende il 35,70% annuo dal 2020 contro 56,62% del PAC. [Volumi, regimi e finestre mobili](../SWING-05/README.md) · [Controllo tra sedi](../AUDIT-05/README.md)

**QQQ.** Il confronto mensile è fra QQQ e SPY usando soltanto chiusure precedenti. La strategia mantiene liquidità USD quando QQQ resta indietro. Il controllo assoluto, che chiede soltanto un rendimento proprio positivo, rende 20,15%. Il PAC QQQ rende 21,38%, con drawdown giornaliero del 35,12%. La strategia relativa batte il PAC in quattro anni su nove, contando anche scarti inferiori a un punto base. Nel 2022 guadagna lo 0,96% contro −32,58% del PAC; nel 2023 guadagna il 27,70% contro +54,86%. Rimuovendo il solo 2022 dal prodotto dei rendimenti, il patrimonio relativo è il 77,66% di quello passivo sugli altri periodi. È un’attribuzione a posteriori. Con costi avversi e zero apporti rende 23,22% contro 21,37%. Con 500 USD al mese e costi base termina a 275.144 USD su 68.000 versati, con TWR annuo 23,21% e XIRR 23,79%. Le altre tre applicazioni della stessa regola, BTC, ETH e SPY, terminano sotto il proprio passivo. [Conti mensili, incluso lo storico nativo](relativa/conti.json.gz) · [Specifica e fonti](relativa/specifica.json)

**QQQ con quote intere e prezzi negoziati.** In 320 controlli abbiamo variato dati del segnale, prezzi d’apertura/chiusura, frazioni, costi e versamenti, usando gli stacchi e i pagamenti delle distribuzioni pubblicati da Invesco. Dal 2017 con quote intere all’apertura la regola rende **22,40% contro 21,27%** del PAC e **18,13%** del controllo passivo con obiettivo al 75% all’acquisto. Il DD di QQQ relativo è **28,44% giornaliero**, fino al **30,27%** considerando gli estremi delle barre. Dal 2018 i segnali costruiti con il NAV dell’emittente per QQQ e la serie di SPY coincidono con i primari. La gamba SPY e i prezzi di esecuzione sono condivisi nel controllo con l’emittente. Si simulano prezzi battuti all’apertura, con costi e senza una ricostruzione dell’asta per quantità. [Protocollo](qqq-controllo-protocollo.json) · [Fonti e date](qqq-verifica/fonti.json) · [Conti alternativi](qqq-verifica/conti.json.gz) · [Ordini in quote intere](qqq-verifica/eseguiti.json.gz)

**Scalping.** Tutte le 12 configurazioni perdono in valore assoluto nel periodo comune. Su EUR/USD il PAC dello stesso CFD perde il 3,91% annuo, anche per il finanziamento ipotizzato. La regola quasi in pari QI5 produce 15 operazioni su EUR/USD e quattro su XAU/USD. I primi otto modelli perdono nelle repliche HistData ed Exness sul 2023–24. Nel lotto B alcune varianti registrano tra zero e cinque operazioni per mercato nel biennio. Il ritardo, l’ordine degli eventi al millisecondo, i gap e i riempimenti al 50% sono registrati. La profondità al prezzo visualizzato resta sconosciuta; il lotto successivo di capacità richiede quantità quotate sullo stesso prodotto. [Fattibilità di quattro strumenti, metodi e risultati](../SCALP-05/README.md) · [Replica B e divergenze di feed](../AUDIT-05/APPENDICE-B.md)

**Short sul perpetual.** Sul medesimo contratto lineare Binance USD-M, dal 2020 a settembre 2026 aggiungere −0,5 di esposizione nelle fasi inattive del breakout riduce il CAGR da 25,3% a 17,5% su BTC e da 15,7% a −13,2% su ETH. Nessuno dei due modelli attivi viene liquidato. Gli otto scenari con liquidazione corrispondono a quattro eventi distinti sui PAC del perpetual, privi di apporti. La versione storica usa il mark avverso dell’ora e riserva la commissione anche nella soglia. Su ETH base il saldo simulato si azzera il 18 giugno 2022. Il primo minuto che attraversa la soglia ammette residui fra 0 e 312,40 USDT. L’eseguito reale resta ignoto. Il vecchio motore tenta una divisione per zero dopo la rovina; il registro indipendente conferma la traiettoria fino al giorno precedente e ricostruisce la perdita. Il relativo indice a zero viene conservato. [Conti, flussi e trade](perpetual/conti.json.gz) · [Registro degli eseguiti](perpetual/eseguiti.json.gz) · [Commissione nominale e addebitabile](perpetual/clearance.json) · [Mark a un minuto e regole di liquidazione](../AUDIT-05/APPENDICE-B.md)

## Come contare le prove

| Lotto | Eseguito | Controlli |
|---|---|---|
| Swing A | 8 regole × 2 mercati × 2 frequenze = 32 combinazioni spot | 1.904 conti tra PAC, periodi, ritardi, costi e apporti; le tre serie ETH precedenti conservano i medesimi 4.125 target ciascuna |
| Short A | 2 regole × 2 contratti = 4 combinazioni | 120 conti inclusi passivi dello stesso perpetual, funding reale e ritardo; 36 combinazioni swing e derivati complessive nel primo lotto |
| Swing B | 2 varianti ETH e un passivo di controllo | 144 conti; abbassare il target al 40% all’ordine lascia crescere l’esposizione durante le salite |
| Scalping A e B | 8 combinazioni iniziali e 4 successive | 240 conti e scenari; 32.328 esecuzioni replicate su HistData nel 2023–24; secondo feed Exness |
| Rotazione relativa mensile | 4 confronti di mercato, ciascuno con ABS e PAC | 120 scenari, 360 conti con NAV indipendente, fino a due sedi crypto indipendenti |
| Verifica indipendente swing | Lotti A e B | 576 conti e 260.365 esecuzioni ricostruite nei campioni verificati |
| Controlli successivi | Capacità ETH, ETF in titoli reali, selezione cronologica e confronto tra tariffe | Gli scenari di esecuzione e il ricalcolo di un genitore restano collegati all’ipotesi originaria |

I tre worker hanno prodotto motori e registri distinti. Il coordinatore ha integrato contabilità derivati, classifiche, servizio e controlli ETF. Le istruzioni e i dati iniziali partono da [199d4fc](https://github.com/kevinhernandez357apple-debug/quant-monitor/commit/199d4fc21e314e1fd8179d51cc0e165e69f85034). Le fonti pubbliche contengono regole e adattamenti con riferimenti ai passaggi effettivamente letti e impronte dei nove libri. Lo storico nativo dipende da asset e warm-up, BTC D1 dal 2013, ETH dal 2015, CFD da giugno 2009; i confronti tra mercati usano date comuni. [Bibliografia](bibliografia.json) · [Protocollo coordinato](protocollo.json) · [Ipotesi swing](../SWING-05/protocollo.json) · [Ipotesi scalping](../SCALP-05/protocollo.json) · [Secondo lotto scalping](../SCALP-05/protocollo-b.json)

**Selezione fra strategie e mercati.** La classifica estesa confronta 162 conti dal 2017 e 182 dal 2020, inclusi i 97 portafogli del precedente catalogo, con curve equivalenti identificate. Il bootstrap sincronizzato su blocchi da 20 giorni considera 214 e 232 differenziali distinti, con 999 repliche. Il p corretto minimo è rispettivamente 0,835 e 0,135. Nessun risultato supera la soglia del 5%. Otto confronti logaritmici sul secondo periodo hanno denominatore nullo dopo la liquidazione ETH. Le griglie storiche su GOLD e i canali, con modelli e prodotti diversi, sono dichiarati fuori da questo test. Nella selezione annuale sui 13 conti del lotto relativo, con tre anni di addestramento e DD in addestramento ≤35%, la scelta per il 2022 era il PAC QQQ, che perse il 33,3% in quell’anno. Nel 2025 la scelta era BTC con momentum assoluto, che perse l’8,9% contro +22,6% di VT. Il risultato annuale quantifica anche il costo della scelta del mercato. [Inferenza](inferenza.json.gz) · [Classifica con archivi e duplicati](classifica-archivio.json.gz) · [Specifica di selezione](selezione-protocollo.json) · [Scelte annuali, incluse quelle perdenti](selezione-annuale.json.gz)

## Ricerca automatica e osservazione

Il servizio orario preesistente ha completato ETH-NEUTRAL75 alle 02:35 UTC. Dopo la prima matrice è stato avviato una volta anche dal coordinatore. Nella stessa invocazione systemd ha letto le impronte degli esiti, generato e congelato la specifica mensile alle 03:12:30 UTC, simulato i quattro mercati e riconciliato 360 conti. Scarto massimo fra NAV per quota **5,12 × 10⁻¹²**. Un secondo avvio ha verificato le impronte e conservato il lavoro già concluso. Il prossimo esperimento preregistrato cambia soltanto la frequenza di revisione da mensile a trimestrale sull’intero universo. [Risultati che hanno attivato la coda](prima-esecuzione.json) · [Specifica generata](relativa/specifica.json) · [Ricevuta dell’esecuzione](relativa/esito.json) · [Prossimo lotto](prossimo.json) · [Codice della coda](../../lean/ciclo05/queue.py)

Le osservazioni ETH spot e QQQ mensile hanno versioni e ricevute successive al congelamento. Sul primo passaggio ETH sono stati registrati cinque target e nessun ordine simulato eleggibile. Per QQQ il timer ha osservato la chiusura del venerdì, l’assenza di bid/ask di domenica e una decisione ancora in attesa della prossima seduta utile. Le misure prospettiche di performance restano in attesa. TradeX e Annaly hanno mantenuto i servizi esistenti; il controllo di continuità espone soltanto conteggi. [Protocollo ETH](prospettico.json) · [Ultima ricevuta ETH pubblicata](osservazione.json) · [Protocollo e stato QQQ](etf-osservazione/README.md) · [Ricevute dei servizi](continuita.json)

## Riproduzione

Da qualsiasi clone, la prima riga legge solo file pubblici e richiede Python 3.11 o successivo. Le altre richiedono i dati locali con le impronte indicate, NumPy, SciPy e, per i motori compilati, un compilatore C++.

```sh
python3 -m lean.ciclo05.verify
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo05.report
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo05.inference
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo05.legacy_rank
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo05.perpetual
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo05.clearance
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo05.qqq_verify
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo05.selection
```

Per ripetere i replay originali seguire le procedure distinte di [swing](../SWING-05/README.md), [scalping](../SCALP-05/README.md) e [audit indipendente](../AUDIT-05/README.md). Il pacchetto distribuisce registri simulati, definizioni e impronte dei dati. [Manifest di integrità](manifest.json)

Il lotto in coda dopo la revisione trimestrale trasferisce il pullback giornaliero già definito a SPY e QQQ, con genitore EMA 16/64 e soglia invariata. La coda conserva l’esito del genitore prima di registrare l’esecuzione. [Ipotesi e criteri](ipotesi-successiva.json) · [Suite software e controllo della dashboard](software.json)
