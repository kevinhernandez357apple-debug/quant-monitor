# Verifica indipendente di contabilità e messaggi

Astra Pro, con le due correzioni dimostrate dalla rilettura delle istruzioni, il conto condiviso da 1.000 USD chiude a **747,53 USD** con ingresso valido quattro ore e posizione valida 24 ore dal fill, applicando gli aggiornamenti. Con 5.000 USD chiude a **3.315,36 USD**. Entrambi i motori hanno determinato in autonomia quantità e ammissioni per i conti pubblicati. Il confronto operativo di questo studio utilizza tick Exness e condizioni contrattuali simulate. [Effetti per conto e per clock](parser-corretto/effetti.json)

## Effetto della correzione di parsing

Il controllo diretto dei messaggi ha individuato due problemi. Nel primo una zona di ingresso con trattino a fine riga veniva ridotta a un solo estremo. Nel secondo uno stop numerico accostato all’etichetta SL impediva l’ammissione di un segnale completo. Le correzioni si applicano per sintassi a tutti i messaggi. Sono state calcolate prima le traiettorie pre-dimensionamento e poi le due contabilità. La sola nuova apertura è APEX. Per NINJA cambia il prezzo di ingresso di un segnale già incluso. La popolazione passa così da 706 a **707** segnali. [Specifica datata](indipendente-parser-protocollo.json) · [Regole e test sintetici](../../tests/test_tradex03_independent.py)

| Conto, capitale iniziale USD | 4 ore complessive, precedente | 4 ore complessive, corretto | Ingresso 4 ore e posizione 24 ore, precedente | Ingresso 4 ore e posizione 24 ore, corretto |
|---|---:|---:|---:|---:|
| APEX, 1.000 | 947,65 | 955,90 | 947,65 | 955,90 |
| AURUM, 1.000 | 1.000,00 | 1.000,00 | 1.000,00 | 1.000,00 |
| NINJA, 1.000 | 845,80 | 840,29 | 844,76 | 839,24 |
| SNIPER, 1.000 | 1.010,09 | 1.010,09 | 1.010,09 | 1.010,09 |
| TITAN, 1.000 | 893,82 | 893,82 | 886,36 | 886,36 |
| Cinque sale, 1.000 | 748,04 | 748,75 | 749,90 | 747,53 |
| Cinque sale, 5.000 | 3.283,28 | 3.363,28 | 3.242,10 | 3.315,36 |

Sulla gestione storica APEX chiude con 8,25 USD aggiuntivi. Il contributo diretto del nuovo ticket è +5,61 USD e la variazione delle altre operazioni chiuse è +2,64 USD. Il ticket NINJA corretto migliora il proprio risultato di 10,78 USD. Le quantità ammesse sui ticket successivi producono −16,30 USD di differenza e il saldo del canale diminuisce di 5,52 USD. I conti sono sequenziali, quindi un ingresso diverso cambia il rischio e il capitale disponibili anche per altri ticket. Tutte le cifre della tabella sono NAV liquidabile, con arrotondamento dopo il calcolo.

Due casi conservano un’ambiguità. Un messaggio contiene nella versione disponibile l’annuncio di un risultato prima della descrizione operativa. Sul conto condiviso da 5.000 USD, con quattro e 24 ore, escludere questi messaggi porta il saldo a 3.343,40 USD. Su un conto da 1.000 USD la stessa scelta produce 747,53 USD. Nell’altra sensibilità un punto separa due prezzi già decimali. Ammettere anche quella zona aggiunge un’apertura candidata NINJA e lascia invariati i saldi gestiti della finestra quattro e 24 ore. Le due sensibilità partono ognuna dal medesimo parser corretto. [Conti di sensibilità](parser-corretto/effetti.json)

## Che cosa è stato replicato

Il secondo motore ha riletto **21.490.378 tick** dai CSV Exness di cinque strumenti. Per ogni caso ha ricevuto percorsi pre-dimensionamento con prezzi, frazioni d’uscita e istruzioni di protezione. Ha ricostruito il P&L del conto USD, i lotti in passi interi, il margine disponibile, il rischio aggregato, le parziali, l’ordine fra eventi simultanei e il finanziamento. Ha ricontrollato il valore di recupero dopo i gap direttamente dai bid e ask. L’identità della posizione comprende sia sala sia ID radice. Il secondo replay marca ai tick osservati durante il mantenimento e registra separatamente i millisecondi di quotazione per cui manca un mark fresco su un'altra posizione. [Protocollo originario](indipendente-protocollo.json) · [Sensibilità di contratto](indipendente-contratti-protocollo.json)

| Popolazione | Modelli di conto concordanti | Decisioni ticket/conto/scenario | Movimenti compresi i rollover | Mark NAV confrontati | Scarto massimo saldo finale |
|---|---:|---:|---:|---:|---:|
| 706 segnali congelati | 105 / 105 | 31.770 | 41.127 | 58.669 | 0 USD |
| 707 segnali dopo la correzione | 105 / 105 | 31.815 | 41.420 | 58.786 | 0 USD |

In entrambe le popolazioni le quantità iniziali e finali, le esecuzioni monetarie, il conteggio delle esclusioni per motivo e il massimo drawdown a tick concordano. La differenza massima di cassa, margine, rischio o NAV intermedio è inferiore a 0,000000000002 USD. I due motori condividono la definizione contrattuale ipotetica e le traiettorie pre-dimensionamento. Si contano 105 conti per popolazione perché 15 scenari sono applicati a cinque sale singole e due capitali condivisi. [Confronto congelato](indipendente-confronto.json) · [Confronto dopo correzione](parser-corretto/indipendente-confronto.json)

È stato anche eseguito un controllo delle uscite integrali a TP1 che riparte da testo originale e ZIP, con parser e simulatore autonomi. Sulla versione corretta sono state ricostruite **706 delle 707 istruzioni**. Per tutte le 706 comuni coincidono stato, orario e prezzo d’ingresso e, se risolta, ora e prezzo di chiusura su tutti i sei clock. Il testo con un risultato già in testa è la singola istruzione aggiuntiva ammessa dal parser principale. I due decoder storici interpretavano in modo opposto la zona spezzata. Sul lotto congelato concordavano 704 dei 705 ticket comuni per tutti i sei clock. Il controllo diretto qui descritto riguarda le traiettorie statiche. Per le traiettorie gestite resta disponibile il precedente controllo indipendente di messaggi e aggiornamenti. [Correzione di clock e messaggi](parser-corretto/indipendente-messaggi.json) · [Stato prima della correzione](indipendente-messaggi.json) · [Precedente verifica di gestione](../TRADEX-02/controllo-indipendente.md)

Nel primo prototipo indipendente una posizione aperta alla fine della copertura rimaneva valorizzata al precedente istante contabile. Fra 91 conti iniziali questo spiegava uno scarto massimo di 2,168 USD. L’aggiunta di un mark al cutoff conserva la posizione aperta e porta lo scarto finale a zero. Il primo riscontro e i libri precedenti sono conservati nell’archivio privato. La regressione sintetica controlla esplicitamente che nessuna vendita venga generata al cutoff.

## Riproduzione e raccolta futura

I comandi si eseguono con l’interprete del progetto dalla radice del clone. Il sistema richiede NumPy, le dipendenze Telegram del progetto e le copie autorizzate dei dati e dei messaggi. Gli aggregati e le impronte per ciascun conto si trovano nei confronti linkati sopra.

```sh
python -m lean.tradex03.independent_quotes
python -m lean.tradex03.independent_run
python -m lean.tradex03.independent_run --contract-only
python -m lean.tradex03.independent_compare
python -m lean.tradex03.independent_clock
python -m lean.tradex03.independent_parser_study
python -m lean.tradex03.independent_clock --corrected
python -m unittest discover -s tests -p test_tradex03_independent.py
```

Il replay prospettico installato applica la correzione alle radici pubblicate dopo il congelamento del 29 novembre 2026 alle 00:09:45.821169 UTC. Il registro conserva comunque ogni testo ricevuto. La prima esecuzione di servizio con il nuovo decoder è terminata correttamente. [Normalizzazione datata](../../lean/tradex03/parser_correction.py) · [Replay prospettico](../../lean/tradex_audit/versions.py)
