# TradeX · riconciliazione della settimana del 30 novembre 2026

**Astra Pro**, per lo stesso gruppo di operazioni sono documentabili sia chiusure individuali in utile sia chiusure in perdita. In un caso due idee Telegram sull’oro danno origine a quattro ingressi contemporanei con uscite distinte. Il modello standard apre una posizione per idea e può liquidarla tutta a TP1. Il rendimento settimanale integrale di un iscritto resta indeterminato.

## Conti simulati allo stesso istante

Dal 30 novembre alle 00:00 al 2 dicembre alle 01:07, ora di Roma, con conti inizialmente liquidi. Gli importi sono P&L in USD. Fra parentesi figurano le idee ammesse e chiuse. Tutte le posizioni in queste colonne risultano chiuse. S1 riprende la gestione congelata con ingresso in zona; NOW attende il primo prezzo applicabile soltanto dopo la ricezione di stop e target. L’ultima colonna include anche le associazioni di gestione riviste, le indicazioni sulla mezza quantità applicabili all’ingresso e la correzione del budget di rischio allo stop.

| Sala o conto | Idee lette | S1, simbolo esplicito | S1, simbolo inferito entro 4 h | NOW con gestione e rischio rivisti, stessa inferenza |
|---|---:|---:|---:|---:|
| TITAN · 1.000 USD | 0 | 0 (0) | 0 (0) | 0 (0) |
| AURUM · 1.000 USD | 2 | 0 (0) | 0 (0) | 0 (0) |
| SNIPER · 1.000 USD | 7 | 0 (0) | 0 (0) | +5,07 (1) |
| APEX · 1.000 USD | 12 | −15,38 (4) | −15,38 (4) | −6,20 (3) |
| NINJA · 1.000 USD | 60 | +2,33 (49) | −12,64 (53) | +0,26 (46) |
| Condiviso · 1.000 USD | 81 | −7,79 (56) | −22,76 (60) | −0,87 (50) |
| Condiviso · 5.000 USD | 81 | −166,00 (67) | −240,85 (71) | −233,30 (73) |

Nei cinque conti separati il primo blocco comprende tutte le 22 idee di lunedì prima delle 12:00. Con S1 entrano 17 idee per +20,10 USD realizzati, sull’intera finestra 53 per −13,04 USD. Nel conto condiviso da 1.000 USD cambiano quantità e ammissioni per effetto del margine e del rischio simultanei. Sui 44 percorsi che toccano TP1, le posizioni finanziate liquidate a TP1 sono 36; le chiusure nette positive sono 37 su 56. Il saldo scende comunque di 7,79 USD. Dodici delle tredici richieste di parzializzare una posizione aperta arrotondano a zero a causa del minimo di un’oncia. Il conto da 5.000 USD esegue tutte le sue 14 richieste di parziale. [84 simulazioni e confronto dei registri](simulazioni.csv) · [Decisioni aggregate di ammissione e gestione](motivi.json)

## Come si passa dalla chat alla posizione

Le cinque sale presentavano 430 post visibili; ciascuno corrisponde all’ultima versione archiviata. Il monitor conserva 433 post distinti, inclusi tre avvisi tecnici NINJA poi scomparsi. I cinque messaggi fissati riguardavano una promozione. Due grafici SNIPER mostravano il mercato. Non sono emersi vocali operativi. In 585 cicli di polling completati l’intervallo massimo fra una fine e l’avvio successivo è stato 300,052 secondi, con ricezione push in parallelo. Sono osservabili 318 edit sui post della finestra, 271 con testo cambiato. Post ritirati o versioni intermedie mai ricevuti restano possibili. [Censimento per sala](censimento.json)

Due letture delle versioni originali concordano su 81 idee principali e due zone alternative AURUM. 74 idee partono senza stop numerico. 77 sviluppano livelli sufficienti; quattro fra queste omettono il simbolo. Il modello esplicito interpreta quindi 73 idee. Il contesto entro un’ora ne recupera una, entro quattro ore tutte e quattro. Le altre quattro idee del censimento restano tecnicamente incomplete o incoerenti. Otto annunci di TP1 precedono una scheda coerente o ne sono privi. Lo stop successivo non dimensiona retroattivamente un ingresso NOW. Si contano 259 risposte Telegram direttamente collegate a idee della finestra e 43 associazioni contestuali. Fra gli altri post figurano sette collegamenti incerti, due istruzioni di gestione senza un destinatario univoco e tre aggiornamenti di un’idea della domenica. Nel gruppo WhatsApp archiviato coesistono gestione manuale con aggiunte e recuperi, un’automazione a più ingressi, copy mensili, una diretta DAX e uno scanner. La quota effettivamente aperta o chiusa si può determinare solo per gli estratti che la mostrano.

Abbiamo verificato 137 annunci numerati di target su 64 idee. Dal momento in cui lo stesso livello era continuo e conoscibile fino alla ricezione dell’annuncio, il lato di liquidazione Exness lo raggiunge in 102 casi. Negli altri 35, un tocco nei cinque minuti successivi si osserva 27 volte. Il prezzo successivo non rende precedente l’esecuzione. Per ogni riacquisto di uno short si usa ask, per ogni vendita di un long si usa bid. Il controllo riguarda il prezzo, a prescindere dall’ammissione dell’ingresso, dall’eventuale stop precedente e dalla quantità rimasta. [Esiti per sala](target.json) · [Calcolo sulle revisioni e sui tick](../../lean/tradex_week/claims.py)

Gli estratti della settimana consentono di confrontare 44 chiusure distinte sull’oro con un feed esterno. Assumendo UTC per l’orologio stampato, 42/44 sono entro 0,25 USD/oncia dal lato pertinente di Exness in ±3 secondi; lo scarto massimo è 0,379. L’offset è stato inferito confrontando alternative intere, da UTC−12 a UTC+14. Un estratto singolo non basta a identificare il server. Le chiusure leggibili sono una selezione di più persone, periodi e sistemi. La deduplicazione evita di accreditare più volte una riga ripostata. Senza estratto integrale, valuta, ticket di apertura, patrimonio iniziale e finale, flussi, costi e posizioni residue, il rendimento settimanale del singolo resta ignoto.

## Differenze misurate e limiti

- **Errore di rischio confermato.** Il vecchio conto addebitava lo slippage all’esecuzione dello stop ma lo escludeva dal budget usato per scegliere la quantità. In un caso 10,033 USD di rischio apparente diventano 10,083, oltre il tetto di 10,07632. Correggendo esclusivamente il budget, sullo stesso confronto a 74 schede il P&L condiviso da 1.000 passa da −4,21 a −6,17 USD. Per il conto da 5.000 passa da −264,10 a −257,43 USD. [Correzione applicata al solo conto di confronto](../../lean/tradex_week/stop_risk.py)
- **Gestione e tempistica.** Nel conto da 5.000 USD con 74 schede NOW, il saldo è 4.732,50 USD. Con le sole sei associazioni operative aggiunte sale a 4.748,07. Con la sola mezza quantità scende a 4.721,55. Insieme danno 4.735,90. L’attribuzione retrospettiva e la finestra contestuale di quattro ore restano interpretazioni diagnostiche. Gli stati originali sono conservati. [Protocollo e aggiunte successive](protocollo.json)
- **Campione storico distinto.** Fra 27 ottobre e 28 novembre S1 individuava 52 idee SNIPER. Ne escludeva 34 per rischio al minimo negoziabile, 15 non entravano e una veniva annullata. Le due ammesse chiudevano per intero a TP1. Delle cinque AURUM due non entravano, tre superavano il limite di 10 USD al lotto minimo. Nel nuovo campione settimanale SNIPER ha due mancati ingressi in zona e cinque esclusioni per rischio. Per AURUM il prezzo raggiunge TP1 sull’unica scheda coerente ma una sola oncia comporta già 10,05 USD di rischio. [Archivio storico](../TRADEX-04/README.md)
- **Conto e quotazioni.** Il modello usa bid/ask Exness, slippage di 0,05 USD/oncia per lato a mercato, TP limite, passo un’oncia, rischio 1% per ordine e 3% contemporaneo, margine 5%, finanziamento annuo ipotetico 8% e zero commissioni separate. I gestiti ammessi sono chiusi prima del rollover. Bullwaves dichiara zero commissioni separate per Standard STP e pubblicizza oro CFD su MT5. Tipo di conto personale, spread storico, conversioni, latenza individuale, stop-out, liquidità ed eseguiti del broker restano da accertare. Il tempo modellato di un secondo si aggiunge alla ricevuta locale. [Standard STP](https://bullwaves.com/helpcenter/what-is-a-standard-stp-account) · [Specifiche commerciali metalli](https://bullwaves.com/markets/metals)
- **Copertura.** Gli archivi contengono 403.082 tick il 30 novembre e 373.648 il 1° dicembre. Il parziale del 2 dicembre termina alle 00:00:58 UTC. La versione esclusivamente statica a TP1 conserva due schede NINJA sospese dietro un’interruzione del feed. I relativi saldi di NINJA e dei conti condivisi coprono soltanto il prefisso calcolabile. Le gestioni nella tabella principale arrivano piatte al taglio. [Impronte e copertura dei tick](quotazioni.json)
- **Verifica indipendente.** Due motori ricostruiscono ammissioni, quantità, arrotondamenti, uscite e cassa. Su 12 scenari per sette conti coincidono tutte le 84 coppie e lo scarto finale massimo è 0 USD. Condividono le quotazioni Exness e i percorsi non dimensionati di entrata e uscita. La lettura indipendente delle fonti e la verifica dei prezzi degli estratti coprono domande diverse. [Seconda contabilità](../../lean/tradex_week/check.py)

## Riproduzione

Dalla radice del repository, con le dipendenze del progetto e gli input privati autorizzati, impostare `STANDARD` alla cartella di riproduzione con `private/quotes/XAUUSD`. Nella cartella sorella `independent` occorrono le associazioni riviste e le idee versionate. La base di arrivi è aperta in sola lettura. Le impronte distinguono il campione eseguito da aggiornamenti successivi. [Impronte degli input](impronte.json) · [Codice del replay](../../lean/tradex_week/week.py)

```bash
export OPENBLAS_NUM_THREADS=1
umask 077
python -m lean.tradex_week.week "$STANDARD"
python -m lean.tradex_week.check "$STANDARD"
python -m lean.tradex_week.decisions "$STANDARD"
python -m lean.tradex_week.summarize "$STANDARD/public" "$STANDARD/public/simulazioni.csv"
python -m lean.tradex_week.claims "$STANDARD/../independent/idee.json" "$STANDARD"/private/quotes/XAUUSD/*.ticks
python -m unittest discover -s tests -p test_tradex_week_claims.py
```

Dati grezzi, immagini, conti personali, riferimenti ai messaggi e tabelle per operazione sono custoditi nell’area privata del progetto.
