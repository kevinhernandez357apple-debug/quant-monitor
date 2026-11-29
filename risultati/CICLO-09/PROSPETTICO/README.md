# Audit prospettico del book a un minuto

**I sette segnali per cui erano già disponibili i prezzi di entrata e uscita hanno perso denaro nel replay con commissioni taker.** I dati coprono parte di una sola giornata, il 29 novembre 2026. Dalle 13:12 alle 14:00 UTC esclusive sono arrivate 48 ricevute per asset. Il primo snapshot, tardivo, è stato scartato in entrambi i casi; 47 dei 48 minuti attesi erano utilizzabili (97,92%). Le prime e ultime quotazioni utilizzabili sono delle 13:13:03 e 13:59:03 UTC. Su BTC si osservano quattro cicli valutabili e un quinto ancora aperto; su ETH tre cicli valutabili. I tre capitali ripetono gli stessi eventi.

| Mercato | Cicli valutabili | Movimento medio lordo a midpoint | Costo medio andata/ritorno a 1.000 USD | Netto medio a 100 USD | A 1.000 USD | A 10.000 USD |
|---|---:|---:|---:|---:|---:|---:|
| BTC/USD | 4 | +30,35 bp | 165,85 bp | −1,33 | −13,44 | −136,74 |
| ETH/USD | 3 | −4,08 bp | 165,95 bp | −1,65 | −16,86 | −174,67 |

Le colonne del netto sono in USD per ciclo. I punti base hanno al denominatore quantità effettiva per midpoint d’ingresso. Per BTC, con la tranche indipendente da 1.000 USD, i 3,01 USD lordi per evento si confrontano con 15,89 USD di commissioni, 0,04 di spread e 0,51 di impatto attraverso i livelli del book. Per ETH il lordo è −0,40 USD, le tre componenti sono rispettivamente 15,87, 0,27 e 0,31 USD. Si tratta di quotazioni osservate e fill ipotetici. Gli eseguiti documentati sono zero.

### Ritardi, profondità e confronti appaiati

Con soglia di ritardo di 30 secondi su entrata e uscita, il primo snapshot idoneo modifica il netto medio della tranche da 1.000 USD a −11,80 USD su BTC e −17,75 USD su ETH. A 90 secondi si osservano −11,94 e −17,49 USD. Per entrambi i ritardi restano esattamente i quattro eventi BTC e i tre ETH, con entrate modellate per l’intera tranche. La griglia del feed è di un minuto; gli scenari usano le ricevute immediatamente successive a ciascuna scadenza.

Riducendo dal 10% al 3% la quota di ogni livello disponibile per ordine, la tranche da 10.000 USD incontra limiti diversi. Su BTC sono valutabili tre uscite su quattro; tutte e tre le entrate sono parziali, con capitale medio impiegato del 76,33%. Su ETH solo un’uscita su tre è valutabile, con 67,72% del capitale impiegato. Le uscite con profondità insufficiente rimangono irrisolte. Nel [confronto appaiato](confronti-appaiati.json), per ogni asset e capitale, la base e lo stress condividono gli stessi segnali. Entrate complete, entrate parziali e uscite indisponibili sono separate; ogni gruppo presenta il risultato sia in USD sia in punti base sulla quantità impiegata.

### Valore del conto e liquidità

Il conto cronologico riutilizza i proventi disponibili e paga la stessa tariffa fissa conservativa. I valori a fine finestra usano la profondità visibile effettiva della stessa sede e includono il costo di liquidazione. Per il passivo si simula l’acquisto al primo snapshot valido e la vendita all’ultimo. Il confronto economico ha la durata di questa osservazione.

| Mercato | Capitale USD | Conto attivo USD | Spot passivo USD | Liquidità USD | Stato dell’attivo |
|---|---:|---:|---:|---:|---|
| BTC | 100 | 93,33 | 99,77 | 100 | Quinto evento ancora aperto, valutato alla scala bid |
| BTC | 1.000 | 932,84 | 997,71 | 1.000 | Quinto evento ancora aperto |
| BTC | 10.000 | 9.318,27 | 9.976,38 | 10.000 | Quinto evento ancora aperto |
| ETH | 100 | 95,12 | 99,64 | 100 | Liquidità dopo tre cicli |
| ETH | 1.000 | 950,27 | 996,35 | 1.000 | Liquidità dopo tre cicli |
| ETH | 10.000 | 9.485,10 | 9.960,96 | 10.000 | Liquidità dopo tre cicli |

Il registro esistente ha congelato la soglia di sbilanciamento a 0,60 e la detenzione a cinque minuti prima delle ricevute. L’audit ha ricostruito gli eventi dal book, convalidato i timestamp, i lati, la profondità e l’età delle migliori quote. Per tutti i 21 casi già valutati (sette eventi × tre capitali) il calcolo separato con Decimal concorda con il registro e con il kernel originari entro la tolleranza numerica. Entrambi usano gli stessi snapshot e le stesse ipotesi di attraversamento degli ordini. Kraken pubblica quantità aggregate per livello; un’istantanea REST non dimostra la quantità disponibile all’arrivo di un ordine immesso davvero. Il monitor conserva il digest HTTP e il book decodificato; i byte HTTP originali non sono disponibili per una seconda verifica del digest. [Documentazione Kraken L2](https://docs.kraken.com/api-reference/market-data/get-order-book) · [Tariffario Kraken Pro](https://www.kraken.com/pro/fees)

Gould e Bonart studiano la direzione del prossimo movimento del midpoint su azioni. Il trasferimento a crypto, alla soglia e alla durata usate qui rimane un adattamento sperimentale. La finestra con questi sette esiti non permette di stimare guadagno, perdita o frequenza per una giornata intera. Il protocollo prospettico originario prevede almeno 200 eventi e 14 giorni prima di effettuare inferenza. [Articolo originale](https://arxiv.org/abs/1512.03492) · [Protocollo congelato](protocollo.json) · [Riepilogo per conto, costi, copertura e censura](risultati.json) · [Eventi e confronti economici](eventi.json.gz)

Riproduzione con il database locale in sola lettura, dalla radice del progetto:

```bash
OPENBLAS_NUM_THREADS=1 python3 -m lean.ciclo09.prospect_audit
python3 -m lean.ciclo09.prospect_matched
```
