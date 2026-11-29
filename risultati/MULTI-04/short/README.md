# Quattro varianti short su BTC ed ETH per Astra Pro

Dal 1° gennaio 2020 al 27 novembre 2026 vendere allo scoperto durante il segnale inattivo ha migliorato **uno dei quattro genitori derivati**. È BTC con momentum a dodici mesi, passato dal 32,02% al 36,44% annuo netto. L'investimento passivo in BTC ha realizzato il 35,61%, mentre il genitore originale che alterna BTC spot e USD ha raggiunto il 48,26%. Il drawdown della variante short è arrivato al 67,57% sulle chiusure giornaliere e almeno al 70% considerando i mark orari. Le quattro varianti rimangono esplorative.

### Periodo esteso, 01-01-2020 – 27-11-2026

CAGR netto in USD su 10.000 USD senza apporti, costi base. Il controllo derivato conserva lo stesso prodotto, dati, orari, commissioni e funding. Il genitore spot conserva il motore e la tariffa spot della precedente campagna. DD orario è il limite superiore ricavabile dai mark estremi di ogni ora.

| Segnale | Short | Genitore derivato | Genitore spot | PAC asset | PAC VT | DD giornaliero short | DD orario short |
|---|---:|---:|---:|---:|---:|---:|---:|
| ETH EMA 16/64 | 32,72% | 34,81% | 44,70% | 44,23% | 11,26% | 67,96% | 75,69% |
| ETH EMA 16/64, conferma su due chiusure | 33,29% | 36,00% | 47,21% | 44,23% | 11,26% | 72,12% | 75,66% |
| BTC EMA 16/64 | 20,79% | 23,29% | 24,61% | 35,61% | 11,26% | 53,31% | 54,83% |
| BTC momentum a dodici mesi | 36,44% | 32,02% | 48,26% | 35,61% | 11,26% | 67,57% | 70,02% |

Con costi avversi, BTC momentum short conserva il 35,64% contro 31,49% del genitore derivato e 35,45% del PAC BTC. Il vantaggio sul passivo si riduce a 0,19 punti annui. Nei sei anni civili completi 2020–2025, ognuna delle quattro varianti ha superato il proprio PAC soltanto nel 2022 e nel 2025. Nel 2022 la variante BTC momentum ha perso l’8,6%, contro il 64,4% perso dal PAC. Nel 2023 ha realizzato il 44,7%, contro il 155,5% del PAC. In tutti e quattro i modelli il funding cumulato delle posizioni lunghe e corte è un addebito netto sul periodo esteso. Per BTC momentum la variante ha pagato circa 29.780 USD di funding ai controvalori contemporanei, contro i circa 31.812 del genitore derivato. Su 778 giornate classificate bearish al momento della decisione, il prodotto dei rendimenti giornalieri è +171,1% per la variante e +108,2% per il genitore. Sulle 580 giornate laterali è rispettivamente −15,6% e −13,0%. I gruppi di giorni sono discontinui e risentono della selezione retrospettiva dei genitori.

### Controllo con prezzo di ogni regolamento pubblicato, 01-01-2024 – 27-11-2026

| Segnale | Short | Genitore derivato | Genitore spot | PAC asset | PAC VT | DD giornaliero short | DD orario short |
|---|---:|---:|---:|---:|---:|---:|---:|
| ETH EMA 16/64 | 27,12% | 13,36% | 18,90% | −11,77% | 16,09% | 49,57% | 51,70% |
| ETH EMA 16/64, conferma su due chiusure | 38,87% | 20,44% | 19,68% | −11,77% | 16,09% | 48,19% | 49,92% |
| BTC EMA 16/64 | 6,06% | 7,24% | 5,48% | 10,44% | 16,09% | 53,01% | 54,53% |
| BTC momentum a dodici mesi | 30,76% | 23,62% | 24,17% | 10,44% | 16,09% | 32,10% | 38,71% |

Il risultato favorevole recente per ETH dipende dalla finestra. Sul periodo più lungo entrambe le varianti ETH perdono rendimento rispetto al genitore derivato. La sola variante recente con DD giornaliero entro il 35%, BTC momentum, supera la soglia sui mark intragiornalieri. I periodi si sovrappongono e sono entrambi retrospettivi.

### Decisioni, esecuzioni e limiti

- Le quattro ipotesi congelano le regole MULTI-03 sul prezzo USD spot. Quando la regola è attiva entrambi i conti mirano al 100% long sul perpetuo lineare Binance USDⓈ-M. Nello stato inattivo il genitore passa a zero e la variante a −50% del patrimonio in nozionale. Il conto ricalcola quantità soltanto al cambio del segnale, all'avvio o al versamento mensile. L'esposizione effettiva quindi oscilla fra le revisioni. La conferma ETH richiede due chiusure consecutive concordi. Il regime del giorno usa il rendimento delle precedenti 126 osservazioni native alla chiusura già disponibile, con soglie esclusivamente superiori a +10% o inferiori a −10%. [Protocollo datato](protocollo.json).
- La decisione del giorno precedente diviene eseguibile alle 01:00 UTC successive. Questa ora lascia tempo alla pubblicazione del fixing. L'ancora di esecuzione è il primo scambio dell'ora, con impatto avverso, tick arrotondato contro l'ordine, commissione e limiti di mercato. L'investitore impiega USD per acquistare USDT e valuta il patrimonio in USD ogni sera al fixing storico USDT/USD di Coin Metrics. Il saldo conserva una riserva per l'uscita dal contratto e la riconversione. La conversione dei versamenti usa l'ultimo fixing disponibile più costo ipotizzato. Il cambio realmente quotato per l'ordine di conversione può differire. [Convenzione del fixing](https://coverage.coinmetrics.io/asset-metrics/PriceUSD).
- Ogni contratto ha **60.552 ore negoziate e altrettante ore di mark**, più **7.569 tassi e tempi di funding realmente osservati**, senza buchi nella griglia di otto ore. Il controllo su febbraio 2024 riconcilia tre file mensili per prodotto con i checksum dell'archivio ufficiale e l'API. Per 3.371 regolamenti a contratto l'API fornisce anche il prezzo esatto di regolamento. Per i precedenti il periodo esteso usa il mark osservato all'apertura dell'ora dello stesso evento. Lo scarto monetario diretto massimo se il prezzo effettivo fosse ovunque nel range orario è calcolato a quantità fissate. Sul caso BTC momentum a costo base senza versamenti equivale a 216,4 USD cumulati; eventuali effetti indiretti sulle quantità successive restano distinti. Il secondo periodo dispone integralmente dei prezzi di regolamento effettivi. [Copertura](coverage.json) · [Dati pubblici Binance](https://github.com/binance/binance-public-data) · [Specifiche di mercato](https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Get-Funding-Rate-History).
- Il costo base per lato usa 5 pb di commissione taker, coerente con l'esempio ufficiale per utenti regolari, e 2,5 pb di spread e slippage ipotizzati. I costi avversi sono 10 e 10 pb. La conversione USD/USDT aggiunge rispettivamente 2 o 10 pb per lato. Su quattro date mensili predeterminate per ciascun simbolo è stato possibile leggere il book effettivo alle 01:00 UTC. Lo spread istantaneo era 0,016–0,038 pb per BTC e 0,030–0,061 pb per ETH. Il primo aggiornamento dopo le 01:00 ha latenza compresa fra 0 e 48 ms. Il book riporta anche il controvalore disponibile al miglior prezzo. Fra 72 incroci ordine/snapshot, che includono scenari sovrapposti, un ordine ha superato del 6,25% la quantità esposta al primo livello. Si tratta di una vendita del genitore BTC momentum il 1° marzo 2024 nel conto con versamenti. Avrebbe richiesto profondità a prezzi successivi oppure tempo per il ripristino del livello. Altri ordini hanno utilizzato esattamente il 100% del primo livello. Su altre sei date di verifica per simbolo il file della giornata era indisponibile. La liquidità all'intero insieme di ordini, le commissioni storiche personali e l'impatto dei grandi ordini restano sconosciuti. [Verifica dei book all'ora dell'ordine](spread-verifica.json) · [Commissioni Binance](https://www.binance.com/en/support/faq/detail/360033544231).
- È un conto a garanzia USDT con un solo contratto e un solo strumento per simulazione. La manutenzione del margine applica le fasce nozionali archiviate dalla piattaforma e una riserva per clearance dell'1,25%. La tariffa avversa impone anche un minimo del 10% del nozionale per il mantenimento. Il controllo avviene sul mark avverso di ogni ora e prima dei nuovi ordini. Il margine iniziale usa il massimo ammesso dalla fascia come vincolo distinto dal target di strategia. Le tabelle correnti e gli arrotondamenti sono applicati retrospettivamente e la cronologia completa dei cambi di fascia è sconosciuta. Non si sono verificate liquidazioni in questi 64 conti derivati. L'orario esatto di massimo/minimo dentro la candela è sconosciuto. I due DD orari delimitano gli ordinamenti possibili e traducono gli importi con l'ultimo cambio giornaliero. [Formula ufficiale del margine](https://www.binance.com/en/support/faq/detail/b3c689c1f50a44cabb3a84e663b81d93) · [Fasce della piattaforma](https://www.binance.com/bapi/futures/v1/friendly/future/common/brackets).
- I contratti sono stati lanciati nel settembre e nel novembre 2019. L'esperimento inizia nel 2020 e conserva il warm-up storico precedente dei segnali spot. Il campione esclusivamente storico, la fiscalità, il rischio di insolvenza dell'exchange e il rischio intragiornaliero di USDT restano limiti dell'esperimento. I 32 scenari corrispondono a quattro ipotesi e 64 conti derivati, più i controlli spot. [Lancio BTC](https://www.binance.com/en/blog/all/421499824684900979) · [Lancio ETH](https://www.binance.com/en/support/announcement/detail/360036964392).

### Riproduzione e tracciabilità

I [conti completi](conti.json.gz) contengono rendimenti per anno e per regime, risultati con 0 e 500 USD mensili, saldo, TWR, CAGR, XIRR, commissioni, funding netto, impatto, quota di tempo short, aspetti del margine, quantità nelle date di controllo e confronti con i tre conti spot. Il 2026 è parziale. Per ogni ora il calcolo del patrimonio tramite posizione al prezzo di carico, P&L realizzato, costi e funding viene riconciliato con il calcolo da variazioni di nozionale. [Risultati dei controlli e impronte](verifica.json) · [URL, impronte e date delle acquisizioni](sources.json).

I prezzi e gli aggiornamenti del book restano nell'archivio locale privato. I dati Community di Coin Metrics hanno licenza CC BY-NC 4.0. Binance pubblica il downloader e le specifiche gratuite degli archivi. La disponibilità pubblica dei singoli prezzi non stabilisce un diritto generale alla ridistribuzione. Il repository contiene codice, ricevute e statistiche derivate. [Termini Binance](https://www.binance.com/en/terms) · [Licenza Coin Metrics](https://github.com/coinmetrics/data).

Dalla radice del checkout con i prezzi spot congelati MULTI-03, eseguire nell'ordine seguente.

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
python3 -m lean.multi04.short_data
python3 -m lean.multi04.short_spreads
python3 -m lean.multi04.short_replay
python3 -m lean.multi04.short_report
```
