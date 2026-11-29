# MULTI-03 · Nove mercati a confronto

Astra Pro, il massimo rendimento fra le 36 combinazioni iniziali sulle date comuni appartiene a ETH con EMA 16/64. Il suo 90,15% annuo netto si accompagna a un drawdown del 67,51% e a cinque anni civili sotto il PAC ETH su nove completi. Con il vincolo di drawdown del 35% la prima alternativa è QQQ momentum a dodici mesi, che riduce il drawdown del PAC QQQ dal 35,12% al 28,56% e rinuncia a 2,09 punti annui. Entrambi i confronti includono il PAC globale VT. [Tabella delle 63 alternative](confronti.md) · [Dashboard HTML da scaricare e aprire nel browser](dashboard.html) · [Revisione TradeX](../TRADEX-03/README.md)

## Risultati con le stesse date

Dal 9 agosto 2016 al 27 novembre 2026, 10.000 USD iniziali, zero apporti, costi base. Il TWR annualizzato misura la crescita composta al netto dei costi del modello. Il drawdown è la perdita dal massimo precedente del TWR liquidabile, misurata su tutti i giorni di calendario. L'ultima colonna conta gli anni civili completi sopra/sotto il PAC proprio. I periodi parziali 2016 e 2026 compaiono separatamente nella dashboard.

| Confronto | Alternativa | TWR annuo | DD massimo | PAC proprio annuo | Sopra/sotto |
|---|---|---:|---:|---:|---:|
| Massimo iniziale | ETH EMA 16/64 | 90,15% | 67,51% | 60,69% | 4/5 |
| Massimo dopo le varianti | ETH EMA 16/64, due chiusure di conferma | 96,54% | 64,59% | 60,69% | 4/5 |
| Massimo con DD ≤35% | QQQ momentum 12 mesi | 16,86% | 28,56% | 18,95% | 5/4 |
| Massima stabilità relativa dopo le varianti | JPY EMA 16/64, peso obiettivo 75% | −0,29% | 9,64% | −4,23% | 5/4 |
| PAC globale | VT | 11,44% | 34,23% | 11,44% | 0/0, nove pari |

Il PAC QQQ chiude a 59.770,14 USD e la regola QQQ a 49.790,07 USD. Con 500 USD al mese i versamenti complessivi ammontano a 71.500 USD. Il PAC QQQ chiude a 222.556,81 USD con XIRR del 18,35%, la regola a 196.322,02 USD con XIRR del 16,38% e VT a 146.401,45 USD con XIRR dell'11,73%. L'ETH con doppia conferma arriva teoricamente a 14.608.677,17 USD con XIRR del 90,33%. Il modello frazionario può arrivare a richiedere volumi incompatibili con un'esecuzione al prezzo usato. Nel confronto di sede successivo, 18 ordini della variante su Bitstamp e sei su Kraken richiedevano oltre l'1% del volume giornaliero anche usando la stima di controvalore più favorevole. [Classifiche originali e massimi storici](classifiche.json) · [Classifiche estese e conti con apporti](classifiche-estese.json) · [Capacità per sede](leader-fonti.json)

## Quanto conta il punto di partenza

Il massimo matematico sui diversi storici primari è BTC EMA 16/64, 138,38% annuo dal 20 settembre 2010, DD 70,40%, PAC sulle stesse date 133,97%. Il fixing precede la disponibilità del primo mercato con volumi verificati. In ciascuno dei 106 giorni di scambio Bitstamp del 2011 il controvalore totale dell'intera giornata restava sotto i 10.000 USD del conto di partenza. Lo storico Bitstamp dal 2011 permette di verificare il primo intervallo fra halving su scambi effettivi. Le quotazioni di chiusura e il volume di un giorno lasciano ignoti profondità e slippage per un ordine preciso. [Origine delle serie e condizioni di trading](fonti.md) · [Scambi, capienza e replica sulle borse](borse-crypto.json.gz)

| BTC EMA 16/64 | Strategia annua | PAC BTC annuo |
|---|---:|---:|
| 28 novembre 2012 – 8 luglio 2016 | 253,88% | 200,28% |
| 9 luglio 2016 – 10 maggio 2020 | 107,28% | 95,63% |
| 11 maggio 2020 – 19 aprile 2024 | 60,01% | 65,55% |
| 20 aprile 2024 – 27 novembre 2026, parziale | −8,54% | −3,72% |

Il primo replay del file BTC disponibile da gennaio 2015 comprende tre halving e due intervalli completi fra loro. Il file esteso comprende quattro halving e tre intervalli completi. Le date dei blocchi suddividono i risultati a posteriori. Tutte le regole decidono esclusivamente dai prezzi disponibili. [Replica a partire dai dati 2015](storico-2015/run-results.json) · [Intervalli, anni e finestre BTC](matrice/BTC.json.gz) · [Header dei blocchi](fonti-halving.json)

ETH segue le proprie fasi. Dal 20 luglio 2016 al 14 settembre 2022 EMA 16/64 rende il 158,41% annuo contro il 120,10% del PAC. Dal Merge al 27 novembre 2026 rende il 16,99% contro il 2,46%. Riavviando i portafogli a ogni inizio mese, la regola supera il PAC ETH con entrambi i modelli di costo in 47 finestre triennali su 87 e 39 quinquennali su 63. Per la doppia conferma i conteggi salgono a 48 e 41. Sul periodo comune di negoziazione Kraken/Bitstamp dal 19 ottobre 2017, la doppia conferma produce rispettivamente il 54,34% e il 53,46% annuo, con DD del 63,69% e del 63,64%. Cambiare soltanto la data iniziale modifica drasticamente il risultato pubblicizzabile. [Fasi e finestre ETH](matrice/ETH.json.gz) · [Confronto dei leader su prezzi indipendenti](leader-fonti.json) · [Aggiornamenti della rete Ethereum](https://ethereum.org/ethereum-forks/)

## Regole, costi e verifiche

Il protocollo conserva le quattro definizioni e l'ora di registrazione precedente alla matrice. EMA 16/64 ed EMA 32/128 usano chiusure native e avviano le decisioni dopo 64 o 128 osservazioni. Il momentum confronta il prezzo con l'ultima chiusura disponibile entro l'anniversario di dodici mesi prima. Il breakout confronta la chiusura con le 100 chiusure precedenti per entrare e le 50 precedenti per uscire. La prima esecuzione richiede un segnale già disponibile e la chiusura negoziabile successiva nel modello. Ciascuna finestra riparte da 10.000 USD e usa la storia anteriore soltanto per inizializzare gli indicatori. Le varianti a 252 barre rimangono nell'archivio precedente. [Protocollo e orari](protocollo.json) · [Motore](../../lean/multi03/core.py)

Il modello detiene lo strumento oppure USD, senza leva. Le spese per ogni acquisto e vendita sono 85/125 punti base per crypto, 3/6 più 1/2 USD per VT e QQQ, 2/4 più 1/2 USD per SPY, 8/16 più 4/8 USD per Xetra-Gold e 1/2 più 2/4 USD per le valute, nell'ordine costi base/avversi. Sull'ETC si applica custodia dello 0,36% annuo. Sul Forex si convertono USD per detenere EUR, GBP o JPY, con investimenti fino al 100% del capitale. Il benchmark valutario compra la stessa valuta e la detiene. La posizione JPY equivale a vendere USD contro yen. Gli interessi sono zero nelle serie primarie, con aggravio annuo del 2% sulla valuta detenuta nello stress. Le simulazioni escludono imposizione fiscale, interessi sul contante e staking. La custodia del cliente, i tassi di deposito, i minimi di negoziazione e le commissioni individuali restano da riconciliare con uno specifico intermediario. XAU/USD a margine dispone di registri separati. [Costi esatti](protocollo.json) · [Ricerca distinta sul CFD oro](../GOLD-363/README.md)

Per la verifica negoziabile, QQQ momentum scende dal 16,86% al **15,09% annuo**, DD 28,56%, eseguendo alle aperture osservate e gestendo esplicitamente i dividendi. L'accredito simulato avviene alla data ex, con possibile anticipo rispetto al pagamento. Dal 26 ottobre 2017 il medesimo algoritmo sulle chiusure dà 16,47% sul NAV dell'emittente e 16,28% sul riferimento primario. Il NAV ufficiale verifica la serie economica, le aperture verificano il diverso momento di esecuzione. Su JPY EMA 16/64 il passaggio all'acquisto su ask e vendita su bid dal 9 agosto 2016 al 13 novembre 2026 produce −0,52% annuo con segnali BCE precedenti oppure −1,13% con segnali propri del feed OTC. La replica al fixing BCE sulle stesse date dà −0,38%. Il derivato con tetto al 75% produce −0,40% annuo sui segnali BCE e −0,86% sui segnali del feed OTC, rispettivamente con DD del 9,52% e dell’11,89%. [Aperture ETF e distribuzioni](etf-apertura.json.gz) · [Bid/ask FX](fx-bid-ask.json.gz) · [JPY con tetto al 75% su bid/ask](yen-cap75-quotazioni.json) · [Sensibilità Fed con ritardo di otto giorni](valute-fed.json.gz) · [Verifica dei diritti e delle fonti](fonti.md)

## Selezione, varianti e prove negative

Per il walk-forward, il primo gennaio di ogni anno si sceglie la combinazione con rendimento più alto nei tre anni precedenti, con e senza vincolo di DD. Anche i PAC possono essere scelti. Dal 2020 tutti i nove strumenti e le quattro regole sono eleggibili. Nei sette segmenti successivi, incluso il 2026 parziale, la politica di massimo rendimento supera VT tre volte e il PAC dell'asset scelto una volta. Ad esempio, nel 2022 seleziona il PAC ETH sulla base dei tre anni precedenti e perde il 68,8%. Il registro pubblica il rendimento del mercato scelto meno VT e quello della regola meno il mercato scelto per ogni anno e scenario. Sono prove walk-forward su dati già esplorati. [Scelte congelate prima del replay annuale](scelte-annuali.json) · [Risultati annuali e attribuzione](walk-forward.json.gz)

Le prime sei varianti discendono da tre genitori selezionati nel 2019–2021 e sono valutate dal 2022. Altre sei discendono dai tre leader dell'intero confronto e misurano la sensibilità sul campione già visto. Ciascuna modifica soltanto la conferma su due chiusure oppure il peso obiettivo al 75% agli ordini. Fra un cambio di segnale e un versamento il peso effettivo può variare con il mercato. Per ETH la conferma aggiunge 6,39 punti annui e riduce il DD di 2,92 punti. Il 2017 contribuisce con +466,10 punti di rendimento annuo rispetto al genitore e il 2021 con +59,93. Nel 2022, 2023 e 2024 riduce il rendimento. Per QQQ la conferma perde 1,56 punti annui e aumenta il DD di 3,06. Il peso ridotto sullo yen lascia una perdita assoluta malgrado il primo posto per stabilità relativa. [Genitori scelti sui primi tre anni](genitori.json) · [Varianti dal 2022](varianti.json) · [Selezione dei leader](leader-selezionati.json) · [Differenze anno per anno](varianti-leader.json)

| Famiglia aggiuntiva | TWR annuo | Differenza dal proprio PAC |
|---|---:|---:|
| Ritorno alla media SPY su 20 sedute | 4,42% | −9,79 pp |
| BTC con budget di volatilità, 21 chiusure | 9,17% | −47,19 pp |
| VT, metà segnale EMA e metà momentum | 7,44% | −3,99 pp |
| BTC, adattamento privato TradingView Study 1.35 | 47,40% | −8,96 pp |
| Rotazione VT/Xetra-Gold contro paniere di apporti 50/50 | 9,24% | −1,41 pp |

Le ipotesi EMA, breakout e ritorno alla media si collegano a Robert Carver, *Advanced Futures Trading Strategies* (2023), strategie 7–9, 21 e 26. La rotazione riprende la famiglia relativa della strategia 19 e la regola mensile MULTI-02. Le soglie e i calendari sono quelli congelati del progetto. Il momentum annuale adatta il segno del rendimento passato di Moskowitz, Ooi e Pedersen a un conto spot long/cash. Il budget BTC del 18% e la finestra di 21 chiusure adattano l'ipotesi di riduzione dell'esposizione quando aumenta la volatilità. La media dei segnali verifica se due misure di persistenza si compensano. Lo Study usa una copia personale identificata da impronta e un adattamento giornaliero finanziato. La corrispondenza Pine sul grafico originale rimane distinta dalla prova in frequenza giornaliera. [Famiglie e risultati](famiglie.json) · [Time Series Momentum](https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum) · [Moreira e Muir, Volatility-Managed Portfolios](https://amoreira2.github.io/alan-moreira.github.io/VolPortfolios_published.pdf) · [Audit degli script](../TRADEX-02/pine-risultati.json)

Il punteggio di stabilità è la media delle frequenze di vittoria nei tre insiemi di annualità, trienni e quinquenni, richiedendo vantaggio positivo a entrambi i costi. Le finestre sovrapposte sono dipendenti. Il bootstrap usa 999 repliche a blocchi di 20 giorni e un massimo simultaneo sulle 53 configurazioni attive del lotto, inclusi mercati, famiglie e varianti. Il p-value corretto minimo è 0,320. Nessuna alternativa supera il PAC dello strumento in tutti i nove anni completi. Le campagne precedenti ampliano ulteriormente la selezione storica. Solo nuovi dati ricevuti dopo il congelamento possono aumentare l'evidenza prospettica. [Inferenza con tentativi inclusi](inferenza.json)

## Registri, automazione e riproduzione

Il lotto conserva 36 combinazioni originarie, 12 varianti attribuite e cinque famiglie aggiuntive. I dieci PAC comprendono nove strumenti e il paniere misto. Le 4.450 finestre strumento/periodo della matrice e i quattro scenari per conto sono confronti ripetuti. Il controllo sul vecchio motore coincide su 180 casi nelle date identiche 2023–2025. Un secondo calcolo delle scritture ricostruisce 2.172.292 NAV giornalieri e 41.300 ordini di 360 conti delle finestre comuni e massime. I NAV di fine mese si trovano nei nove archivi pubblici. Gli ordini con gli input di mercato restano in locale con impronte pubblicate. Il test sulla storia troncata verifica che le decisioni già emesse coincidano quando viene rimosso il futuro. [Indice registri](registri.json) · [NAV mensili](registri) · [Impronte e finestre per strumento](matrice/run-results.json) · [Impronte di codice e input](matrice/run-inputs.json)

Per ricostruire una singola riga, aprire l'archivio dello strumento nella directory matrice, selezionare la chiave di windows con le date desiderate, scegliere books, regola e scenario. Le colonne sono elencate in metrics e i quattro scenari in scenarios nello stesso file. vt contiene il conto globale alle stesse date. Prima della nascita di VT viene registrato come indisponibile. La finestra matched_VT consente il confronto successivo quando applicabile. Le annualità complete del conto continuo e i portafogli riavviati il primo gennaio sono verifiche distinte.

La nuova osservazione ha registrato dieci target iniziali, inclusi i genitori, i derivati e il PAC VT. Al controllo pubblicato ci sono zero prezzi con data successiva alla ricezione di un target. Il registro SQLite distingue prima osservazione, revisione del fornitore e target osservabile. Una sessione rimasta scoperta non genera un segnale retrodatato. La coda dedicata ha eseguito sotto systemd la replica invariata di QQQ in quattro scenari. Seguono tre job che modificano soltanto il giorno di riesame e che restano marcati come programmati. La coda Astra precedente ha completato BTC-VAR-MONTH. Sette regole della precedente osservazione restano in raccolta. L'audit TradeX richiede nuove istruzioni ricevute dopo l'attivazione e l'estratto broker autorizzato per riconciliare il risultato dell'utilizzatore. [Stato osservato dei servizi](stato.json) · [Protocollo dei prossimi tre job](lotto-successivo.json) · [Replica eseguita dalla coda](replica-qqq.json) · [Verifica degli arrivi TradeX](../TRADEX-03/receiver.json)

Dal checkout con input autorizzati in locale, Python con NumPy e SciPy e compilatore C++17, i comandi per le analisi sono i seguenti. Il modulo validation verifica l'impronta della copia personale autorizzata prima dell'esperimento Study 1.35. La matrice originaria può essere ricalcolata indipendentemente da tale copia. I protocolli congelati sono conservati. [Preparazione dei dati](fonti.md) · [Versioni e impronte del rilascio](versioni.json)

```sh
python3 -m lean.multi03.matrix --legacy-crypto
python3 -m lean.multi03.matrix
python3 -m lean.multi03.rank
python3 -m lean.multi03.validation
python3 -m lean.multi03.expanded
python3 -m lean.multi03.venues
python3 -m lean.multi03.quotes
python3 -m lean.multi03.leader_feeds
python3 -m lean.multi03.ledgers
python3 -m lean.multi03.report
```
