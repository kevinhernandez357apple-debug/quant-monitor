# Replay dei segnali ricevuti nella settimana del 30 novembre

L'intervallo inizia il 29 novembre 2026 alle 23.00 UTC e termina il 4 dicembre alle 19.07 UTC, ossia dalle 00.00 del lunedì alle 20.07 del venerdì in Italia. Il conto settimanale parte liquido. I versamenti e i prelievi sono zero. Il registro disponibile termina con pubblicazioni native del 3 dicembre. Le operazioni eventuali del venerdì restano sconosciute. Una riga di conto completa si riferisce ai segnali effettivamente acquisiti.

## Confronti riproducibili

La sorgente storica è il commit 97c1e35. Il primo replay estende al nuovo cutoff le 12 configurazioni congelate. Il secondo esegue 12 diagnosi sugli stessi input. Ogni configurazione ha 5 conti separati da 1.000 USD e 2 conti comuni da 1.000 e 5.000 USD. Le 168 esecuzioni contabili sono scenari sovrapposti. La precedente settimana parziale al 2 dicembre mantiene cinque artefatti uguali dopo la riesecuzione con i suoi input congelati. I test automatizzati comprendono la simultaneità del cutoff su tre strumenti, l'esecuzione bid/ask dopo una lacuna, gli stop abbreviati e la forma imperativa dello stop.

| Esperimento | Fattore variato | Esempio verificabile sul modello |
|---|---|---|
| zone_s1_gap_exit → zone_s1_full_gap_exit | Aggiunge stop scritti per esteso nella forma imperativa nuda, su schede con simbolo esplicito, a parità di lettura zona | NINJA passa da +8,764 a +2,597 USD con 78 chiuse |
| now_risk_gap_exit → now_risk_full_gap_exit | Stessa correzione, con sei simboli NINJA inferiti dal contesto e lettura NOW | NINJA passa da −28,615 a −36,793 USD con 72 chiuse |
| now_risk_gap_exit → now_risk_stop_gap_exit | Collega indicazioni di invalidazione e interpreta il suffisso di due cifre dopo un verbo esplicito di spostamento | Sul caso che cambia, uno stop allargato di nuovo modifica il P&L di una singola oncia da −5,840 a −9,894 USD |
| now_risk_gap_exit → now_risk_size_gap_exit | Associa un'indicazione di mezza size al successivo rientro SNIPER, ricevuta prima dell'ingresso | Su un conto comune da 5.000 USD la quantità passa da 3 once a 1 e il guadagno passa da 30,195 a 10,065 USD |
| now_risk_complete_gap_exit e now_risk_complete_observed | Include le correzioni precedenti e un ulteriore stop espresso con due cifre in forma nuda, che richiede interpretazione | NINJA chiude a 967,340 USD. Il conto unico da 1.000 USD chiude a 943,917 o 937,784 USD secondo la gestione della lacuna in GBP/USD |

Il parser congelato salta quattro messaggi con stop esplicito a quattro cifre. Per un SELL il prezzo simulato di stop addebitato cambia da 3647,082 a 3649,149 USD per oncia. L'istruzione numerica intera è una correzione di lettura. Il suo effetto sulle quantità, sui successivi vincoli di rischio e sul conto è isolato a parità di campione, cambiando solo quella regola. Gli stop a due cifre sono interpretazioni contestuali e sono misurati separatamente. La diagnosi estesa li ammette soltanto in una reply NINJA alla scheda oro identificata, scegliendo il livello con quel suffisso più vicino allo stop completo già conosciuto, entro 10 USD per oncia. Ciascuna versione vale dalla sua ricevuta locale più un secondo. La ricostruzione delle regole comunicate via WhatsApp ha un protocollo distinto.

I due motori condividono ricevute, mappa semantica e tick Exness. Ricalcolano separatamente ammissioni, dimensioni minime e arrotondamenti, cassa, finanziamento, margine, rischio, eseguiti e NAV anche con posizioni aperte. Il numero di ingressi personali, i fondi depositati e le sale effettivamente seguite richiedono dati del follower. La proxy di conto mantiene 1% di rischio individuale e 3% di rischio aggregato, 5% di margine e 8% di stima annua del rollover. Il passo è di un'oncia per oro e 1.000 unità base per EUR/USD e GBP/USD. Il book applica il prezzo bid o ask secondo il lato, assumendo 0,05 USD/oncia o 0,00002 USD per unità FX di slippage sugli ordini a mercato. Per la chiusura limite a target vale il prezzo del limite.

## Perché il conto rigoroso si arresta

Per TITAN il terzo segnale, long GBP/USD, apre a 1,29760 prima dei costi. Il 3 dicembre alle 21.20.30,966 UTC c'è un intervallo di 66,234 secondi fra due tick, superiore alla soglia congelata di 60 secondi. Il conto stretto conserva il prefisso fino all'istante prima della prima scheda dall'esito incerto, alle 10.54.33,428 UTC del 3 dicembre. Il valore aperto presente al prefisso è relativo a una posizione precedente ancora in corso a quell'istante. I due conti condivisi hanno la stessa barriera. Le altre sale possono continuare autonomamente. L'ordine individuale TITAN mostra due sensibilità con la stessa presa di posizione. La prima chiude al primo bid disponibile dopo la lacuna più lo slippage. La seconda segue i tick pubblicati consentendo fino a dieci minuti senza quotazione, e la posizione raggiunge lo stop la mattina successiva, con finanziamento overnight. I prezzi durante i vuoti restano sconosciuti. Questi scenari condizionali non delimitano tutti gli esiti possibili.

Il 4 dicembre i tre archivi Exness si fermavano fra le 18.30.40 e le 18.30.58 UTC, precedendo il cutoff di circa 36 minuti. Tutte le posizioni ricostruibili delle quattro sale oro erano già chiuse o escluse prima. Per la prima lacuna GBP/USD il file alternativo GBPUSDm Exness del 3 dicembre non contiene tick interni. È una variante dello stesso fornitore, con condizioni di quotazione diverse. I tentativi sul feed indipendente Dukascopy del 3 dicembre sono scaduti. [Documentazione tick Exness](https://get.exness.help/hc/en-us/articles/360021547851-Tick-history)

## Riproduzione

Eseguire dalla radice del progetto. WK punta alla nuova cartella privata, con standard/private/associazioni.json congelato sullo stesso hash del manifesto. Gli script leggono il database locale delle ricevute in sola lettura. I raw e la mappa manuale sono riservati. Riutilizzare i file dei tick verificandone le impronte quando si replica uno specifico snapshot.

```bash
export OPENBLAS_NUM_THREADS=1
python -m lean.tradex_week.fetch_quotes "$WK/standard" 2026-11-29T23:00:00+00:00 2026-12-04T19:07:00+00:00 --symbols XAUUSD EURUSD GBPUSD
python -m lean.tradex_week.week "$WK/standard" --until 2026-12-04T19:07:00+00:00 --links "$WK/standard/private/associazioni.json"
python -m lean.tradex_week.continuation "$WK/standard" "$WK/replica"
for name in standard replica
do
  python -m lean.tradex_week.check "$WK/$name"
  python -m lean.tradex_week.decisions "$WK/$name"
  python -m lean.tradex_week.summarize "$WK/$name/public" "$WK/$name/public/conti.csv"
done
python -m lean.tradex_week.continuation "$WK/standard" "$WK/replica" --report-only
python -m unittest discover -s tests -p 'test_tradex*.py'
```
