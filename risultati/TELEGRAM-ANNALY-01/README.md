# Annaly · segnali XAUUSD e verifica dei risultati

**Il segno del risultato dipende da come si esce.** Dal 3 settembre al 28 novembre 2026 il conto da 10.000 USD termina a 9.189,34 USD con la ripartizione originaria su tre obiettivi. Chiudendo tutta la quantità residua al primo target da 50 pip, termina a 10.692,57 USD con gli stessi costi base. Il PAC oro chiude a 8.218,52 USD. Il risultato effettivo di chi ha seguito il canale richiede le sue date e i suoi eseguiti. [Risultati originari](replay.json) · [Controllo delle uscite al TP1](verifica-tp1.json) · [Audit delle schede VIP](censimento.md)


## Quali operazioni sono entrate nel conto

Su 2.085 post leggibili, 212 ticket riportano zona, stop e obiettivi. Cinque ripubblicazioni entro un secondo hanno la stessa immagine byte per byte e lo stesso testo. La simulazione principale consolida le loro risposte ed esegue ciascuna istruzione una sola volta. Delle **207 istruzioni distinte**, 157 hanno ingresso ed esito sui prezzi nel modello base, 35 non entrano nella zona, 12 vengono annullate prima dell’ingresso, due hanno stop dalla parte sbagliata e una modifica impedisce di determinare l’ordine. Nove dei 157 ingressi eccedono i vincoli del conto o hanno size inferiore a un’oncia. Restano **148 posizioni chiuse**. Le 66 analisi giornaliere con 234 condizioni, i quattro richiami non standard senza tutti i target e gli aggiornamenti senza collegamento univoco rimangono nel registro separato. [Perimetro e categorie](censimento.md)

Il calcolo usa 20.491.784 tick bid/ask XAUUSD di settembre–novembre, con agosto come storico iniziale. Gli orari sono UTC, con ordine originale delle righe anche a parità di millisecondo. L’archivio mensile parziale di novembre ripeteva una data e ometteva la seduta del 27. Per il mese sono stati richiesti gli archivi giornalieri dall’1 al 27. Il manifest identifica i file, le date senza archivio e l’impronta di ciascuna serie. Una lacuna superiore a 15 minuti in attesa o in posizione è segnalata, anche se cade a mercato chiuso. Le quotazioni sono indicative della sede. [Manifest del mercato](mercato.json) · [Archivio del fornitore](https://www.exness.com/tick-history/)

Il replay compra all’ask e vende al bid dopo un ritardo base di cinque secondi. Richiede un prezzo nella zona entro quattro ore. La scadenza di una posizione è 24 ore dal fill, al primo tick utile. I target sono tre gambe della stessa posizione. La convenzione primaria è 0,10 USD/oncia per pip, con obiettivi di 50 pip, 200 pip e una terza gamba aperta. L’esecuzione base usa spread osservato, slippage di 0,05 USD per oncia e per lato, commissione di 0,035 e finanziamento annuo ipotetico del 5% sul nozionale al rollover UTC. Il rischio iniziale è lo 0,5% dell’equity al livello dello stop, con budget simultaneo del 2% e limite del nozionale all’apertura di tre volte l’equity. Lo stop può essere superato da un salto di prezzo. Queste dimensioni e tariffe sono ipotesi di ricerca. [Protocollo congelato](prereg.json) · [Motore](../../lean/annaly/replay.py)

## Cosa cambia se si chiude tutto al primo target

I ticket indicano un primo obiettivo fra 50 e 100 pip. Questo controllo successivo al backtest confronta entrambi gli estremi. Chiude tutta la quantità ancora aperta quando si raggiunge il primo target e applica le istruzioni di gestione esplicite già disponibili. Le 207 istruzioni, le quotazioni, la definizione di pip (0,10 USD/oncia), il conto da 10.000 USD senza apporti e le regole di rischio sono le stesse. Cambiare il momento delle uscite cambia anche il capitale disponibile per gli ingressi successivi.

| Gestione | Trade in utile / chiusi, base | Saldo base USD | Saldo avverso USD |
|---|---:|---:|---:|
| Tre obiettivi, modello originario | 44 / 148 | 9.189,34 | 8.905,28 |
| Intera posizione residua al TP1 da 50 pip | 98 / 152 | 10.692,57 | 10.417,53 |
| Intera posizione residua al TP1 da 100 pip | 60 / 144 | 9.950,86 | 9.631,78 |

Il risultato positivo con uscita a 50 pip rende plausibile un guadagno di chi ha scelto questa gestione nel periodo. È un controllo retrospettivo sullo stesso campione. Orari effettivi, broker, taglia e uscite del singolo follower rimangono da riconciliare con il suo storico. Il controllo ricalcola i percorsi dai tick e una seconda implementazione contabile riconcilia saldi, operazioni, profit factor, drawdown, commissioni e finanziamento. [Tutti i valori](verifica-tp1.json) · [Codice di replica](../../lean/annaly/tp1_check.py)

## Saldo e rischio

![Saldo del conto da 10.000 USD alle tre chiusure mensili e perdita finale per convenzione di esecuzione](conto-e-sensibilita.png)

| Modello | Apporto mensile | Totale conferito USD | Saldo segnali USD | PAC oro USD | Drawdown al minuto |
|---|---:|---:|---:|---:|---:|
| Base | 0 | 10.000 | 9.189,34 | 8.218,52 | 11,29% |
| Base | 500 | 11.000 | 10.120,67 | 9.218,52 | 11,14% |
| Avverso | 0 | 10.000 | 8.905,28 | 8.159,82 | 12,68% |
| Avverso | 500 | 11.000 | 9.870,39 | 9.159,82 | 12,12% |

Nel caso base senza apporti, 44 posizioni su 148 guadagnano (29,73%). La vincita media è 1,71 volte la perdita media. Il profit factor è 0,725, con media netta di −5,48 USD e −0,146 volte il rischio iniziale per posizione. Si osservano 11 perdite consecutive e al massimo tre posizioni contemporanee. Le commissioni ammontano a 51,59 USD e il finanziamento a 18,44 USD. Spread e slippage sono già nei prezzi. Il drawdown usa chiusure al minuto e istanti degli ordini e può sottostimare escursioni intraminuto. Il PAC ha il medesimo vincolo di once intere. I due versamenti da 500 USD restano liquidi se il saldo disponibile non permette di acquistare un’altra oncia.

| Sensibilità, capitale iniziale 10.000 USD | Saldo senza apporti | Saldo con 500 USD/mese |
|---|---:|---:|
| Stessi costi base e ritardo di 60 secondi | 9.207,14 | 10.130,36 |
| Stessi costi base e ritardo di 300 secondi | 8.754,55 | 9.730,91 |
| Pip di 0,01 USD/oncia | 8.883,73 | 9.995,43 |
| Primo target a 100 pip | 8.961,38 | 9.847,14 |
| Terzo target fisso a 500 pip | 9.749,79 | 10.629,41 |
| Esclusi i tre ticket con conferma grafica discrezionale | 9.254,80 | 10.164,78 |
| 212 post trattati separatamente | 9.193,38 | 10.124,71 |
| Residui di once allocati ai primi target | 9.414,97 | 10.400,02 |

Nel calcolo primario le prime due gambe ricevono un terzo arrotondato per difetto e l’ultima le once residue. Con una posizione da una o due once, questa scelta assegna tutto all’ultimo target. La ripartizione alternativa bilancia le tre gambe e assegna l’eventuale resto ai primi target. Lo scenario avverso aumenta latenza a 60 secondi, spread a 1,5 volte, slippage a 0,20 USD, commissione a 0,07 e finanziamento all’8%. La lettura dei grafici ha individuato tre ingressi condizionati a conferme discrezionali. Il primo conto simula il tocco della zona. Il controllo che li esclude chiude a 9.254,80 USD senza apporti. Le loro dichiarazioni restano indeterminate. Le proposte facoltative vengono accettate quando interpretabili e marcate come discrezionali. Un parziale senza quantità o un’uscita riferita a un diverso prezzo d’ingresso resta incerto. [Audit della contabilità e delle tranche](audit/accounts.json)

Sul conto senza apporti settembre produce +223,22 USD, ottobre −326,56 e novembre −707,32. Gli acquisti perdono 822,78 USD, le vendite guadagnano 12,11. Il confronto descrittivo per volatilità usa solo le 24 ore di mercato completate prima del trade e una soglia fissata sulla mediana di agosto. Le 81 operazioni sopra soglia perdono 508,61 USD e le altre 67 perdono 302,06. Le 106 posizioni chiuse senza ambiguità rilevata o lacune perdono 1.821,22 USD. Le 42 condizionali guadagnano nel modello 1.010,56 USD. I due importi sono contributi al medesimo conto. [Dettagli per mese, direzione e volatilità](replay.json)

## Disponibilità, prezzo dichiarato ed esecuzione

Le prime osservazioni sono retrospettive. Per 84 dei 212 post risulta una modifica. Per dieci ticket almeno una risposta precede l’ultima versione leggibile. Il motore rende utilizzabile il testo visibile solo dalla pubblicazione o, se modificato, dall’ultima modifica. Per due istruzioni esplicite di rettifica del target, una riguarda un livello ancora da raggiungere, l’altra arriva quando la posizione del modello non è aperta. L'orario in cui il trader aveva davvero deciso un livello rimane indeterminato. [Verifica delle sequenze temporali](chronologie.json)

Su **325 affermazioni di movimento o stop** rilevate negli aggiornamenti, **23** sono compatibili con la sequenza dei prezzi nel modello, **14** sono contraddette dalla quotazione Exness persino assegnando il bordo più favorevole della zona, e **288** rimangono indeterminate. Fra queste ultime, 95 mancano di un ticket univoco. La verifica usa il momento della dichiarazione, lo spread e la convenzione sui pip documentata sopra. Una quotazione compatibile dimostra che quel movimento era raggiungibile sul feed. **Gli eseguiti verificati presso un broker sono zero.** Su 11 delle 14 contraddizioni, anche una serie diversa da Exness esclude il movimento annunciato. HistData ne corrobora 10 usando gli estremi più favorevoli dei minuti completi e l’archivio M1 attribuito a Dukascopy ne corrobora 8. I gruppi si sovrappongono. Per le altre tre la copertura o il controllo orario sono insufficienti. Il download orario ufficiale Dukascopy ha restituito HTTP 429. [Controllo su fonti esterne](audit/venue-check.json)

Un esempio indipendente riguarda il riepilogo grafico del 9 novembre 2026. Le undici zone di ingresso indicate per GOLD vanno da 2.636 a 2.671 USD. Nei 303.141 tick XAUUSD di quel giorno il bid minimo era 4.054,858 e l’ask massimo 4.148,873. Estendendo la finestra a tutti i fusi civili il minimo resta 4.054,143. Anche leggendo la data nel formato statunitense, come 11 settembre, il minimo osservato è 4.291,711. La grafica è incompatibile con quei prezzi e quelle date. Il controllo documenta la discrepanza senza stabilirne la causa.

Sulle 44 schede VIP distinte ho letto 612 righe. Il totale in pip coincide con le righe in 20 schede ed è incompatibile in 24. In 23 delle 24 discrepanze la somma si legge per intero. Nel caso restante l’unica cifra incerta è positiva e il totale delle altre righe supera già quello pubblicizzato. In nove schede il numero di operazioni visibili differisce da quello dichiarato. Su 603 coppie di prezzi leggibili, 13 rimangono fuori dall’intero intervallo quotato anche estendendo di 14 ore entrambi i lati del giorno. Nove ulteriori coppie sono illeggibili o malformate. La presenza di una zona nel range giornaliero lascia aperti sia il momento d’ingresso sia il profitto. Le verifiche aritmetiche sulle immagini e sulle didascalie riguardano insiemi separati. [Verdetti aggregati e motivi](replay.json) · [Confronto con i riepiloghi VIP](censimento.md) · [Tutte le verifiche sulle 44 tavole](tabelle-vip.json)

Le regole autonome generano segnali dai prezzi prima del confronto con il canale. Su 70 istruzioni di novembre, il ritorno alla media H1 ne spiega tre, genera 22 avvisi aggiuntivi e perde 337,11 USD con una posizione da un’oncia. Il breakout guadagna 177,06 USD su sette operazioni nello stesso mese, dopo una perdita di 191,96 USD in sviluppo, e corrisponde a un solo ticket. La regola sull’apertura di New York tratta dalle immagini genera otto ingressi effettivi, nessuno abbinato. La strategia originale rimane indeterminata. [Quattro ipotesi e controlli temporali](ipotesi/README.md)

## Come verificare

Il confronto indipendente prende i primi due ticket ammissibili di ogni mese e legge direttamente i CSV del fornitore. Su sei finestre, 6.945.573 osservazioni incluse le sovrapposizioni coincidono con l’indice tick. Entrate e componenti delle uscite coincidono su tutti e sei i casi a entrambe le tariffe. Il controllo contabile replica saldi, commissioni, esposizioni e drawdown sui percorsi completi. [Audit campionario](audit/verification.json) · [Conti replicati](audit/accounts.json)

Sul Debian il registro privato nella cartella della campagna comprende `registre-operationnel.json` con i 207 ticket consolidati, riferimenti originali, esiti, motivazioni e componenti delle uscite. Il timer utente `quant-monitor-annaly.timer` controlla i nuovi messaggi circa ogni tre minuti. Le versioni osservate dopo la chiusura della coorte entrano nel registro prospettico. I prezzi passati non provano cosa fosse visibile fra due letture.

Da un clone, con Python, NumPy, g++ e il deposito privato autorizzato, i moduli `lean.annaly.quotes`, `lean.annaly.replay` e `lean.annaly.timing` accettano rispettivamente il percorso del manifest, la directory di output e il percorso di `chronologie.json`. Il modulo `lean.annaly.reverse` accetta la directory dei risultati delle ipotesi. L’indice multiasset offre entrambi i dossier e la dashboard. [Consegne della ricerca](../MULTI-02/README.md)
