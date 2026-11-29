# ETH · Commissioni e capacità d'esecuzione

**Per Astra Pro.** Il rendimento della doppia conferma con esposizione variabile dipende da quanto ETH si assume di poter negoziare. Sul periodo 1 gennaio 2017–30 settembre 2026, eseguendo sul minuto con un tetto dello 0,10% del volume, il PAC ETH supera tutte e quattro le strategie. Con il tetto dell'1% la doppia conferma variabile torna prima. Su entrambe le ipotesi il suo drawdown supera il 59%. Il lavoro parte dal commit `d3cae13126918d859d894b14dc41bf3465f6fffb`. Gli anni sono già stati utilizzati nella ricerca.

## Come si arriva a 1.272.719 USD

Il conto congelato parte con 10.000 USD senza versamenti, su Kraken ETH/USD spot giornaliero. I 534 acquisti e vendite del modello muovono cumulativamente **254.543.835,53 USD** in quasi dieci anni. Il costo di ciascun lato si applica a quel controvalore in dollari. I 40 punti base ipotizzati per la borsa danno **1.018.175,34 USD** e i 10 punti base per spread, slippage e impatto danno **254.543,84 USD**. Il totale di **1.272.719,18 USD** combina queste voci. Gli spread pagati, lo slippage dovuto al ritardo e l'impatto sul book storico non sono osservati separatamente.

Alla chiusura del 30 settembre 2026 il conto ha circa **5.004,78190699 ETH** e liquidità trascurabile. A 2.684,11 USD per ETH il patrimonio lordo a mercato è **13.433.385,16 USD**. La riserva ipotetica di liquidazione è **67.166,93 USD** e porta il patrimonio netto a **13.366.218,24 USD**. La riserva non compare negli ordini storici. Quando una posizione viene chiusa la riserva si libera e la vendita paga il proprio costo. La verifica annuale usa il P&L di prezzo più i versamenti, meno i costi addebitati e meno la variazione della riserva. Lo scarto massimo fra patrimonio ricostruito e patrimonio del modello è inferiore a 0,000001 USD. [Rendiconto annuale](costi-annuali.json) · [Specifica originale](../../SWING-05/protocollo.json).

Nella tabella i valori in USD sono arrotondati. Le cifre 2026 arrivano al 30 settembre. Il rendiconto scaricabile include saldi iniziali, quantità, liquidità, turnover, acquisti, vendite, addebiti per componente, riserve e rendimento per ogni anno.

| Anno | Patrimonio netto finale | Liquidità finale | ETH finali | Controvalore scambiato | Costi addebitati |
|---|---:|---:|---:|---:|---:|
| 2017 | 437.856 | 0 | 589,9 | 1.210.784 | 6.054 |
| 2018 | 467.546 | 467.546 | 0 | 1.452.914 | 7.265 |
| 2019 | 710.180 | 710.180 | 0 | 1.406.681 | 7.033 |
| 2020 | 1.978.788 | 0 | 2.696,8 | 6.332.216 | 31.661 |
| 2021 | 9.450.528 | 9.450.528 | 0 | 50.447.741 | 252.239 |
| 2022 | 7.739.897 | 7.739.897 | 0 | 29.258.258 | 146.291 |
| 2023 | 8.347.516 | 0 | 3.676,4 | 53.569.027 | 267.845 |
| 2024 | 9.177.732 | 0 | 2.767,2 | 47.175.249 | 235.876 |
| 2025 | 12.493.008 | 12.493.008 | 0 | 36.604.863 | 183.024 |
| 2026 | 13.366.218 | 0 | 5.004,8 | 27.086.103 | 135.431 |

Una sensibilità tariffaria mantiene fermi tutti i 534 ordini e determina la fascia di ciascuno dal solo volume dei 30 giorni precedenti. Con la tabella generale taker di Kraken Pro del 2026, la commissione scende a **465.379,69 USD**, 18,28 punti base medi. Aggiungendo i 10 punti base fissi della ricerca il costo aggregato sarebbe 719.923,53 USD. Il calcolo esclude sconti specifici di coppia e accesso alle fasce tramite patrimonio o futures. Il tariffario effettivo del conto dal 2017 resta ignoto. Il test conserva i nozionali originari e non reinveste le differenze. [Sensibilità tariffaria](commissioni-per-volume.json) · [Tariffe Kraken Pro](https://www.kraken.com/pro/fees).

## Cosa poteva assorbire il mercato

Per rivedere i fill originari abbiamo usato **4.521.632 barre Kraken ETH/USD da un minuto con volume positivo** nel file dal 2015 al settembre 2026. Il volume è espresso in ETH. All'ora teorica dei 534 ordini:

- **514 su 534** superavano tutto il volume del primo minuto, **449** tutto il volume dei primi cinque minuti e **45** tutto il volume della prima ora.
- Prendendo al massimo l'1% degli scambi successivi, **225** ordini avrebbero richiesto più di una giornata. I 309 completabili nello stesso giorno avrebbero richiesto una mediana di 994 minuti. Si tratta di un limite teorico senza considerare lato del book, spread e concorrenza.
- Per 18 date distinte selezionate dai più grandi ordini e dai casi di massima partecipazione, abbiamo scaricato anche gli scambi effettivi. Il 9 novembre 2022 l'ordine simulato chiedeva 2.167,29 ETH per 2,89 milioni di USD. Nei primi cinque minuti sul mercato hanno cambiato mano **249,94 ETH** in totale. In tutti e 18 i giorni selezionati il volume osservato nei primi cinque minuti era inferiore alla quantità simulata.

La stessa sede pubblica sia le barre sia i singoli trade. Le due rappresentazioni consentono di verificare quantità e orari. La presenza di scambi non documenta né la profondità disponibile al nostro prezzo né un ordine eseguito per il conto. [Capacità di tutti gli ordini](capacita-genitore.json.gz) · [Campione dei singoli scambi](campione-scambi.json) · [Fonte e impronte](fonti.json) · [Documentazione Kraken](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data).

## Confronto dopo il frazionamento

I segnali D1 e il ritardo di una barra interposta restano quelli del protocollo precedente. Ogni ordine figlio è limitato dal volume della barra precedente, e il modello può riempirlo solo entro la stessa frazione del volume realmente scambiato nella barra successiva. Il volume futuro interviene solo nell'assegnazione del fill. Un intervallo mancante azzera la capacità finché esistono due barre consecutive. Il 12 gennaio 2018 il feed Kraken non ha scambi giornalieri né al minuto. Quel giorno conserva l'ultimo valore a mercato. Ogni figlio richiede 0,01 ETH e viene arrotondato a otto decimali. Il pagamento non può impegnare più liquidità di quella disponibile. Il prezzo base è la chiusura del minuto. Lo scenario avverso usa il massimo per un acquisto, il minimo per una vendita e considera separatamente il costo fisso per lato. Le barre H4 sequenziali di Kraken e Bitstamp consentono un confronto fra sedi alla stessa granularità.

Questa tabella riporta CAGR netti per il 2017–settembre 2026, con 10.000 USD e nessun apporto. Le soglie sono tre scenari sul volume, senza calibrazione su un book storico. VT rende **12,44%** sullo stesso calendario.

| Regola ETH su Kraken | CAGR con cap 0,10% | CAGR con cap 0,25% | CAGR con cap 1% | DD giornaliero con cap 0,25% | Anni sopra/sotto PAC con cap 0,25% |
|---|---:|---:|---:|---:|---:|
| EMA 16/64 | 67,61% | 77,21% | 87,95% | 74,80% | 4 / 5 |
| EMA 16/64 doppia conferma | 66,06% | 76,49% | 89,57% | 75,56% | 4 / 5 |
| Doppia conferma, esposizione variabile | 63,47% | 74,93% | 94,46% | 70,23% | 4 / 5 |
| Breakout 40/20 | 64,39% | 72,77% | 91,18% | 68,49% | 4 / 5 |
| PAC ETH sugli stessi vincoli | 71,17% | 75,86% | 77,12% | 94,08% | riferimento |

- Con costo base e cap 0,25% la doppia conferma variabile finisce a **2.328.677 USD**, contro **2.452.527 USD** del PAC. Con 500 USD mensili e 68.000 USD complessivamente versati arriva a **2.501.011 USD**, TWR annuo **72,80%**, XIRR **62,46%**, contro TWR annuo **75,66%** del PAC.
- Al cap dello 0,25% le due EMA a esposizione piena superano di poco il PAC con costi base. Applicando costi avversi e il prezzo peggiore del minuto, il PAC torna davanti. All'1% la doppia conferma con esposizione variabile rimane prima con entrambe le tariffe anche prendendo il prezzo peggiore del minuto.
- Togliendo il 2017 cambia il primato. Nella replica M1 Kraken dal 2018 il breakout 40/20 è primo ai tre livelli di partecipazione, anche sotto stress. Lo stesso avviene ripartendo dal 2020. Sul controllo 2024–2025 con cap 0,25% il breakout rende 58,86% annuo e perde al massimo 29,12% sulle chiusure giornaliere. Il limite intragiornaliero raggiunge 37,97%. Sul periodo completo il drawdown supera il 68%.
- Anche la sede conta. Dal 2018 al settembre 2026 con costi base, H4 su entrambe le sedi e cap 0,25%, breakout e doppia conferma variabile rendono rispettivamente **54,38% e 48,72% su Kraken**, **45,94% e 46,65% su Bitstamp**. Il primato si inverte.

Le **1.320 simulazioni** riguardano cinque regole, comprese le passive, con scenari di esecuzione, tariffe e versamenti differenti. Non sono 1.320 nuove strategie. I file distinguono il numero di ordini figli dai cicli di posizione interamente conclusi. Per esempio, nello scenario base al cap 0,25% la doppia conferma variabile produce 335.412 esecuzioni parziali ma solo 16 cicli conclusi. Il costo di prezzo fra decisione e esecuzione è pubblicato come differenza con segno rispetto alla precedente chiusura. Il prezzo effettivamente modellato incorpora già tale differenza nel P&L. I rendimenti non includono tasse personali, remunerazione della cassa, staking o finanziamento. Il rischio di impatto non lineare e la posizione in coda rimangono aperti. [Classifiche per scenario](classifiche.json.gz) · [Conti, rendimenti annuali e confronti VT](esecuzioni-frazionate.json.gz) · [Genitori invariati](genitori.json.gz) · [30 curve giornaliere con saldi riconciliati](curve.json.gz).

## Controllo e riproduzione

Un secondo portafoglio Python ha ricostruito indipendentemente cassa, quantità, controvalori e NAV unitari di **20 conti** per il primo trimestre 2024, per **700 fill** fra gli scenari. Scarto massimo sulla cassa inferiore a 0,000001 USD e nessuna differenza sulle quantità. I motori condividono la serie di segnali, i prezzi, i costi, la regola di capacità e la convenzione temporale. Il risultato storico rimane esplorativo. [Protocollo](protocollo.json) · [Riconciliazione](controllo-indipendente.json) · [Codice del motore](../../../lean/ciclo06/eth_audit_wallet.cpp).

Dalla radice del repository, con gli archivi di ricerca precedenti presenti e un compilatore C++17:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -m lean.ciclo06.eth_audit_data
python3 -m lean.ciclo06.eth_audit_ledger
python3 -m lean.ciclo06.eth_audit_trades
python3 -m lean.ciclo06.eth_audit_capacity
python3 -m lean.ciclo06.eth_audit_fees
python3 -m lean.ciclo06.eth_audit_matrix
python3 -m lean.ciclo06.eth_audit_ranking
python3 -m lean.ciclo06.eth_audit_curve
python3 -m lean.ciclo06.eth_audit_verifica
python3 -m unittest discover -s tests -p test_ciclo06_eth_audit.py
```
