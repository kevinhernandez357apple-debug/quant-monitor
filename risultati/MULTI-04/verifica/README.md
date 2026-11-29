# Controllo indipendente dei segnali e dell’esecuzione

Astra Pro, su 108 conti comuni di BTC, ETH e QQQ i due motori trovano gli stessi ordini e lo stesso saldo al centesimo. Coincidono il primo giorno ammissibile e l’impronta di tutti i 27 vettori di segnali su ciascuna osservazione. Lo scarto massimo sul saldo è 0,000000014 USD. Giorni assegnati a rialzo, ribasso e mercato laterale coincidono in ogni conto. Il confronto impiega gli stessi prezzi normalizzati del primario e un portafoglio e un calcolo dei segnali scritti separatamente. Le verifiche sulle sedi partono anche dalle risposte originali. [Confronto per conto](replica-primaria.json) · [Preregistrazione](protocollo.json) · [Regole](regole.json)

## ETH spot sulle due borse

Periodo comune dal 21 dicembre 2017 al 27 novembre 2026. Conti da 10.000 USD, senza apporti, costi base 0,85% per lato, massimo 1% del volume base della precedente barra giornaliera trattata. Il confronto parte dopo il riscaldamento di tutte le regole su entrambe le sedi. CAGR e drawdown sono percentuali.

| Sede | Regola | CAGR netto | DD chiusure | DD intraday almeno |
|---|---|---:|---:|---:|
| Bitstamp | PAC ETH | 8,56 | 94,01 | 94,30 |
| Bitstamp | EMA16, conferma su due chiusure | 41,00 | 63,64 | 69,49 |
| Bitstamp | Conferma e peso secondo forza a 126 barre | 42,33 | 50,82 | 60,51 |
| Kraken | PAC ETH | 8,81 | 94,08 | 94,95 |
| Kraken | EMA16, conferma su due chiusure | 40,29 | 63,69 | 68,93 |
| Kraken | Conferma e peso secondo forza a 126 barre | 42,59 | 50,88 | 65,67 |

Al costo avverso di 1,25% per lato la variante di forza rende il 38,64% su Bitstamp e il 38,94% su Kraken. Simulando un ulteriore impatto di 20 punti base al raggiungimento dell’intero tetto, scalato con la radice della quota del tetto utilizzata, i CAGR base passano a 41,42% e 41,92%. L’impatto è un’ipotesi quantitativa. Il book di negoziazione al prezzo di chiusura e gli eseguiti personali rimangono ignoti. La finestra è più corta del confronto primario dal 2016 poiché ETH/USD su Bitstamp ha prime osservazioni con volume dal 16 agosto 2017. [Conti ETH](ETH.json.gz) · [Impatto](impatto.json.gz) · [Fonti ETH](ETH-fonti.json)

Il portafoglio limita sia gli acquisti sia le vendite, conserva il contante residuo e riesamina il target al successivo close con scambi. L’ordine parzialmente eseguito può così diminuire o invertirsi. I registri distinguono richieste, eseguiti, ordini limitati, ritentativi e partecipazione al volume effettivamente osservato. Per BTC su Bitstamp tra il 28 novembre 2012 e l’8 luglio 2016, EMA16 scende da 250,61% a 224,88% annuo applicando il limite, con 149 richieste limitate e DD a chiusura 70,27%. Il PAC scende da 200,78% a 195,34%. Anche imponendo l’1% ex ante, una singola esecuzione raggiungerebbe il 6,86% di tutti gli scambi della giornata di esecuzione. Gli straordinari risultati percentuali iniziali dipendono dalla scala del capitale e dalla liquidità presunta. [Conti BTC](BTC.json.gz) · [Fonti BTC](BTC-fonti.json)

Per il drawdown l’algoritmo mantiene la quantità esposta fino al momento del fill. Verifica minimi, massimi, aperture e chiusure nelle due sequenze estreme ammissibili. Kraken fornisce 94.244 barre orarie ETH e 102.936 BTC verificate contro i rispettivi giornalieri. L’archivio orario termina il 30 settembre 2026. Dal 1º ottobre al 27 novembre si usano gli estremi giornalieri. Su alcune aggregazioni l’ordine ignoto dei prezzi lascia un intervallo. Su ETH forza Kraken, per il periodo appaiato, entrambi i limiti danno 65,67%. Ogni cifra resta condizionata ai prezzi battuti, ai costi simulati e alla possibilità di negoziare la quantità. [Archivio ufficiale Kraken](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data) · [Mercati Bitstamp](https://www.bitstamp.net/api/)

## QQQ e il limite del 35%

Dal 9 agosto 2016 al 27 novembre 2026, capitale iniziale 10.000 USD senza apporti, prezzi di apertura di mercato e dividendi reinvestiti alla data di pagamento. I risultati in tabella usano il target calcolato alla chiusura nativa precedente. Ogni lato costa 3 punti base più 1 USD. Il saldo temporaneamente liquido rende zero.

| Regola | Possesso | CAGR netto | DD delle chiusure | DD intraday almeno |
|---|---|---:|---:|---:|
| PAC QQQ | quote frazionarie | 18,93% | 35,14% | 37,40% |
| PAC QQQ | quote intere | 18,84% | 34,97% | 37,25% |
| PAC QQQ iniziale al 75% | quote intere | 16,06% | 31,75% | 33,86% |
| PAC QQQ, obiettivo volatilità 12% | quote intere | 11,88% | 16,48% | 18,32% |
| Momentum 12 mesi | quote intere | 15,02% | 28,34% | 28,55% |
| Momentum 12 mesi, filtro d’ingresso | quote intere | 15,53% | 28,34% | 28,55% |
| PAC con rischio stimato sui tre anni precedenti | quote intere | 15,86% | 33,60% | 35,80% |

Il PAC con quote intere passa per 0,03 punti la soglia sulle chiusure e la supera di 2,25 punti durante la seduta. Il filtro momentum è sensibile all’orario. A parità di quote intere rende 15,53% all’apertura e 16,88% alla chiusura. Il PAC a rischio abbinato rende rispettivamente 15,86% e 15,85%. Il relativo ordine per rendimento si inverte cambiando il momento di esecuzione. Il secondo motore ha ricalcolato integralmente 23 pesi annuali 2004–2026, le date delle decisioni e delle prime esecuzioni e le due deviazioni standard. Tutti i pesi coincidono, con scarto massimo inferiore a 9×10⁻¹⁸ sulle stime giornaliere. [Rischio abbinato e risultati](QQQ-rischio-abbinato.json) · [Esecuzioni per orario e precisione](QQQ-eseguiti.json.gz)

Per il PAC frazionario all’apertura, omettere i dividendi porta il CAGR a 18,15% e il DD a chiusura a 35,62%. Lasciandoli sul conto in USD si ottengono 18,51% e 34,36%. Reinvestendoli alla data di pagamento si ottengono 18,93% e 35,14%. Anticipare il reinvestimento alla ex-date dà 18,95% e 35,13%. A costi zero con pagamento effettivo si ottengono 18,96% e 35,12%. Per quote intere, i residui degli accrediti si accumulano fino al raggiungimento del prezzo di un’altra quota. Per il PAC al 75% l’accredito è investito secondo il peso stabilito, senza ridefinire i pesi dell’intero conto salvo un nuovo apporto. [128 confronti a una o più dimensioni](QQQ-attribuzione.json.gz)

Il calendario dell’emittente copre 42 date di stacco nel periodo. Tutte le 41 date presenti anche nell’array dividendi Yahoo trovano riscontro. Lo stacco del 21 settembre 2020, 0,38824 USD per quota, pagato il 30 ottobre, figura solo nel calendario Invesco. La liquidità maturata al distacco entra nel NAV, quella ricevuta al pagamento può finanziare l’acquisto successivo. Le quote e le aperture/chiusure di mercato vengono dal file QQQ di Yahoo. Le serie total return, il NAV dell’emittente e i possibili prezzi di esecuzione sono confronti diversi. L’intersezione con **tutte** le regole già riscaldate sul NAV verificabile dell’emittente inizia il 26 ottobre 2017. I confronti con segnali primari, quote di mercato e pagamenti coprono il periodo intero dal 9 agosto 2016. [Confronto fonti e warm-up](NASDAQ100.json.gz) · [Impronte e distribuzione aggiuntiva](QQQ-eseguiti-fonti.json) · [Calendario Invesco](https://dng-api.invesco.com/cache/v1/accounts/en_US/shareclasses/46090E103/distribution?idType=cusip&productType=ETF)

## Controlli sulle quotazioni valutarie e sull’ETC

Una seconda lettura dei file H1 ha ricostruito bid/ask di EUR/USD, GBP/USD e JPY detenuto contro USD al primo tick valido delle 16 di Berlino. I segnali usano i prezzi della precedente osservazione. Il conto in dollari acquista al prezzo ask della valuta e vende al bid. Per JPY i lati sono invertiti correttamente dal cambio USD/JPY. Il costo fisso è 2 o 4 USD, con 1 bp aggiuntivo avverso, interesse base zero o addebito ipotetico del 2% annuo. Su date comuni dei segnali primari, con 10.000 USD senza apporti e costi base, il momentum con forza rende −0,29% annuo su EUR (PAC −0,02%), −0,30% su GBP (PAC +0,19%), −2,33% su JPY (PAC −4,28%). [128 conti su quotazioni](FX-ETC.json.gz) · [Date e impronte](FX-ETC-fonti.json)

Su Xetra-Gold il controllo accoppia il close nominale in euro di 4GLD.DE con bid/ask EUR/USD delle 16 di Berlino dello stesso giorno. Sono disponibili 4.247 giornate con entrambi i prezzi fino al 13 novembre 2026, con 62 giornate di scambio escluse perché mancava il cambio nel periodo. Il cambio e la chiusura Xetra avvengono a orari diversi. Il valore in USD è quindi una sensibilità alle quotazioni delle due gambe. Il portafoglio mantiene quantità intere, una riserva per la custodia dello 0,36% annuo e prezzi di liquidazione. Nel confronto dal 9 agosto 2016, il PAC dell’ETC rende 10,73% annuo e il momentum con forza 5,24%. Il modello non ricostruisce l’esecuzione coordinata delle due gambe, liquidità d’asta, finanziamento del CFD, interessi effettivi sul conto o tassazione. [Conti sull’ETC](FX-ETC.json.gz) · [Protocollo delle quotazioni](quotazioni-protocollo.json)

## Riproducibilità

Dal checkout con la cache privata degli input eseguire nell’ordine i moduli indicati. I registri completi per esecuzione, con prezzo, lato, quantità richiesta/ammessa e movimenti del portafoglio secondo il motore, restano sotto `~/.local/share/quant-monitor/multi04/independent/`. Le evidenze distribuite contengono impronte e statistiche. Gli importi di contributi e costi e gli anni con rendimento positivo o negativo sono distinguibili in ciascun conto. I periodi sono già stati osservati durante la selezione. [Motore indipendente](../../../lean/multi04/independent_wallet.py) · [Preregistrazione delle regole](regole.json)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m lean.multi04.independent_run ETH BTC NASDAQ100
python3 -m lean.multi04.independent_compare
python3 -m lean.multi04.independent_impact
python3 -m lean.multi04.independent_fx
python3 -m lean.multi04.independent_qqq
python3 -m lean.multi04.independent_matched
python3 -m unittest discover -s tests -p 'test_multi04_independent*.py' -v
```
