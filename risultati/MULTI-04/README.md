# MULTI-04 · Quanto rende il segnale e quanto conta il mercato

Astra Pro, sul periodo comune dal 9 agosto 2016 al 27 novembre 2026 la regola ETH con doppia conferma rimane prima per rendimento. La dimensione variabile riduce le perdite durante i ribassi, al prezzo di una partecipazione minore ai recuperi. QQQ con momentum e filtro di ingresso è primo nel modello primario fra le alternative con drawdown giornaliero entro il 35%. I dati di apertura, di liquidità e intraday modificano sensibilmente il confronto. [Tutte le righe](confronti.md) · [Dashboard interattiva scaricabile](dashboard.html)

| Mercato e regola | CAGR netto | PAC strumento | DD su chiusure | Rendimento cumulato nei giorni ribassisti |
|---|---:|---:|---:|---:|
| ETH EMA 16/64, doppia conferma | 96,54% | 60,69% | 64,59% | −23,39% |
| ETH, stessa regola con peso per forza | 95,57% | 60,69% | 60,14% | −0,38% |
| BTC momentum a dodici mesi, spot | 59,96% | 56,36% | 82,76% | +109,96% |
| QQQ momentum con filtro d’ingresso | 17,00% | 18,95% | 28,56% | +18,18% |
| QQQ passivo, rischio stimato sui tre anni precedenti | 15,85% | 18,95% | 33,76% | +30,43% |
| VT passivo | 11,44% | 11,44% | 34,23% | +54,21% |

Ogni conto parte da 10.000 USD. La tabella usa costi base e zero versamenti. Gli altri tre scenari combinano costi base o avversi e apporti di zero o 500 USD al mese. Rendimenti e drawdown sono calcolati al netto dei costi modellati. Il TWR neutralizza i versamenti e lo XIRR ne considera le date. Per classificare ogni giornata si usa l’ultima informazione disponibile sullo strumento rispetto a 126 chiusure native prima. Un movimento superiore al 10% è rialzista, uno inferiore a −10% è ribassista, gli altri sono laterali. La colonna finale compone i rendimenti di questi giorni discontinui. I primi 30 giorni dei recuperi sono un’analisi supplementare che si sovrappone alle tre categorie. Il file riporta anche risultati annui, drawdown e recupero, capitale, ordini, costi, esposizione, PAC proprio e VT in ogni riga. [Dati completi e definizioni dei tre ordinamenti](classifiche.json.gz) · [Protocollo, fonti e costi](protocollo.json)

## Perdite, partenze e contributo degli anni

* ETH con doppia conferma ha chiuso undici delle 25 operazioni complete in perdita. In 12 delle 26 permanenze in liquidità il prezzo di ETH è salito. Il rialzo più grande perso in uno di questi intervalli è +56,59%, dal 15 marzo al 25 aprile 2020. Per BTC EMA si contano 19 perdite su 31 operazioni chiuse e nove rientri rapidi in perdita. Queste misure documentano i prezzi durante l’assenza e il turnover. Il costo opportunità non si somma contabilmente alle perdite già subite. [Attribuzione prima dei nuovi test](perdite-genitori.json) · [Intervalli in liquidità](rialzi-in-liquidita.json)
* Ridurre il peso di ETH nei ribassi e nelle fasi laterali ha guadagnato 4,45 punti di drawdown e ceduto 0,97 punti annui sul campione comune. La variante ha evitato parte delle perdite del 2018 e del 2022. Nei primi 30 giorni dei recuperi il rendimento concatenato è sceso da circa +2.041% a +825%. Sia genitore sia variante battono il PAC in quattro dei nove anni civili completi. Per QQQ quasi tutto il guadagno del filtro sul genitore, 0,14 punti annui, deriva dal 2022. Un’ulteriore seduta di ritardo porta il CAGR QQQ dal 17,00% al 15,55%. [Attribuzione anno per anno](attribuzione-anni.json) · [Sensibilità al ritardo](lotto-b/ritardo.json.gz)
* BTC EMA 16/64 dal 20 settembre 2010 raggiunge il **138,38% annuo** con drawdown del 70,40%, rispetto al 133,97% del PAC sulle stesse date. Le prime quotazioni sono una serie di riferimento e la capacità al prezzo indicato resta indimostrata. Su Bitstamp fra gli halving 2012–2016 il tetto all’1% del volume precedente riduce il CAGR EMA dal 250,61% al 224,88%. Si incontrano 149 ordini limitati. Su ETH cambio di data e di sede ridimensionano altrettanto la stima. [Storico più lungo per regola](massimi-nativi.json.gz) · [Cicli completi, parziali e partenze mobili](finestre/) · [Prezzi e capacità](verifica/README.md)
* Ogni gennaio la politica di selezione trova la miglior alternativa sui tre anni precedenti, congela la scelta e ricomincia con un conto autonomo per l’anno successivo. Entrambe le politiche, con o senza tetto storico del 35%, hanno selezionato il PAC BTC per il 2026. Dal 1º gennaio al 27 novembre il conto ha perso il 33,70% cumulato. La selezione illustra il rischio di cambiare mercato in base al vincitore passato. Le alternative sono state concepite su dati già osservati. [Scelte annuali e rendimento successivo](selezione-annuale.json.gz)

## Cosa è stato provato

Un coordinatore ha integrato le configurazioni comuni e i servizi. Tre filoni si sono occupati di prezzi e derivati, riscontro indipendente e audit TradeX. Il primo lotto ha provato quattro varianti long/liquidità per ciascuno dei quattro genitori crypto e una short per genitore, in tutto **20 configurazioni crypto**. I due filtri verificano se escludere un ingresso in un mercato debole o uscire dopo un arretramento dal massimo recente. I due dimensionamenti modulano l’investimento per volatilità o forza. Altri 17 confronti applicano le regole a ETF, ETC e valute o misurano l’effetto di un’esposizione passiva ridotta. Il lotto 04B aggiunge il controllo passivo QQQ stimato annualmente e quattro prove con ritardo. Quattro coppie di regole hanno prodotto le stesse esposizioni nel periodo comune. Restano **97 alternative nominali, 93 distinte**, quattro scenari ciascuna nella matrice spot ampliata. Sul periodo comune nessuna ha battuto il proprio PAC in ciascuno dei nove anni completi. [Ricevuta di esecuzione](esecuzione.json) · [Definizioni, fonti e adattamenti](protocollo.json) · [Decisione del lotto 04B](lotto-b/protocollo.json)

* Il dimensionamento per rischio riprende le strategie 3 e 4 di Carver, la forza le strategie 7–9, 12 e 13, le uscite la 21. L’adattamento esplicita finestra, soglia e arrotondamento. I confronti con esposizione passiva e la correzione per scelta multipla seguono Aronson, capitoli 5–6 e appendice sul position bias. I lavori primari sono il momentum su dodici mesi di Moskowitz, Ooi e Pedersen e la modulazione per rischio osservato di Moreira e Muir. Le soglie testate sono ipotesi del lotto. [Time Series Momentum](https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum) · [Volatility-Managed Portfolios](https://amoreira2.github.io/alan-moreira.github.io/VolPortfolios_published.pdf)
* **Controllo di esecuzione QQQ.** Con eseguiti al prezzo storico d’apertura, quote intere e 42 distribuzioni dell’emittente, il PAC rende il 18,84% con DD 34,97% a chiusura e 37,25% intraday. La strategia con filtro rende il 15,53% con DD 28,34% e 28,55%. Il passivo a rischio stimato ex ante rende il 15,86% con DD 33,60% e 35,80%. I due simulatori indipendenti concordano sui 23 pesi annuali. I valori di apertura sono riferimenti per la simulazione. [Dividendi, orari, quantità e conti](verifica/README.md) · [Pesi annuali](lotto-b/pesi-qqq.json)
* **Capacità ETH.** Dal 21 dicembre 2017 la variante per forza, con ordini limitati all’1% del volume precedente, rende il 42,33% annuo su Bitstamp e il 42,59% su Kraken. I due genitori rendono il 41,00% e il 40,29%. Il DD intraday della variante arriva almeno al 60,51% e al 65,67%. Con impatto aggiuntivo sui prezzi il rendimento scende al 41,42% e 41,92%. I due motori replicano inoltre 108 conti sugli stessi prezzi normalizzati e 27 serie di target. [Verifica separata e limiti delle fonti](verifica/README.md)
* **Perpetual BTC ed ETH.** Dal 2020 BTC momentum con esposizione −0,5 nelle fasi inattive rende il 36,44%, contro 32,02% del controllo long/liquidità sul derivato, 35,61% del PAC BTC e 48,26% del genitore spot. Tra i quattro genitori soltanto questo migliora sul derivato appaiato. Il DD è 67,57% a chiusura, con stima da estremi orari del 70,02%. Il vantaggio sul PAC scende a 0,19 punti con costi avversi. Funding effettivo, prestazioni nelle fasi laterali, dati di book, margine e limiti retrospettivi sono dettagliati per sede. [32 scenari e 64 conti](short/README.md) · [Classifiche su date comuni con i derivati](classifiche-periodo-derivati.json.gz)
* **Altri mercati.** Fra le valute la regola EMA a esposizione ridotta sullo yen ha il vantaggio più stabile sul proprio PAC. Rende −0,29% contro −4,23%. Il conto possiede yen per USD. Per l’oro XAU/USD a margine l’intero vantaggio del nuovo filtro sul genitore dipende da tre ingressi evitati a fine 2026. Su EUR/USD a margine nessuno dei 63 ingressi viene escluso. Xetra-Gold, valuta senza leva e CFD hanno serie, prezzi eseguibili e costi distinti. [Trasferimenti su quotazioni](trasferimenti-quotazioni.json.gz) · [Costi e finanziamento dei CFD](margine/README.md)
* Con 999 ricampionamenti con blocchi sincroni di 20 giorni e 113 confronti, il p-value minimo corretto è 0,538. Il controllo copre le alternative esplicite della matrice e i confronti diretti con i genitori. Le idee esplorate in campagne anteriori e la scelta dei dati rendono più ampio il processo di selezione effettivo. Le finestre di tre e cinque anni si sovrappongono. [Inferenza spot](inferenza.json) · [Inferenza sulle finestre comuni dei derivati](inferenza-periodo-derivati.json.gz)

## Raccolta e prossimo lotto

ETH-NEUTRAL75 cambia soltanto il peso del genitore ETH per forza nei periodi laterali, da 50% a 75%. Entrambi conservano il 25% nei ribassi e il 100% nei rialzi quando il segnale è attivo. Il piano prevede tre fonti, costi base e avversi, i due calendari dei versamenti e un'osservazione dal primo prezzo ricevuto dopo la decisione. Il timer può eseguire il job dal 29 novembre alle 02:35 UTC. La fotografia operativa conserva l'esito effettivamente osservato, inclusa la distinzione fra timer attivo, servizio terminato e risultato futuro. Lo storico antecedente alla preregistrazione resta esplorativo. [Protocollo e orario](osservazione-protocollo.json) · [Stato e ricevute](stato.json) · [Versioni e impronte](versioni.json)

I due libri prospettici TradeX mantengono il decoder congelato accanto alla lettura degli stop espliciti corretta. Gli aggregati per cinque sale, il conto condiviso, l’effetto del nuovo mark BTC e la raccolta Annaly hanno un rapporto separato. [Audit TradeX e Annaly](../TRADEX-04/README.md)

## Riproduzione

Per leggere i risultati sono sufficienti la dashboard offline e un lettore JSON con gzip. Per ripetere il calcolo servono i file di mercato degli hash del protocollo, NumPy e il motore di MULTI-03. I moduli di verifica documentano l’acquisizione delle fonti specifiche. I prezzi grezzi con limiti di redistribuzione, i messaggi e gli eseguiti personali restano nell’archivio locale.

Dalla radice, con gli input congelati disponibili, eseguire nell’ordine seguente. I protocolli versionati contengono le decisioni già fissate prima di ogni lotto.

```sh
python -m lean.multi04.longcash
python -m lean.multi04.matrix
python -m lean.multi04.followup
python -m lean.multi04.compare
python -m lean.multi04.cash_spells
python -m lean.multi04.historical
python -m lean.multi04.crossquotes
python -m lean.multi04.joint
python -m lean.multi04.report
python -m unittest discover -s tests
```

Il confronto con i perpetual richiede i dati locali descritti nel relativo rapporto prima di eseguire joint. I report specialistici riportano le invocazioni per le singole serie, le verifiche indipendenti e la disponibilità degli ordini ai prezzi osservati.

Per controllare il pacchetto pubblico senza dati privati basta eseguire `python3 -m lean.multi04.verify_packet`. Il comando verifica i digest di codice, risultati e protocolli e riconcilia il numero delle alternative e dei conti. Le cinque impronte dei driver privati TradingView della revisione 02 sono state ricontrollate. Gli adattamenti Pine conservano la validazione del loro lotto originario. [Rapporto TradingView precedente](../TRADEX-02/README.md) · [Impronte dei tre feed del prossimo lotto](lotto-b/input-eth-neutral75.json)
