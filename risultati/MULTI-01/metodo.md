# Come leggere i backtest multiasset

Ogni regola opera su un singolo strumento e confronta tre conti in dollari. Il primo segue la regola, il secondo investe regolarmente nello stesso strumento e il terzo nell’ETF globale. Sulla linea globale i due PAC coincidono e contano come un unico confronto economico. I tre conti ricevono 10.000 USD all’avvio e 500 USD il primo giorno di ogni mese successivo. Dal 2019 al 2025 i versamenti sommano a 51.500 USD, capitale iniziale incluso. Per il conto ETC sul periodo 2022–2025 il totale è 33.500 USD. [Disegno iniziale e parametri congelati](prereg/initial-96.json) · [Calendario preregistrato dell’ETC](prereg/effective-96.json) · [Disegno eseguito, inclusa la custodia dell’oro](prereg/effective-96-v2.json)

## Quando viene presa la decisione

I segnali usano le chiusure native dello strumento. La prima esecuzione possibile avviene alla successiva chiusura disponibile. Prima dell’avvio servono almeno 252 osservazioni e il motore rifiuta lacune superiori a 14 giorni di calendario nell’intervallo di test. Per ogni configurazione ricalcola i segnali su due prefissi della storia e verifica che i target già formati restino identici.

I versamenti arrivano nelle stesse date di calendario anche nei fine settimana. Ciascun conto può investirli dal primo prezzo disponibile sul suo mercato. La valutazione giornaliera usa l’ultimo prezzo noto quando il mercato è chiuso. Chiusura di borsa, fixing BCE e riferimento crypto possono cadere a ore diverse della stessa data. I confronti giornalieri e i drawdown incorporano questa asincronia. L’eventuale cambiamento di target ha effetto dopo la conferma del segnale. Il capitale rimasto liquido rende zero.

Le serie di rendimento totale degli ETF, gli eventuali NAV dei veicoli e i fixing o riferimenti spot servono a simulare i prezzi. Il manifest dei dati identifica la fonte effettiva per ogni linea. L’acquisto al valore di riferimento successivo e il dimensionamento frazionario al prezzo di valorizzazione sono ipotesi. Le quote del conto simulato possono includere frazioni non acquistabili sul mercato effettivo, specialmente per l’ETC. Un ordine in borsa inviato prima della chiusura o una sede crypto può ottenere un prezzo differente. Le spese del veicolo già riflesse nella serie restano incluse nel prezzo.

## Regole iniziali

Le 96 configurazioni appartengono a otto lotti misti da dodici. I parametri indicano numeri di osservazioni native. Una finestra di 252 sedute copre un intervallo di calendario più breve su BTC ed ETH.

| Famiglia | Regola verificabile | Configurazioni |
|---|---|---:|
| Medie semplici | Investire quando il prezzo supera la media a 200 sedute, oppure quando la media a 50 supera quella a 200. | 14 |
| Momentum temporale | Investire quando il rendimento rispetto a 126 o 252 chiusure prima è positivo. | 14 |
| Breakout | Entrare quando la chiusura supera il massimo delle 55 o 100 chiusure precedenti. Uscire sotto il minimo delle 20 o 50 precedenti. | 14 |
| Ritorno alla media | Entrare sotto la media delle 10 o 20 chiusure precedenti meno 1,5 o 2 deviazioni standard campionarie. Uscire al ritorno sulla media. | 14 |
| Volatilità | Dividere il budget annuo del 12% o 18% per la volatilità dei rendimenti log a 21 o 63 sedute. Limitare a 100% e arrotondare per difetto a passi del 25%. | 14 |
| Medie esponenziali | Investire quando la media esponenziale veloce supera quella lenta, su finestre 16/64 o 32/128. | 14 |
| Controllo del drawdown | Uscire quando la perdita dal massimo a 126 sedute raggiunge il 15%. Rientrare quando torna entro il 5%. | 7 |
| Consenso del momentum | Investire un terzo del patrimonio per ciascun rendimento positivo sulle finestre di 63, 126 e 252 sedute. Applicato alle tre linee azionarie e alle due crypto. | 5 |

Le regole sono adattamenti espliciti per conti long/flat, con esposizione massima pari al capitale. Il dimensionamento per volatilità usa la deviazione standard e quattro passi di investimento. Lo studio di Moreira e Muir motiva la domanda sul rischio variabile e impiega un differente dimensionamento. Le finestre, i costi e la soglia di perdita restano quelli della presente campagna. [Meb Faber](https://mebfaber.com/timing-model/) · [Moskowitz, Ooi e Pedersen](https://doi.org/10.1016/j.jfineco.2011.11.003) · [Brock, Lakonishok e LeBaron](https://doi.org/10.1111/j.1540-6261.1992.tb04681.x) · [Moreira e Muir](https://www.nber.org/papers/w22208)

## Quanto costa operare

Ogni acquisto e vendita paga una componente proporzionale, comprensiva di spread e slippage ipotizzati, e una componente fissa. Per esempio, l’ordine base da 500 USD sul PAC globale costa 1,15 USD e quello sulla crypto costa 4,25 USD. Il riferimento per il costo crypto è la fascia taker spot senza sconto, più cinque punti base di attrito. Le tariffe del modello valgono per l’intero periodo a fini di confronto e differiscono dai possibili listini storici, spread e scaglioni del singolo conto. [Listino spot di riferimento](https://www.kraken.com/pro/fees) · [Commissioni valutarie](https://www.interactivebrokers.com/en/pricing/commissions-spot-currencies.php) · [Commissioni titoli](https://www.interactivebrokers.com/en/pricing/commissions-stocks.php)

| Strumento | Base, punti base + USD per ordine | Stress, punti base + USD per ordine |
|---|---:|---:|
| ETF globale | 3 + 1 | 6 + 2 |
| ETF S&P 500 | 2 + 1 | 4 + 2 |
| ETF Nasdaq-100 | 3 + 1 | 6 + 2 |
| BTC o ETH spot | 85 + 0 | 125 + 0 |
| ETC oro | 8 + 4 | 16 + 8 |
| EUR/USD spot | 1 + 2 | 2 + 4 |

Sulla linea Xetra-Gold il prezzo di borsa in EUR è convertito in USD al fixing BCE della stessa data. Lo storico registra 277 sedute prima del 2022. Ai conti che detengono l’ETC si applica lo 0,36% annuo sul controvalore detenuto, pro rata per giorno in entrambi gli scenari. L’emittente indica una custodia dello 0,025% mensile prima dell’IVA e rimanda al singolo depositario per l’addebito all’investitore. La simulazione ipotizza l’intero trasferimento del costo. [FAQ Xetra-Gold](https://www.xetra-gold.com/en/investing-in-gold/faqs/)

La linea Forex converte USD disponibili in EUR senza leva. In base entrambi i depositi valutari sono infruttiferi. Lo stress applica al controvalore degli euro un costo del 2% annuo ripartito per giorno di calendario, incluso il fine settimana e anche nel PAC EUR. È una sensibilità esplicita. I risultati riguardano la detenzione della valuta a pronti, con fiscalità, remunerazione dello specifico conto e contratti a margine fuori dal modello.

Gli ordini inseguono il peso target dopo i costi. Un nuovo ordine è valutato quando il target cambia o quando si versa capitale. Il motore evita ordini economicamente inferiori alla commissione fissa. Il valore di liquidazione deduce anche il costo della vendita residua. Per questo il campo dei costi già pagati può essere integrato dai campi separati di riserva finale e costo di detenzione valutaria. [Motore](../../lean/multiasset/engine.py) · [Test del ritardo di esecuzione e dei costi](../../tests/test_multiasset_engine.py)

## Quale definizione di vittoria usare

Per sei linee il periodo completo va dal 2019 al 2025 e il campione per motivare le ipotesi successive comprende 2019–2022. Per Xetra-Gold il primo dato risale a novembre 2020. Le 252 chiusure di inizializzazione spostano la partenza al 2022. Il solo anno di sviluppo dell’ETC è il 2022, il conto continuo copre quattro anni e il PAC globale è riavviato nelle stesse date. I confronti fra saldi su orizzonti differenti richiedono perciò una lettura separata. La verifica storica copre il 2023–2025. Ogni finestra riparte da 10.000 USD, mantiene la storia già nota per inizializzare gli indicatori e riavvia i versamenti. Il saldo di verifica rappresenta così un investitore che inizia nel 2023.

Il campo `beats_both` richiede un saldo superiore a entrambi i PAC alla fine della finestra. Il campo `annual_wins_both` elenca gli anni completi in cui il rendimento ponderato per il tempo supera entrambi. Il campo `annual_and_risk` richiede tale superiorità in ogni anno completo della finestra e un drawdown massimo del 35%. Il drawdown è misurato sul valore di liquidazione giornaliero corretto per i versamenti. Queste misure permettono di distinguere quanto patrimonio si è accumulato e quanto è stata stabile la superiorità. La verifica sullo storico 2023–2025 e il confronto di molte configurazioni lasciano aperta la validazione prospettica.

## Dalle letture alle ipotesi

In *Algorithmic Trading* di Ernest Chan, i capitoli 2–5 motivano la ricerca del ritorno alla media, mentre il capitolo 6 tratta il momentum tra sedute. Qui la normalizzazione rispetto alla media precedente e il rendimento retrospettivo sono due ipotesi distinte. In *Advanced Futures Trading Strategies* di Robert Carver, le strategie 5–9 confrontano orizzonti e intensità del trend e le strategie 26–27 studiano il ritorno rapido alla media. L'adattamento a sette conti spot impiega soltanto capitale disponibile, costi per ordine e segnali alla chiusura successiva. Il calendario e i parametri testati sono espliciti nel disegno. [Scheda dell’editore per Chan](https://www.wiley.com/en-us/algorithmic-trading-winning-strategies-and-their-rationale-p-9781118676998) · [Registro delle letture e dei capitoli verificati sul Debian](../../lean/forex/Letture.md)

La distinzione fra sviluppo e validazione riprende il problema discusso da Robert Pardo nel capitolo 11 di *The Evaluation and Optimization of Trading Strategies*. Il controllo di selezione multipla segue la domanda trattata da David Aronson nei capitoli 6 e 8 di *Evidence-Based Technical Analysis*. Per MULTI-01 abbiamo calcolato la sensibilità statistica dopo aver visto i risultati principali e conservato entrambe le lunghezze di blocco, con tutte le regole e tutti i confronti. [Calcolo su 118 regole e due PAC](statistica/README.md)
