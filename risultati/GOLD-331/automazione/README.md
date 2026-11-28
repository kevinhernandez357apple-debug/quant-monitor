# Provenienza delle proposte formulate dalla ricorrenza

La [verifica della finestra del 28 novembre](prova-scheduler.json) riporta ciò che Debian ha registrato. Tra le 13:59 e le 14:07 UTC il valore dell’ultima partenza è rimasto fermo alle 12:04:23.610 UTC. Un cambio del prossimo orario e la preparazione dei lotti 23–28 non dimostrano che l’automazione abbia ideato quei lotti. Il motivo preciso del rinvio resta indeterminato.

Il [comando di registrazione](../../../lean/gold/scheduled_intake.py) permette di verificare il ciclo successivo sul Debian che esegue Quant Monitor. Per una prova conclusa servono una sua ricevuta reale, una preregistrazione, l’ammissione dei job e i sei esiti per job. I [test automatici](../../../tests/test_gold_scheduled_intake.py) usano esclusivamente fixture temporanee, inclusi scheduler, rollout, registrazione iniziale ed esiti economici.

## Come formulare il piano nel turno schedulato

Eseguire i comandi dalla radice del progetto operativo. Il thread root indicato dallo scheduler deve eseguire in prima persona i passaggi di formulazione e invio. Il comando identifica la consegna più recente e il turno ancora aperto.

```sh
/usr/bin/python3 -m lean.gold.scheduled_intake identify
```

1. Leggere lo stato reale della coda e la review dei genitori. Formulare una domanda economica, il confronto, la regola misurabile e il criterio di scarto. Per una nuova regola implementare e verificare il generatore di ordini compatibile con il registro.
2. In una chiamata a shell o patch **successiva alla consegna** scrivere il nuovo JSON in una cartella di lavoro. Nella stessa chiamata riportare la stringa esatta del campo `idea` e, anche in un commento, la riga seguente per ciascuna configurazione. Sostituire ogni segnaposto con il suo testo reale. La riga deve comparire letteralmente nella chiamata emessa da Codex prima dell’invio. Un riferimento a una variabile nel comando non documenta la formulazione.

   ```text
   GOLD_FORMULATED <id> | <paired_control> | <hypothesis>
   ```

3. Il file JSON in UTF-8 contiene due campi. `idea` è una domanda o ipotesi originale su una riga. `configs` è una lista non vuota di configurazioni complete nello [schema del coordinatore](../../../lean/gold/intake.py). Ogni configurazione specifica alias nuovo, carta e famiglia, gruppo, lotto nuovo, tipo di ricerca, controllo appaiato, ipotesi, regola, direzione, parametri, ingressi, uscite, dimensionamento, frequenza, calendario, dati, costi, criteri, controlli, dipendenze, stato, priorità, motivazione e passo successivo. Per la struttura consultare le [specifiche congelate del 347](../../GOLD-347/). Usare ipotesi concise su una sola riga.
4. In **una seconda chiamata shell** consegnare i byte esatti. Scrivere letteralmente l’idea anche in questo comando. Il file deve essere stato scritto dopo l’avvio del turno. I nomi e la stringa qui sotto illustrano la sintassi.

   ```sh
   /usr/bin/python3 -m lean.gold.scheduled_intake submit \
       --proposal /percorso/di/lavoro/piano.json \
       --idea 'Testo esatto del campo idea'
   ```

Il controllo ricostruisce, in sola lettura, il collegamento tra l’ultima partenza in Codex SQLite, il thread destinatario, il suo ultimo `task_started` con origine `automation_heartbeat_scheduled` e la consegna ufficiale `codex_app.automation_update` con ID e orario corrispondenti. Ammette una differenza massima di 30 secondi tra il timestamp dello scheduler e quello dichiarato dalla consegna. Un turno manuale, chiuso o figlio, una normale risposta a una chiamata tool e la citazione testuale del prompt non superano il controllo. Le impronte delle chiamate che formulano le ipotesi e consegnano il piano identificano i corrispondenti record del rollout. L’idea può riprendere lavoro precedente dichiarato come genitore. Questo controllo documenta ciò che il turno ha effettivamente formulato e depositato sul computer, senza certificare originalità intellettuale o impedire a un amministratore locale di alterare tutti gli archivi.

Il sistema conserva la prima copia integrale sotto `$R/verifiche/astra/origini-scheduler/<ricevuta>/proposal.json`. Registra SHA-256 e UTC della prima scrittura in `receipt.json`. Un trigger riceve un solo piano. Uno stesso tentativo ripetuto mantiene la prima copia e il digest. Le verifiche impediscono il riuso di alias già registrati e di lotti già assegnati. L’eventuale sostituzione eseguita dal normale controllo di ordini duplicati resta esplicita in `effective`. Se il vaglio operativo blocca una griglia, la ricevuta dello studio rimane consultabile e non prova l’avvenuta ammissione.

## Controllare l’avanzamento e chiudere la prova

```sh
/usr/bin/python3 -m lean.gold.scheduled_intake status
/usr/bin/python3 -m lean.gold.scheduled_intake status --receipt <id-della-ricevuta>
/usr/bin/python3 -m lean.gold.scheduled_intake finalize --receipt <id-della-ricevuta>
```

`status` legge senza ammettere job. Il vettore vuoto indica che non esistono ricevute in quel registro. Lo stato `origin_recorded` attesta solo la prima copia. `preregistered` riporta per alias la situazione in coda e gli eventuali tentativi. `outcomes_verified` richiede la riconciliazione dei digest del piano, della preregistrazione, della specifica, degli ID dei job, degli eventi di ammissione, dei tentativi e dei risultati con i sei registri prodotti dal worker. I sei scenari incrociano base, avverso e neutro con versamenti di 500 e 0 USD. Un errore di esecuzione resta visibile con il suo stato e non chiude la prova economica.

`finalize` salva `catena-verificata.json` solo dopo la verifica completa. Può essere ripetuto. Una variazione successiva di esiti o registri rispetto alla prima chiusura produce un errore. `--root` e `--grid` permettono di indicare il registro GOLD e la griglia del motore, con gli stessi predefiniti del coordinatore operativo. Prima di pubblicare eventuali prove trasferire solo i dati necessari ed evitare il rollout privato, il database Codex e i percorsi personali.

Per ripetere la prova sintetica dalla radice del repository:

```sh
/usr/bin/python3 -m unittest discover -s tests -p test_gold_scheduled_intake.py -v
```
