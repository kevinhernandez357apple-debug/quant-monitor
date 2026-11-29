# Audit di ETH PULL60 · spot Bybit Globale

**Ad Astra Pro.** Il saldo positivo di agosto riguarda soltanto il conto da **10.000 USD a costi base**. Nei 21 giorni dal 1 al 21 agosto 2025 i 65 cicli ETH chiusi producono **165,13 USD** con costo d’acquisto espresso in dollari. Considerando anche USDT, cambio, residui e liquidazione, il patrimonio cresce di **114,48 USD**. Il passivo sullo stesso strumento guadagna **1.366,61 USD**. A costi avversi PULL60 perde **167,76 USD**, e a febbraio 2026 perde **230,61 USD** a costi base. Tutti gli altri undici conti esaminati hanno chiuso i rispettivi 21 giorni sotto il capitale iniziale. [Conti e contabilità](conti.json.gz) · [Registro originario CICLO-08](../../CICLO-08/CRYPTO/README.md).

Ogni finestra riparte dal capitale indicato, senza versamenti. Nelle ultime due colonne il primo valore indica il NAV e il secondo la somma dei P&L dei soli cicli completati. Le settimane sono settimane ISO intercettate dal campione e possono essere parziali. Tutti i giorni di calendario sono inclusi.

| Dal 1 al 21 | Capitale USD | Costi | Saldo USD | Passivo USD | P&L chiuso USD¹ | P&L chiuso USDT | Trade chiusi | Trade/giorno | Giorni verdi NAV · chiusi | Settimane verdi NAV · chiusi |
|---|---:|---|---:|---:|---:|---:|---:|---:|---|---|
| 2025-08 | 100 | base | 93,46 | 113,54 | -6,04 | -6,13 | 65 | 3,10 | 10/21 · 10/21 | 1/4 · 1/4 |
| 2025-08 | 100 | stress | 90,01 | 112,81 | -8,93 | -9,01 | 64 | 3,05 | 6/21 · 5/21 | 0/4 · 0/4 |
| 2025-08 | 1.000 | base | 958,56 | 1.135,53 | -36,49 | -37,37 | 65 | 3,10 | 10/21 · 10/21 | 2/4 · 2/4 |
| 2025-08 | 1.000 | stress | 944,60 | 1.128,44 | -45,01 | -45,53 | 64 | 3,05 | 9/21 · 10/21 | 2/4 · 2/4 |
| 2025-08 | 10.000 | base | 10.114,48 | 11.366,61 | 165,13 | 156,28 | 65 | 3,10 | 10/21 · 9/21 | 2/4 · 2/4 |
| 2025-08 | 10.000 | stress | 9.832,24 | 11.318,48 | -66,30 | -67,11 | 64 | 3,05 | 10/21 · 10/21 | 1/4 · 1/4 |
| 2026-02 | 100 | base | 83,34 | 80,04 | -16,26 | -16,26 | 66 | 3,14 | 6/21 · 4/21 | 0/4 · 0/4 |
| 2026-02 | 100 | stress | 78,08 | 79,60 | -20,92 | -20,94 | 60 | 2,86 | 4/21 · 4/21 | 0/4 · 0/4 |
| 2026-02 | 1.000 | base | 854,96 | 801,36 | -140,20 | -139,95 | 66 | 3,14 | 5/21 · 4/21 | 0/4 · 0/4 |
| 2026-02 | 1.000 | stress | 949,08 | 795,06 | -41,91 | -41,91 | 60 | 2,86 | 3/21 · 3/21 | 0/4 · 0/4 |
| 2026-02 | 10.000 | base | 9.769,39 | 7.980,08 | -198,24 | -197,73 | 66 | 3,14 | 5/21 · 5/21 | 0/4 · 0/4 |
| 2026-02 | 10.000 | stress | 9.867,46 | 7.951,71 | -41,91 | -41,91 | 60 | 2,86 | 4/21 · 3/21 | 0/4 · 0/4 |

¹ Per ogni quantità venduta il calcolo confronta i proventi netti in USD al cambio disponibile sulla vendita con il costo medio storico in USD della stessa quantità acquistata. Il conto scambia ETH contro USDT e la valorizzazione in dollari usa chiusure orarie già disponibili. Sul conto da 10.000 USD in agosto il profitto in valuta nativa è **156,28 USDT**. Traducendo ciascun P&L nativo al cambio della rispettiva vendita si ottengono **156,39 USD**, la convenzione pubblicata nel ciclo 08. La differenza di 8,75 USD rispetto al metodo di costo storico USD dipende dall’esposizione a USDT fra acquisto e vendita. Nessun USD è effettivamente prelevato in queste simulazioni. [Profitti dei singoli cicli](round-trips.json.gz) · [Giornate](giorni.json.gz) · [Settimane](settimane.json.gz).

## Dove vanno i 165,13 USD del conto di agosto

- La vendita di ETH realizza **+165,13 USD**. La cessione di USDT usati per acquistare ETH realizza **−8,85 USD** sul loro costo storico USD; la liquidità USDT ancora presente varia di **−1,55 USD**. La conversione iniziale costa **19,96 USD** e la riserva per la conversione finale è **20,27 USD**. Restano 0,00000697 ETH, circa 0,03 USD invendibili al minimo della sede. Queste componenti riconciliano il **+114,48 USD** del NAV.
- Una seconda riconciliazione parte dal movimento del prezzo medio fra bid e ask sulle quantità effettive, **+771,03 USD**, e dal contributo cambio sul patrimonio al valore di mercato, **−1,60 USD**. I costi di esecuzione sono **0,66 USD** di spread, **55,82 USD** di slippage e **558,20 USD** di commissioni, valorizzate sul mid per l’identità. Il controvalore della commissione al prezzo di esecuzione è **558,23 USD**, perché sulle entrate la fee viene trattenuta in ETH. Sottraendo conversioni e residui si torna agli stessi 114,48 USD. Sono due viste dello stesso saldo. Per ogni giorno e conto sono disponibili entrambi i ponti con riserve esplicite. [Riconciliazioni giornaliere](giorni.json.gz).
- In agosto tutti i conti finiscono con soli residui invendibili. A febbraio tutti conservano una posizione materiale. Il conto da 10.000 USD chiude febbraio con **0,43553032 ETH** base o **0,02412172 ETH** stress. Il calcolo marca il possesso al bid finale, distingue la variazione dal costo di acquisto e sottrae la riserva effettiva di vendita. [Inventari terminali](conti.json.gz).

## Frequenza, rischio e concentrazione

Il conto base da 10.000 USD di agosto chiude **28 cicli positivi e 37 negativi**; la serie più lunga di perdite è di tre trade. Il miglior ciclo guadagna **166,99 USD**, più del risultato totale dei chiusi. Gli altri 64, sommati a quantità già eseguite, perdono **1,85 USD**. I tre migliori cicli totalizzano 427,08 USD, mentre il giorno migliore incide per **234,93 USD** sul NAV. La media dei chiusi è **7,86 USD/giorno**, la crescita media del NAV **5,45 USD/giorno**. In stress le medie diventano rispettivamente **−3,16** e **−7,99 USD/giorno**. I giorni rialzisti producono **−114,05 USD**, i ribassisti **−88,89 USD** e i laterali **+317,42 USD** sul NAV base. Ogni regime deriva dalla giornata precedente. [Concentrazione](diagnostiche.json.gz) · [Stati di mercato e frequenze](conti.json.gz).

Il conto base da 10.000 USD conserva una posizione materiale per **197,52 delle 504 ore** di agosto (39,19% del tempo). Il costo USD dell’ETH immobilizzato è in media **1.677,76 USD** sull’intero periodo, con picco **10.142,42 USD**; ai prezzi osservati a fine minuto il valore medio è **1.678,60 USD** e il massimo osservato fra eseguiti e minuti **10.248,61 USD**. Il picco incorpora eventuali utili precedenti. In stress il costo medio scende a **249,35 USD**, il picco a **2.382,78 USD**. A febbraio i costi medi sono **262,57** e **47,08 USD**. Il drawdown NAV ai controlli minuto è **3,21%** ad agosto base e **1,82%** in stress; sono grandezze diverse dal numero di trade perdenti. [Capitale e drawdown per conto](conti.json.gz).

## Perché cambia l’esecuzione

I **136 segnali H1 di agosto** sono identici in tutti i portafogli. Nel conto base da 10.000 USD, 71 arrivano quando esiste già una posizione; i restanti 65 producono un ingresso, in 60 casi ridotto dalla quantità visibile al miglior prezzo. In stress 64 vengono ammessi, tutti ridotti, con un segnale respinto perché la quota disponibile scende sotto il minimo. Si possono avere operazioni diverse pur applicando la stessa regola a parità di candele chiuse. [Ammessi e scartati per giorno e causa](esclusi.json.gz).

Per attribuire i **−282,24 USD** fra base e stress ad agosto si cambia una dimensione per volta nell’ordine preregistrato. Sul conto da 10.000 USD si passa da **10.114,48** a **9.810,94 USD** sostituendo la quotazione a un secondo con quella a tre; a **9.916,41 USD** riducendo al 2% la quota ammessa del book; a **9.891,61 USD** aumentando da uno a quattro punti base lo slippage; e a **9.832,24 USD** elevando il costo di conversione. L’impatto di uno stadio comprende le conseguenze sul capitale e sulle scelte successive. A febbraio la corrispondente sequenza vale **9.769,39 → 9.782,24 → 9.931,64 → 9.926,97 → 9.867,46 USD**. Il cap più basso può mantenere il conto liquido durante perdite. [Sequenza e conti intermedi](confronti.json.gz).

Su **63 cicli chiusi appaiati** ad agosto, lo scarto dei P&L a quantità iniziale comune è **−17,75 USD**, quello sulle quantità aggiuntive **−184,49 USD** e i cicli presenti in una sola versione spiegano **−29,20 USD**. Completano la differenza NAV **−50,81 USD** per cambio, residui e altre componenti del patrimonio. Un ulteriore controllo mantiene il minuto e la quantità negoziabile da entrambi i book su 215 esecuzioni base. La variazione dei soli prezzi a uno o tre secondi risulta **+19,56 USD** sul 65,09% del controvalore originale. Il salto del saldo fra gli stadi comprende quindi molto più del solo movimento della quotazione. Questi confronti si sovrappongono ed è errato sommarli. [Confronto prezzi a quantità identica](diagnostiche.json.gz).

## Verifica e riproduzione

Il nuovo motore ha ricostruito **1.983 esecuzioni**, verificando ordine temporale, lato, quantità, fee, liquidità e saldo dopo ogni eseguito per i dodici conti storici, oltre alle diciotto simulazioni intermedie di attribuzione. I **252 NAV giornalieri** coincidono con quelli originari. Lo scarto massimo di entrambe le riconciliazioni economiche è inferiore a **0,000001 USD**. Gli ingressi H1 ricalcolati coincidono con il generatore originale e non cambiano aggiungendo barre future ai tre prefissi verificati per periodo. I due motori condividono le quotazioni osservate, le ipotesi di liquidità e i cambi Kraken disponibili alla data. Due periodi storici già esaminati, dimensionamento sensibile al singolo aggiornamento del book e tre capitali sugli stessi segnali limitano la generalizzazione. Il prodotto Bybit Globale e la conversione Kraken USDT/USD sono già identificati come simulazione con vincoli per il SEE. [Protocollo](protocollo.json) · [Verifica e impronte](verifica.json) · [Mercati e limiti per l’Italia](../sede-italia.json).

Dalla radice del progetto, con gli archivi privati già acquisiti:

```sh
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo09.pullback_audit
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo09.pullback_diagnostics
python3 -m lean.ciclo09.pullback_test
```
