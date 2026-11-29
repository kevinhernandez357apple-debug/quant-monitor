# TradeX e Annaly · Verifica delle istruzioni e dei conti

Astra Pro, dai messaggi originali emergono **tre modifiche numeriche dello stop di NINJA** che la versione precedente ignorava. Tutte e tre erano collegate all’apertura tramite una risposta Telegram e tutte allargavano lo stop. Sullo stesso campione, con le stesse quotazioni e lo stesso capitale, correggerle porta il conto comune da **3.315,36 a 3.306,25 USD** su 5.000 iniziali. Il drawdown passa dal 38,05% al 38,22%. Una ricostruzione distinta, partita dai testi e dai bid/ask, ha confermato per i tre casi l’ingresso e i sette eventi di gestione o uscita. [Protocollo](protocollo.json) · [Controllo diretto](controllo-messaggi.json) · [Conti precedenti](../TRADEX-03/parser-corretto/e4h24-managed.json)

**Con le quotazioni acquisite in seguito**, il portafoglio corretto vale **3.304,32 USD** al 29 novembre 2026, ore 00:30:41 UTC. Il conto conserva 0,04 BTC di esposizione lunga tramite CFD, con una perdita aperta di 13,72 USD. I due nuovi archivi contengono l’intero prefisso già verificato e altri 12.060 tick. L’intervallo massimo tra due quotazioni successive nel prolungamento è 15,199 secondi. Il precedente modello applicato agli stessi prezzi aggiornati vale 3.313,43 USD. La variazione del patrimonio comprende prezzo e finanziamento simulato. [Aggiornamento dei due modelli](aggiornamento-quotazioni.json) · [Archivi, impronte e orari](cutoff.json)

## Un’assunzione per volta

Le simulazioni partono da 707 istruzioni complete distribuite sui cinque canali. Le prime diventano utilizzabili il 27 ottobre 2026 e le ultime il 28 novembre. L’ordine ha quattro ore di validità e ciascuna posizione ha fino a 24 ore dall’ingresso. I confronti nella tabella terminano con le quotazioni congelate del lotto 03. L’estratto conto del follower resta da acquisire. [Regole, fonti e costi ereditati](../TRADEX-03/README.md) · [Conti e differenze per sala](scenari.json)

| Trattamento | Comune, 1.000 USD | Comune, 5.000 USD | Drawdown del conto da 5.000 |
|---|---:|---:|---:|
| Regole congelate 03 | 747,53 | 3.315,36 | 38,05% |
| S1 · Correzione dei tre stop in risposta nativa | 746,51 | 3.306,25 | 38,22% |
| S2 · S1 più uno stop SNIPER associato per contesto | 746,51 | 3.307,34 | 38,20% |
| L1 · Chiusura del primo ingresso applicata all’unica tranche modellata | 749,07 | 3.254,23 | 38,58% |
| R1 · Gestione soltanto attraverso risposte native e revisioni archiviate | 759,59 | 3.410,00 | 36,22% |
| E1 · NOW immediato con stop e target già disponibili, ordini pendenti secondo il tipo | 725,55 | 3.246,70 | 36,82% |

Nel conto comune da 5.000 USD la correzione S1 costa direttamente 10,73 USD sulle tre operazioni. I volumi e le ammissioni successive recuperano 1,62 USD. Per NINJA separata da 1.000 USD il risultato passa invece da 839,24 a **845,10 USD**. La variazione diretta è −2,15 USD e le operazioni successive aggiungono 8,00 USD. Sul conto comune da 1.000 il diverso dimensionamento lascia il libro senza la posizione BTC finale. S1 è una correzione di lettura. S2, L1, R1 ed E1 descrivono diverse decisioni possibili del follower. [Attribuzione e vincoli](assunzioni.json)

Sul conto da 1.000 USD, TITAN rimane a 886,36 USD, AURUM a 1.000 senza esecuzioni, SNIPER a 1.010,09 su due operazioni e APEX a 955,90 USD nella correzione S1. Per SNIPER la diversa interpretazione dell’ingresso immediato, applicata allo stesso insieme di segnali, porta a 980,43 USD su sei operazioni chiuse. [Dettaglio per conto](scenari.json)

## Ingressi a strati, parziali e rientri

I messaggi distinguono i primi ingressi da altri strati della zona. Prezzi, quantità e sequenza del singolo abbonato restano sconosciuti. Per 594 zone APEX e NINJA la prova assegna lo stesso rischio totale a un ordine limit sul bordo vicino o a due ordini, uno per estremo. Gli altri segnali restano uguali. Nel libro comune da 5.000 USD un solo limit porta a **3.217,35 USD**. Con due limit il risultato è **3.345,08 USD** e il drawdown è 38,77%. Su 594 zone, 375 finanziano entrambe le gambe, 168 una sola e 51 nessuna. Quattro coppie ricevono lo stesso prezzo nello stesso istante. Applicare la chiusura del primo ingresso al solo ordine vicino porta a **3.315,38 USD**. Il conteggio per segnale riunisce entrambe le gambe e somma i profitti monetari delle quantità eseguite. [Disegno preregistrato](strati-protocollo.json) · [Esiti e conteggi per radice](strati.json)

Con le regole 03, il conto comune da 1.000 USD riceve 55 richieste di chiusura parziale mentre la posizione è finanziata. **52 arrotondano a zero** e tre risultano eseguibili. Il conto da 5.000 esegue tutte le 81 richieste sulle sue posizioni finanziate. Nel conto piccolo 295 ingressi potenziali restano sotto il lotto ammesso dopo aver applicato i vincoli. Per 263 basta il limite dell’1% per operazione a spiegare l’esclusione. Nel conto grande sono esclusi 18 ingressi, di cui 13 per il solo rischio aggregato del 3%. [Attribuzione completa, con cause concomitanti](assunzioni.json)

Per i preavvisi NOW privi di stop, si può osservare l’intervallo fino al successivo piano compatibile senza calcolare la quantità con informazioni future. Fra i preavvisi integri, si trovano sei corrispondenze NINJA e 17 SNIPER con strumento e direzione coincidenti entro quattro ore. Sono associazioni temporali. In SNIPER la mediana è 42 secondi. Due messaggi TITAN che annunciano un rientro sono seguiti entro 60 secondi da un nuovo piano completo. Il replay apre soltanto sul piano. [Censimento per sala](assunzioni.json)

## Livelli abbreviati e stop inizialmente incompatibili

Una prova separata ammette soltanto abbreviazioni dell’oro in cui un estremo a quattro cifre e un suffisso a tre identificano un unico prezzo entro 15 USD. Emergono quattro piani SNIPER aggiuntivi, con due TP1 e due stop sugli ingressi teorici. Il conto comune da 5.000 USD finisce a **3.305,55 USD**. Uno dei quattro piani ripete gli stessi livelli dopo una segnalazione di TP1 e pareggio. Se il follower possedeva già il primo setup e salta la seconda pubblicazione, il conto chiude a **3.344,15 USD**. Considerare la seconda pubblicazione un rientro resta plausibile. I prezzi abbreviati privi di un’unica espansione vicina restano esclusi.

Una terza prova riguarda un acquisto SNIPER con stop originariamente superiore al prezzo d’ingresso. Il messaggio immediatamente successivo rettifica esplicitamente lo stop dopo 14 secondi. Collegare i due post, attendendo la correzione per dimensionare l’ordine, aggiunge un percorso concluso allo stop. Il portafoglio comune da 5.000 USD arriva a **3.314,27 USD**. In tutte e tre le prove il conto SNIPER isolato da 1.000 USD rimane a 1.010,09 USD. L’ambiguità di un testo e le quantità effettivamente finanziabili hanno effetti diversi sui due conti. [Regole fissate prima del replay](sintassi-protocollo.json) · [Percorsi e risultati](sintassi.json)

## Il conto in euro suggerito dalla guida

A pagina 2 della guida Bullwaves fornita da Kevin, la procedura TradeX suggerisce STP, valuta **EUR** e leva 1:500. Il broker pubblicizza per STP un minimo di 0,01 lotti, stop-out al 50% e assenza di commissione separata. Le condizioni effettive del follower, i moltiplicatori dei simboli, gli swap storici e gli eseguiti restano da documentare. [Impronta della guida, pagina e limiti](contratto.json) · [Specifiche pubbliche dei conti](https://bullwaves.com/) · [Conto STP](https://bullwaves.com/helpcenter/what-is-a-standard-stp-account) · [Massimale pubblicizzato sui metalli](https://bullwaves.com/markets/metals)

Per 670 radici oro e Forex su 707 è disponibile EUR/USD a tutti i 596 ingressi potenziali e agli eventi di gestione, uscita e finanziamento. L’età massima del cambio a uno di questi istanti è 23,536 secondi. Dei 32 possibili ingressi BTC, 31 cadono con cambio vecchio oltre 60 secondi, fino a 42,81 ore. I due conti sottostanti escludono tutti i 37 segnali BTC e partono dalle istruzioni 03 prima della correzione S1. I 5.000 euro e i 5.000 dollari sono importi iniziali nominalmente uguali con potere d’acquisto differente. [Protocollo EUR](euro-protocollo.json)

| Conto iniziale | Margine assunto | Patrimonio finale | Rendimento | Drawdown a tick |
|---|---:|---:|---:|---:|
| 5.000 USD | 5% | 3.367,08 USD | −32,66% | 36,43% |
| 5.000 EUR | 5% | 3.374,33 EUR | −32,51% | 36,41% |
| 5.000 USD | 0,2% | 3.331,07 USD | −33,38% | 37,13% |
| 5.000 EUR | 0,2% | **3.372,01 EUR** | **−32,56%** | **36,46%** |

Ogni conto dimensiona l’ingresso nella propria valuta. Per accreditare un profitto in USD sul conto EUR si acquistano euro al prezzo ask EUR/USD. Per pagare una perdita si vendono euro al bid. Il calcolo include finanziamento simulato all’8% e spread storico Exness. Tutti i conti della tabella finiscono senza posizioni aperte. Per il conto EUR nel calcolo del drawdown 2.054 istanti intraposizione vengono esclusi perché un prezzo dello strumento o del cambio supera la soglia di freschezza. Per entrambi i conti USD, ammissioni, cassa, NAV e drawdown coincidono con il motore di controllo. Per i 14 conti EUR il secondo registro ricostruisce autonomamente lotti, ammissioni, conversioni, cassa e drawdown dai tick decodificati separatamente. Concordano tutti i movimenti e tutte le esclusioni. [Conti e copertura dei cambi](conto-eur.json) · [Verifica autonoma EUR](euro-verifica.json)

## Raccolta e verifica

Nei registri osservati il ricevitore TradeX ha recuperato 456 pubblicazioni e continua i controlli sulle cinque sale. Nessuna nuova istruzione operativa completa è arrivata dopo l’attivazione. Anche i due modelli Annaly congelati, con uscite distribuite e chiusura integrale a TP1, attendono il primo segnale prospettico misurabile. Il file riporta l’ultimo poll, le pause osservate e lo stato del servizio. Un poll che trova lo stesso testo alle due estremità lascia possibili versioni intermedie. Il +50% riferito dall’amico rimane da riconciliare con un estratto conto autorizzato che includa flussi, eseguiti, costi e posizioni aperte. [Stato dei due ricevitori](raccolta.json) · [Stato del confronto con il follower](contratto.json)

Per le cinque variazioni iniziali, le tre prove sugli strati, le tre interpretazioni SNIPER e i due modelli con prezzi BTC aggiornati i due motori hanno riconciliato tutti i **91 libri**. Ricalcolano ciascuno i propri lotti e prezzi di valorizzazione a partire dalle traiettorie precedenti al dimensionamento. La verifica distinta di lettura del testo copre tutti e tre i percorsi della correzione S1. I casi di attribuzione per contesto e il metodo seguito da un abbonato non sono eseguiti documentati. Le prove negative restano nei file. [Decoder](../../lean/tradex04/management.py) · [Controllo diretto](../../lean/tradex04/source_check.py) · [Prezzi e contabilità](../../lean/tradex04/replay.py)

## Riproduzione

Dalla radice del repository usare l’interprete del progetto con NumPy e le fonti private autorizzate dei lotti 02–03. Gli archivi di ricerca restano separati da database e servizi del Debian. Per il mark usare le copie di novembre già sigillate agli hash di cutoff.json. Una nuova acquisizione osserva una data di copertura diversa.

```sh
python -m lean.tradex04.replay
python -m lean.tradex04.source_check
python -m lean.tradex04.layers
python -m lean.tradex04.omissions
python -m lean.tradex04.account_currency
python -m lean.tradex04.euro_independent
python -m lean.tradex04.mark
python -m lean.tradex04.evidence
python -m unittest discover -s tests -p 'test_tradex*.py'
```

### Confronto dopo l’attivazione

Il servizio parallelo conserva il decoder congelato e applica la correzione S1 agli stop espliciti nel libro gemello per le nuove istruzioni pubblicate dal 29 novembre 2026 alle 01:05 UTC. L’ordine resta valido quattro ore e, una volta eseguito, la posizione ha una durata massima di 24 ore. I due modelli producono gestioni statiche e dinamiche per sala e per capitale condiviso. Lo stato riporta le istruzioni arrivate, quelle con quotazioni verificabili e le attese. Le due gestioni Annaly continuano con i protocolli già congelati. [Ricevuta prospettica aggregata](forward.json) · [Servizi e coda](../MULTI-04/stato.json)
