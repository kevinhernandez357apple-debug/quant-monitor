# SWING-06 · ETH, BTC e QQQ

Su ETH, dal gennaio 2017, investire la media dei due pesi indicati da EMA 16/64 e breakout 40/20 ha superato di **26,01 punti percentuali annui** il PAC in USD nello scenario Kraken base. Restringendo gli ordini allo 0,01% del volume della barra precedente, il differenziale passa a **−0,21 punti**. Anche la combinazione ha sofferto un drawdown giornaliero del 66,04%. La candidata ETH congelata nel ciclo precedente, con doppia conferma ed esposizione variabile, ha avuto un CAGR del 109,28% nello stesso scenario base.

| Mercato | Candidata o controllo | Dal | Netto annuo | PAC | VT | DD giornaliero | DD massimo compatibile con OHLC |
|---|---|---:|---:|---:|---:|---:|---:|
| ETH spot Kraken | Media EMA e breakout | 2017 | 105,75% | 79,74% | 12,44% | 66,04% | 73,20% |
| ETH spot Kraken | Media, volume severo | 2017 | 64,03% | 64,24% | 12,44% | 73,76% | 79,23% |
| ETH spot Kraken | Unanimità EMA e breakout | 2020 | 64,65% | 56,62% | 12,37% | 54,55% | 65,67% |
| BTC spot Kraken | Media EMA e breakout | 2017 | 49,54% | 57,70% | 12,44% | 60,65% | 61,90% |
| QQQ, quote intere | Media EMA e breakout | 2017 | 12,07% | 21,27% | 12,44% | 23,57% | 25,31% |
| QQQ, quote intere | Media EMA e breakout | 2020 | 11,41% | 20,56% | 12,37% | 23,67% | 25,41% |

Ogni riga termina il 30 settembre 2026. Il conto iniziale è di 10.000 USD, senza apporti in tabella. La gestione compra solo l'asset indicato e resta in USD sulla quota scoperta. I confronti usano il passivo dello stesso prodotto con costi, quote e massimali coerenti. VT è il riferimento globale in USD già presente nel progetto.

### Cosa spiegano i confronti

- **ETH.** Dal 2017 il 105,75% del blend supera il 105,28% del breakout e il 101,20% di EMA. Dal 2020 gli stessi portafogli rendono rispettivamente 63,95%, 73,62% e 51,40%. Con inizio 2018 il blend rende 51,21% su Kraken e 46,35% su Bitstamp, contro PAC 15,66% e 15,68%. Dal 2017 batte il PAC in 5 dei 9 anni interi e in 61 delle 82 finestre triennali e 43 delle 58 quinquennali. Le finestre condividono giorni e capitale.
- **Liquidità, costi e apporti.** ETH blend dal 2017 rende 101,13% con costo per lato dell'1,05%, a parità di limite dell'1% del volume precedente. Con partecipazione allo 0,01% e gli stessi costi avversi scende al 62,5%, contro PAC 64,1%. Con 500 USD mensili, 68.000 USD versati e costi base, il cap severo dà 1.422.475 USD contro 1.654.427 del PAC, XIRR della strategia 52,1%. I 23 cicli chiusi nello scenario iniziale ETH durano in media 93,5 giorni. Il libro ordini storico e la quantità eseguibile al primo prezzo della giornata restano ignoti.
- **BTC e QQQ.** Dal 2017 il blend BTC batte il PAC in 4 dei 9 anni completi. La media QQQ perde in tutte le 82 finestre triennali e in tutte le 58 quinquennali. Dal 2020 rende l'11,41% contro 20,56% del fondo. L'ETF usa transazioni al prezzo di apertura, quote intere e dividendi dell'emittente. Il totale effettivamente reinvestibile dipende dalla data di pagamento.
- **Ritorno alla media.** Dal 2017, entrare sull'asset quando il rapporto logaritmico con il mercato affine scende sotto una deviazione standard rende 20,91% su ETH, −12,40% su BTC e 1,73% su QQQ. Il controllo univariato identico rende −12,50%, 4,53% e 4,13%. La regola di Chan opera su uno spread coperto. Qui si detiene una sola gamba, perciò si mantiene il rischio direzionale. Questa famiglia viene accantonata.
- **Regimi.** Nei giorni classificati prima dell'apertura come rialzisti, ribassisti e laterali il blend ETH dal 2017 rende rispettivamente 285,12%, −1,57% e 65,79% annualizzati condizionatamente. Le durate sono 1.765, 1.379 e 416 giorni. Le stesse tre misure sono 148,38%, 0,76%, −22,04% su BTC e 9,61%, 3,23%, 18,02% su QQQ. Nei risultati sono disponibili rendimenti cumulati e contributi logaritmici additivi per ogni scenario. I giorni raggruppati per regime possono essere distanti fra loro.

### Esposizione effettiva per regime

Per la media di EMA e breakout, la prima percentuale indica la quota di patrimonio investita, in media a fine giornata. La seconda indica i giorni chiusi interamente in liquidità. Si considerano il conto senza apporti, costi base e avvio gennaio 2017.

| Mercato | Rialzo, esposizione / giorni liquidi | Ribasso, esposizione / giorni liquidi | Laterale, esposizione / giorni liquidi |
|---|---:|---:|---:|
| ETH Kraken | 75,9% / 12,5% | 22,1% / 69,3% | 51,6% / 37,5% |
| BTC Kraken | 80,8% / 10,3% | 14,2% / 83,0% | 41,7% / 48,6% |
| QQQ fisico | 86,0% / 2,2% | 5,4% / 92,3% | 51,9% / 38,2% |

Il PAC rimane investito per circa il 100% su BTC ed ETH e il 99,3% su QQQ nei tre regimi. Per questo calcolo rivaluto le quantità effettivamente detenute con l'ultima chiusura disponibile e includo ratei, cassa e versamenti nel denominatore. Il regime della giornata usa esclusivamente chiusure precedenti. Nel weekend QQQ conserva l'ultimo prezzo. Il controllo sulle medie dell'intero periodo di ciascun conto presenta uno scarto massimo inferiore a 2×10⁻¹⁴. I dettagli riportano 680 serie di esposizioni per i due avvii, ogni regola, i controlli, gli apporti, i costi e i massimali applicabili. [Esposizione e giorni liquidi per fase](esposizione-regimi.json.gz)

### Quanto conta la frequenza di ribilanciamento

Nel primo lotto il target del PAC al 50% è ripristinato quando entrano nuovi fondi. Senza versamenti l'esposizione può crescere ben oltre il 50%. Il secondo esperimento assegna a tutti i portafogli un calendario comune che include inizio mese e ogni variazione di uno dei segnali. Salvo i tentativi successivi per ordini limitati dal volume, anche i controlli possono ripristinare il loro peso in tali date.

| Mercato e inizio | Blend al 50% | DD | Passivo al 50% | DD passivo |
|---|---:|---:|---:|---:|
| ETH Kraken, 2017 | 55,12% | 38,05% | 53,40% | 70,96% |
| ETH Kraken, 2017, cap severo | 46,21% | 37,53% | 49,36% | 69,42% |
| ETH Kraken, 2020 | 32,60% | 36,88% | 34,74% | 50,13% |
| BTC Kraken, 2020 | 16,91% | 28,57% | 24,72% | 48,89% |
| QQQ, 2017 | 6,06% | 12,66% | 10,71% | 18,75% |

Su ETH la riduzione del rischio persiste. Il margine di rendimento scompare cambiando data iniziale o capacità. Nel primo lotto nessuna candidata crypto rientra nel 35% di drawdown a entrambi gli inizi. Sono disponibili 1.078 conti del primo lotto e 240 del controllo successivo. Entrambi impiegano storico già osservato.

### Evidenze e riproduzione

- Le due famiglie, le varianti e i controlli hanno regole e osservazioni bibliografiche nei [protocolli iniziali](protocollo.json). Sono presenti 15 configurazioni candidate strumento/regola e 18 controlli. Date, costo, flusso, venue e cap sono scenari.
- [Conti e regimi](conti.json.gz), [curve giornaliere base](curve.json.gz), [ordini dei conti comuni](registri.json.gz), [finestre mobili](finestre.json.gz).
- [Ricevute su fonti e contabilità](verifica.json), [verifica indipendente dei pesi](verifica-pesi.json), [regole del calendario comune](controllo-calendario.json), [risultati e verifiche del secondo lotto](controllo-calendario-conti.json.gz).
- Il secondo motore confronta ordini, quantità, NAV e DD dei 44 conti crypto 2020 con liquidità severa sui due exchange. Il portafoglio QQQ ricalcola cassa, ratei, quote e patrimonio per ogni giornata dagli ordini del primo motore. Questa seconda valorizzazione condivide le quantità del primo motore. Il replay del controllo a calendario riproduce anche 16 curve crypto originarie con errore massimo registrato pari a zero.
- Dalla radice del repository eseguire `python3 -m lean.ciclo06.swing_run`, `python3 -m lean.ciclo06.swing_check`  , `python3 -m lean.ciclo06.swing_calendar` e `python3 -m lean.ciclo06.swing_exposure`, con NumPy, SciPy e gli archivi elencati nel protocollo. Il codice verifica gli hash. La prova di regressione si esegue con `python3 -m unittest discover -s tests -p test_swing06.py`. I dati locali dei singoli provider e i testi integrali restano negli archivi privati.
