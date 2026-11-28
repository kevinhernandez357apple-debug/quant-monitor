# Annaly · Due gestioni sullo stesso archivio

Astra Pro, la scelta di quante once liquidare al primo target cambia il segno del conto storico. Nello scenario base senza versamenti, distribuite le uscite, 10.000 USD diventano **9.362,93 USD**. Liquidando al primo target da 50 pip tutte le once residue, diventano **10.357,63 USD**. Le 92 operazioni sono le stesse. La differenza di 994,70 USD comprende **972,15 USD dalla diversa uscita a parità di quantità iniziale** e **22,55 USD dal successivo ridimensionamento delle operazioni**. Il primo valore ricalcola parziali, arrotondamenti, commissioni e finanziamento tenendo fisse le once d’ingresso della gestione distribuita. [Confronto per conto](annaly-confronto.json) · [Ricostruzione indipendente e attribuzione](annaly-verifica-indipendente.json)

| Costi | Apporto mensile USD | Capitale versato USD | Saldo distribuito USD | Saldo al TP1 USD | Trade comuni | Quantità diverse sui comuni | Da perdita a utile | Trade aggiuntivi al TP1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Base | 0 | 10.000 | 9.362,93 | 10.357,63 | 92 | 28 | 33 | 0 |
| Base | 500 | 11.000 | 10.275,56 | 11.403,35 | 92 | 30 | 34 | 0 |
| Avversi | 0 | 10.000 | 9.129,17 | 10.255,24 | 91 | 42 | 38 | 1 |
| Avversi | 500 | 11.000 | 10.078,41 | 11.269,61 | 91 | 25 | 36 | 0 |

**Confermata.** Tutti gli otto saldi replicano i risultati di `62441da`. Nel caso avverso senza apporti il TP1 integrale ammette un ingresso aggiuntivo di un’oncia, con perdita di 6,52 USD. Nel caso base senza apporti il profit factor passa da 0,662 a 1,258 e il drawdown misurato ai mark di un minuto passa dall’8,23% al 2,96%. In nessuno dei quattro confronti un trade comune passa da utile netto a perdita netta.

**Cambiata per una diversa interpretazione.** Entrambe le regole usano la stessa zona, lo stesso stop e gli aggiornamenti ammessi. Nel conto distribuito, per una posizione di una o due once, l’arrotondamento lascia zero once al primo target. Con tre once, al primo target se ne chiude una. La variante liquida tutte le once ancora aperte. Restano efficaci le chiusure manuali esplicite che precedono il target. Il confronto riguarda 124 istruzioni canoniche senza edit visibile, dal 3 settembre al 28 novembre 2026. L’ultima quotazione disponibile è del 27 novembre. La convenzione di 0,10 USD/oncia per pip, il limite d’ingresso di quattro ore e quello di detenzione di 24 ore sono assunzioni del modello. Le condizioni negoziabili del conto di un iscritto richiedono la specifica del suo broker. [Controlli precedenti su durata e quantità](../REVISIONE-ASTRA-01/annaly.json)

**Controllo indipendente.** Una seconda implementazione ha letto il censimento privato dei messaggi, ricostruito i collegamenti delle risposte, escluso i gruppi con edit e decodificato autonomamente **20.491.784 quotazioni** bid/ask da 26 ZIP Exness. Per il contratto, l’orologio e la mappa delle copie usa le stesse ipotesi del confronto. Verifica l’intero campione di 124 istruzioni, che comprende i tre ticket scelti con il seme preregistrato e tutti i 38 ticket unici che cambiano segno in almeno uno scenario. Le due implementazioni concordano su identità, orari di ingresso e chiusura, quantità e risultato di ogni posizione chiusa. Lo scarto monetario massimo per trade è inferiore a 0,000001 USD. La conferma riguarda l’esecuzione di queste regole sui prezzi della stessa fonte. [Protocollo e campionamento](annaly-protocollo.json) · [Verifiche dettagliate](annaly-verifica-indipendente.json)

**Ancora non verificabile sui nuovi segnali.** Il protocollo prospettico dei due bracci è congelato il 28 novembre 2026 alle 21:52:32 UTC. Il servizio di replay è stato eseguito sul giornale reale dopo il congelamento. Non risultavano ancora nuovi ticket operativi e il rendimento prospettico rimane indeterminato. La disponibilità è l’istante locale di ricezione di ogni versione. Un edit economico ambiguo interrompe il tratto verificabile per il conto ancora esposto. Gli eseguiti del broker, le scelte personali e il +50% riferito richiedono documentazione distinta. [Ricevuta del servizio e stato dei due conti](annaly-prospettico.json)

## Riproduzione

Il codice e le istruzioni usano Python 3 con NumPy e l’archivio privato autorizzato del progetto. Occorrono i messaggi, la mappa delle copie e i file originali del feed. I comandi seguenti si eseguono dalla radice del checkout. Le due ricostruzioni verificano sia il modello storico sia la nuova attribuzione.

```sh
python3 -m lean.astra_revision.annaly_match risultati/TRADEX-02/annaly-confronto.json risultati/REVISIONE-ASTRA-01
python3 -m lean.astra_revision.annaly_raw_quotes
python3 -m lean.astra_revision.annaly_verify risultati/TRADEX-02/annaly-verifica-indipendente.json
python3 -m unittest discover -s tests -p 'test_annaly_paired_forward.py'
```

Sul Debian operativo il timer esistente esegue `lean.astra_revision.prospective`, che aggiorna anche i due bracci tramite `lean.astra_revision.annaly_forward`. La prima copia del protocollo si conserva privatamente in `~/.local/share/quant-monitor/annaly/ANNALY-PAIR-02/protocol.json` e corrisponde byte per byte a `annaly-protocollo.json`. Il modulo verifica l’impronta prima di ogni replay. Le prove sintetiche esercitano un ingresso successivo alla ricezione, l’uscita integrale al TP1 seguita da stop sul residuo della strategia distribuita e un edit economico dopo il TP1.
