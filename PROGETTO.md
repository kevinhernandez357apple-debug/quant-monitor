# Quant Monitor

Servizio personale su Debian 13 per acquisire i nuovi post di canali TradeX autorizzati e consegnarli al proprietario via Telegram. La fase 1 comprende acquisizione, consegna, comandi, metriche e backup.

## Installazione sul Debian

L'installazione usa Python 3.13, un ambiente virtuale nel progetto, Telethon, aiohttp, asyncpg, PostgreSQL 17 e unità systemd dell'utente. Le versioni Python installate sono in `requirements.lock`. I pacchetti PostgreSQL provengono dai repository APT configurati su Debian. Il cluster dedicato usa autenticazione peer e un socket Unix privato. Il gestore systemd dell'utente parte al boot con il *linger* abilitato.

Dalla directory del progetto, `ops/install` installa le dipendenze mancanti, applica lo schema e abilita le unità. L'unità di acquisizione richiede il rapporto di collaudo reale associato agli ID dell'account e del bot. In assenza di quel file systemd la lascia inattiva.

| Risorsa | Percorso |
|---|---|
| Token, parametri API e ID verificati | `~/.config/quant-monitor/telegram.json` |
| Rapporto del test Telegram | `~/.config/quant-monitor/live-check.json` |
| Risultati personali della ricerca TradeX | `~/.config/quant-monitor/sorgenti-identificate.json` |
| Nuova sessione MTProto | `~/.local/share/quant-monitor/personal.session` |
| Cluster PostgreSQL | `~/.local/share/quant-monitor/pgdata` |
| Eseguibili PostgreSQL | `~/.local/opt/quant-monitor-pg/usr/lib/postgresql/17/bin` |
| Backup locali, modalità 0600 | `~/.local/state/quant-monitor/backups/` |

Le directory private sono in modalità 0700. Il token e la sessione sono accessibili all'utente di sistema che gestisce il servizio. Evitare di copiarli in chat, repository, rapporti o backup condivisi. Le unità scrivono nel journal locale, con rotazione gestita da journald. Gli errori applicativi registrano categoria, componente e riferimenti numerici.

## Prima autorizzazione e verifica Telegram

Accedere al portale ufficiale e scegliere *API development tools*. Usare i parametri della propria applicazione esistente oppure creare l'app desktop Quant Monitor. I parametri si possono trasferire localmente con un modulo temporaneo monouso su loopback (`.venv/bin/python ops/import-api`) oppure immettere nel terminale della procedura. Il modulo scade dopo dieci minuti. [Documentazione di Telegram](https://core.telegram.org/api/obtaining_api_id)

```bash
.venv/bin/python -m quant_monitor.provision
```

La procedura autorizza una nuova sessione personale. Chiede il codice Telegram e, se attiva, la password a due fattori con input nascosto. Identifica il proprietario tramite `get_me()`, verifica @BotFather, crea il bot Quant Monitor con uno username disponibile, configura la descrizione e i comandi per la chat del proprietario, quindi avvia il bot. I messaggi automatici dell'account personale durante questa procedura sono indirizzati a @BotFather e al proprio bot. Il servizio di monitoraggio usa la Bot API per le consegne.

La ricerca mirata di “TradeX” confronta i peer personali restituiti da Telegram. I risultati includono tipo, username quando presente e ID. Per attivare la chat privata di un bot identificato, registrare il suo ID numerico esplicito. Telegram potrebbe non restituire una chat privata nella ricerca. In tal caso occorre il suo username pubblico, oppure il titolo esatto del canale privato per una seconda ricerca mirata.

Il collaudo manda nella sola chat personale un testo sintetico identificabile, ne osserva l'evento MTProto, verifica l'aggiornamento, scollega il client, invia un altro testo e ne verifica il recupero dopo la riconnessione. Usa un database di prova per registrare le revisioni e far passare le notifiche attraverso la coda di consegna. Controlla la ricezione dei testi nella chat, i duplicati e infine la risposta del servizio al comando `/status`. Cancella soltanto il proprio database temporaneo. Il rapporto contiene tempi e identificativi tecnici.

## Attivare un canale

L'attivazione richiede che l'account sia membro del canale broadcast e che sia autorizzato ad archiviare i post e inviarli al bot personale. I termini TradeX richiedono autorizzazione per la copia dei materiali e definiscono personali gli inviti. [Termini TradeX](https://tradexsystem.it/termini)

```bash
.venv/bin/python -m quant_monitor.sources '@username_del_canale'
.venv/bin/python -m quant_monitor.sources '@username_del_canale' --rights
```

Il primo comando identifica soltanto la sorgente. Il secondo registra l'autorizzazione, salva l'ID dell'ultimo post come punto di partenza e attiva i post successivi. Per i canali privati è accettato anche il titolo esatto. Ripetere il comando su un canale attivo conserva il checkpoint. `--strategy SNIPER` assegna una strategia conosciuta del canale. `--media` abilita gli allegati autorizzati e `--links` i collegamenti pubblici ai post. Il processo verifica le richieste locali ogni tre secondi.

Per la chat privata TradeX il comando di registrazione è `.venv/bin/python -m quant_monitor.sources TradeX --bot-id 8608928214 --rights --media`. Il servizio accetta i messaggi in arrivo da quel preciso ID, comprese le risposte con pulsanti. Copia il testo e gli allegati ammessi. Le tastiere e i loro indirizzi di accesso rimangono nella chat sorgente. Per i testi con dati riservati invia una versione oscurata o un avviso. Il campo originale resta nullo se il testo è stato oscurato. L’opzione `--after-message ID` permette il recupero mirato successivo a un messaggio verificato della stessa chat.

Per i canali broadcast il filtro esclude messaggi uscenti, gruppi, inoltri, messaggi di servizio, contenuti protetti o temporanei e post con pulsanti, URL o indicatori di credenziali. Un segnale che contiene un collegamento nel testo può quindi essere scartato. Gli allegati si abilitano solo per sorgenti i cui file operativi si possono conservare e inoltrare. Il filtro valuta testo, metadati e nome del file. Il contenuto binario non viene interpretato. Foto e documenti ammessi vengono consegnati come file, fino a 49 MB per documento, e conservati nel database. Prima della consegna il servizio ricontrolla disponibilità e restrizioni alla condivisione.

## Acquisizione, coda e misure

Una connessione MTProto persistente riceve gli eventi NewMessage e MessageEdited. Il servizio recupera i post oltre il checkpoint in ordine crescente, poi ricontrolla gli ultimi 64 ID già acquisiti per sorgente. Avvia il ciclo successivo 30 secondi dopo la fine del precedente. Il recupero della sessione Telethon è attivo. Telegram può restituire soltanto la versione corrente di un post durante una disconnessione. Una versione intermedia mai osservata o un post già eliminato può essere irrecuperabile. Quando la prima versione osservata è una modifica, il campo del testo originale resta nullo finché l'originale non viene effettivamente osservato.

Ogni revisione, i suoi campi interpretati e le parti della notifica vengono scritti in una transazione. La consegna del testo ha un processo asincrono separato dai trasferimenti dei file. `/pause` trattiene le parti in coda mentre l'acquisizione prosegue. Una richiesta già trasmessa può terminare dopo la pausa. `/resume` sblocca le consegne.

Le misure sono in UTC. La latenza di acquisizione usa l'istante osservato dal ricevitore e il timestamp Telegram di pubblicazione o modifica, disponibile al secondo. La metrica di consegna usa la conferma Bot API della prima parte del testo. Il dispositivo può mostrare la notifica push più tardi. Le statistiche distinguono eventi live, recuperi e riconciliazioni. Il rapporto sintetico è separato dalle statistiche operative.

La Bot API non offre una chiave di idempotenza per sendMessage. Un timeout dopo l'invio o un arresto tra invio e conferma persistente lascia una consegna in stato `uncertain`. Il servizio trattiene le parti successive di quella revisione per evitare un doppio invio automatico. Per un errore di connessione precedente alla trasmissione applica un ritardo crescente. Per HTTP 429 rispetta il retry_after di Telegram. Le attese FloodWait MTProto sospendono le richieste di recupero. [Bot API](https://core.telegram.org/bots/api)

## Operazioni

I comandi del bot sono `/start`, `/status`, `/channels`, `/latest`, `/stats`, `/latency`, `/health`, `/pause`, `/resume` e `/help`. Il servizio confronta sia l'ID del mittente sia quello della chat privata con l'ID ricavato dall'account autenticato.

```bash
systemctl --user status quant-monitor.service quant-monitor-db.service
systemctl --user list-timers quant-monitor-backup.timer
journalctl --user -u quant-monitor.service --since today
.venv/bin/python -m unittest discover -s tests -v
ops/db-maintenance backup
ops/db-maintenance verify /percorso/del/backup.dump
```

Il timer crea ogni giorno alle 03:20 locali un dump su disco, lo ripristina in un database temporaneo, verifica le tabelle, poi elimina le copie gestite più vecchie di 14 giorni. Il dump comprende il contenuto del database, inclusi gli allegati già salvati. La sessione personale e il token hanno un ciclo di vita separato. Una copia sullo stesso disco protegge da errori logici, mentre un guasto fisico del disco può distruggere sia dati sia backup.

Per esaminare una consegna ambigua, collegarsi al database attraverso il socket e usare l'ID del messaggio o della notifica per verificare la chat privata di destinazione.

```bash
export PGHOST="/run/user/$(id -u)/quant-monitor-pg" PGPORT=55432
pgbin="$HOME/.local/opt/quant-monitor-pg/usr/lib/postgresql/17/bin"
"$pgbin/psql" -X -d quant_monitor
```

```sql
SELECT n.id, r.peer, r.msg, n.part, n.status, n.error
FROM notifications n JOIN revisions r ON r.id=n.revision
WHERE n.status IN ('failed','uncertain') ORDER BY n.id;
```

Solo dopo il controllo della chat, per una parte sicuramente assente usare `UPDATE notifications SET status='pending',due=now(),error=NULL WHERE id=ID_VERIFICATO AND status IN ('uncertain','failed');`. Per una parte già presente si può registrare `status='sent'` e l'ID del messaggio quando conosciuto. Lasciare nullo il timestamp di consegna se non è disponibile.

## Ripristino e rollback

1. Eseguire `ops/db-maintenance verify FILE`. Creare poi un nuovo database con un nome libero usando `createdb` del cluster privato. Ripristinare il dump in quel database con `pg_restore --exit-on-error --single-transaction -d NOME_NUOVO FILE`.
2. Per un subentro in produzione, arrestare `quant-monitor.service` e il timer di backup. Attendere il termine di un backup in corso. Conservare un dump del database corrente. Collegati al database `postgres`, rinominare il database corrente con un nome libero e quello ripristinato in `quant_monitor`. Questa sostituzione va decisa esplicitamente.
3. Prima di riattivare il servizio impostare `UPDATE settings SET paused=true;`. Un backup precedente può contenere notifiche ancora in coda che in seguito sono state consegnate. Riconciliare con la chat del proprietario lo stato delle consegne e il checkpoint, quindi riavviare servizio e timer. Riprendere le consegne con `/resume`.
4. Per tornare al database precedente, fermare di nuovo il servizio e invertire le due rinomine. Per disattivare l'intera installazione, usare `systemctl --user disable --now quant-monitor.service quant-monitor-backup.timer quant-monitor-db.service`. Questo conserva dati, backup e configurazione. Il linger riguarda tutti i servizi dell'utente e si può disabilitare separatamente se non serve ad altri progetti.

Per aggiornare i binari PostgreSQL estratti localmente, fare prima un backup verificato e fermare il cluster dedicato. Scaricare con APT i pacchetti aggiornati della stessa major, estrarli nella directory binari indicata e riavviare database e servizio. Gli aggiornamenti di questa installazione locale non vengono applicati automaticamente da APT.

## Sale TradeX e quotazioni di confronto

Le notifiche inviate ora contengono il titolo della sorgente, una riga vuota e il testo osservato. Gli allegati ammessi seguono la notifica. Latenze, date e revisioni restano nel database. Il comando seguente verifica i titoli delle cinque sale, l'iscrizione e la protezione Telegram attraverso il servizio già autenticato.

```bash
.venv/bin/python -m quant_monitor.sources --inspect-rooms
```

Una sala con protezione attiva resta esclusa dall'acquisizione dei post e dalla consegna. La chat privata TradeX ha una configurazione indipendente. Un backtest dei segnali richiede dati utilizzabili, comprensivi di orario di pubblicazione, livelli originali, modifiche ed eventuali esiti dichiarati.

Il timer utente `quant-monitor-market.timer` attiva ogni quarto d'ora un servizio separato. Le sale oro hanno ciascuna un database PostgreSQL (`qm_aurum`, `qm_sniper`, `qm_apex`, `qm_ninja`) con lo stesso riferimento XAUUSD. `qm_titan` contiene un paniere di confronto di sette cambi principali. Lo stesso file viene richiesto una volta per tutti i destinatari di quel ciclo. Le tabelle separano i fornitori.

- `histdata_bid` conserva candele bid M1 in UTC. Il lettore usa il fuso fisso UTC−5 dichiarato da HistData e registra l'hash del CSV in `histdata_files`. Le ripetizioni identiche vengono deduplicate e tutti i minuti con versioni discordanti sono esclusi e contati. Il servizio inizializza il mese corrente e quello precedente e ricontrolla i file parziali. La data massima nel database è l'ultimo minuto effettivamente disponibile. [Specifica HistData](https://www.histdata.com/f-a-q/)
- `prices` espone i dati M1 bid/ask Dukascopy conservati nelle unità intere di origine. Il registro `market_files` contiene data, lato, URL, SHA-256 e numero di barre. Il servizio parte dagli ultimi sette giorni UTC e persiste il primo giorno richiesto per recuperare i buchi dopo uno spegnimento. Omette le barre di riempimento a volume zero e conserva un'attesa persistente per le risposte HTTP 429. [Export Dukascopy](https://www.dukascopy.com/swiss/it/fx-market-tools/historical-data/)
- `ecb_daily`, nel database TITAN, conserva separatamente i cambi giornalieri BCE espressi come unità della valuta per euro. La BCE pubblica un riferimento giornaliero. Per verificare un livello intraday servono prezzi con orari più precisi. [BCE](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html)

Il timer di backup include il database principale e i cinque database di sala. Ogni dump viene ripristinato in un database temporaneo. Le copie locali scadono dopo 14 giorni. Per controllare la disponibilità dei prezzi, usare nel database della sala:

```sql
SELECT symbol, count(*), min(at), max(at) FROM histdata_bid GROUP BY symbol;
SELECT symbol, side, count(*), min(at), max(at) FROM prices GROUP BY symbol, side;
```

## Verifiche aggregate delle sale

Dalla sessione già autenticata, `quant_monitor.sources --room-counts SALA` misura le corrispondenze della ricerca Telegram dal primo messaggio visibile. `--room-replies SALA` valuta quante possibili aperture ricevono una risposta diretta che menziona un target o uno stop. `--room-market SALA` misura anche il movimento bid a 15 minuti nella direzione indicata. Eseguire con `.venv/bin/python -m` davanti al nome del modulo. I risultati sono privati e aggregati: le ricerche usano gli identificatori, la data, l'ultima modifica e i riferimenti alle risposte, senza archiviare post, allegati o livelli delle sale.

Per ciascuna ricerca nativa `TP1`, `TP2` e `TP3`, il campo `tp_mentions` riporta il numero di risposte dirette e il numero di possibili aperture distinte a cui rispondono. In questo modo rientrano anche aggiornamenti come «TP1 ✅». Una risposta può menzionare più livelli o discutere un target ancora aperto. La verifica del raggiungimento richiede un confronto con le quotazioni. `any_tp_mention_candidates` conta ogni possibile apertura una sola volta tra le tre ricerche. `tp1_additional_candidates` conta quelle trovate con `TP1` che sfuggivano alle quattro locuzioni specifiche.

Il confronto parte dall'apertura del minuto intero successivo alla pubblicazione. Sono ammessi i post la cui versione corrente era visibile prima di quell'apertura, per i quali esistono tutte le sedici candele bid necessarie. I dati HistData sono in UTC. Per le quattro sale oro si usa XAUUSD, per TITAN una sola coppia valutaria identificata mediante le ricerche sul simbolo. Il risultato indica se la quotazione si è mossa nella direzione del candidato. Per verificare target, stop ed esecuzione servono i livelli originari e prezzi pertinenti al contratto. Le istantanee della verifica si trovano in `room_search_audits` in ciascun database di sala.

## Backtest storico

Il comando `.venv/bin/python -m quant_monitor.sources --room-backtest NINJA` esamina la cronologia visibile all’account per la sala indicata. Accetta anche TITAN, AURUM, SNIPER e APEX. Usa la connessione del servizio. Il risultato aggregato rimane nella richiesta PostgreSQL se l’analisi prosegue oltre l’attesa del comando. La lettura calcola direzione, ingresso, stop e primo target in memoria. Nel risultato si conservano i conteggi e le cause di esclusione. Il comando non accoda notifiche.

Il confronto a un minuto usa candele bid e ask di un singolo fornitore per ogni segnale e una finestra di quattro ore. Se una candela tocca contemporaneamente ingresso e uscita o entrambi i livelli di uscita, la sequenza resta indeterminata. Le simulazioni sui post modificati partono dall’ultima versione osservabile. I dati su spread, copertura ed esiti devono essere valutati separatamente per fonte e per data. Le versioni precedenti dei messaggi e le esecuzioni effettive del broker non sono ricostruibili da questo test.

La seconda simulazione legge i tick bid e ask HistData dall’archivio locale. Inizia dal secondo successivo alla versione osservabile. Cerca il primo prezzo di ingresso nella zona e chiude per intero al primo target, allo stop o dopo quattro ore. Una lacuna superiore a 60 secondi prima di determinare l’esito, oppure due eventi con lo stesso timestamp e ordine rilevante, rendono il risultato incerto. Le due simulazioni possono valutare lo stesso post. Ogni risultato va letto con il proprio numero di casi risolti.

Per importare un mese di quotazioni tick usare ad esempio `.venv/bin/python -m quant_monitor.hist_ticks XAUUSD 2026-11-01`. Il modulo gestisce anche le coppie FX supportate. Un archivio mensile parziale conserva solo i minuti effettivamente pubblicati dal fornitore. Le tabelle `histdata_tick_archives` e `histdata_tick_minutes` tracciano provenienza, copertura e barre bid/ask.

## Avvisi con collegamento alle sale

`/sale` mostra l'ultimo post osservato per ciascuna sala verificata. Con `/avvisi_on` il proprietario attiva un avviso per ogni nuovo post ricevuto via MTProto. Il pulsante **Apri il post** apre il messaggio originale con l'account Telegram membro della sala. `/avvisi_off` disattiva gli avvisi e annulla quelli ancora in attesa. La pausa generale sospende le consegne.

La registrazione delle cinque sale usa i collegamenti personali ai post confermati da Telegram con `quant_monitor.sources --post-links`. La notifica conserva solo i riferimenti numerici e i tempi della consegna nel database principale. Gli eventi ritrasmessi vengono deduplicati. La ricezione dopo una disconnessione dipende dagli aggiornamenti che Telegram rende ancora disponibili alla sessione. La chat privata TradeX gestisce i propri inoltri separatamente.

## Backtest con QuantConnect LEAN

La [guida LEAN](lean/README.md) contiene installazione locale, dati XAUUSD, progetti salvati su QuantConnect e risultati dei test. Il [replay dei segnali e il walk-forward](lean/Ricerca.md) alimentano la dashboard storica.

La [campagna Forex contro il PAC globale](lean/forex/README.md) confronta i portafogli su EUR/USD, GBP/USD e USD/JPY con VT e conserva partizioni, esecuzioni e verifiche contabili.

La [ricerca continua GOLD](lean/gold/README.md) confronta XAU/USD e PAC oro in ogni anno completo. Include stato del coordinatore, esiti, ipotesi e comandi di ripresa.
