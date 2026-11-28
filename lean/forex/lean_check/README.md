# Controllo indipendente degli ordini FOREX in LEAN

La prova verifica una delle sette configurazioni di FX-01 su un segmento di sviluppo, con un portafoglio iniziale di 10.000 USD e zero versamenti. La strategia H1 acquista o vende alle 08 UTC in base al segno della differenza fra le medie semplici a 12 e 48 chiusure, poi chiude alle 16 UTC. Unità, orari, filtri e prezzi sono calcolati dall’algoritmo LEAN indipendentemente dal simulatore della campagna. Il confronto legge entrambi soltanto dopo l’esecuzione.

| Verifica | Risultato |
|---|---|
| Fonte, mercato e intervallo | Bid/ask HistData di EUR/USD, GBP/USD e USD/JPY, 3–29 gennaio 2010. Storico iniziale fino all’11 gennaio incluso. La prova negozia dal 12 al 29 gennaio, per 14 giorni feriali. |
| Motore | Launcher LEAN locale, commit `c1c7ef32ed2cbcf65c7b81ad73d7f70bce97a3fb`. Conto in USD con margine, leva consentita 1×, posizioni in unità di valuta base. |
| Prezzi | Barre H1 per le medie. Il feed tick di esecuzione contiene soltanto il primo vero tick di ciascuna ora, con data e ora dell’archivio. Mercato LEAN `forex/oanda` per specifiche e calendario. |
| Operazioni | 42 posizioni aperte e chiuse, 14 per coppia. Tutti gli 84 ordini corrispondono per timestamp, direzione, quantità e coppia. Nessun ordine rifiutato, posizione finale o rollover. |
| Spread, slippage, commissioni | Bid/ask corrispondenti per tutti i fill. Scarto massimo di prezzo fra motori 1,5 × 10⁻¹⁴, da aritmetica in virgola mobile. Slippage fisso 0,15 pip per lato. Commissioni totali identiche, 5,8536675 USD. |
| Saldo finale | 9.977,85239 USD in LEAN e 9.977,89632 USD nel simulatore FX-01, dopo i costi. |

La differenza di 0,04393 USD deriva dal trattamento del saldo in yen. Prima delle commissioni la somma dei round trip produce +20,54 USD e −3.325 JPY. LEAN conserva lo scoperto JPY nel portafoglio multivaluta e lo rivaluta in USD a fine prova. Il simulatore FX-01 converte ogni utile o perdita al lato bid/ask disponibile alla singola uscita. La somma del saldo USD e del controvalore dei JPY ricostruisce il valore finale LEAN con errore inferiore a 0,000001 USD.

Il controllo usa tre coppie, entrambe le direzioni e prezzi di mercato osservati. Il feed tick ridotto permette di verificare eseguiti sull’apertura oraria. Non contiene il percorso intrabar completo o la profondità del book. Nell’archivio LEAN ha letto 480 barre H1 e 460 tick per coppia nel proprio calendario di mercato, a fronte di 480–482 ore sorgente per coppia. Le 12 richieste ausiliarie senza file riguardano due giorni di dati al minuto nel dicembre 2009 e barre giornaliere. Il rapporto di esecuzione e la riconciliazione controllano le quantità effettivamente usate. Il benchmark LEAN è costante per questo collaudo contabile. Il confronto con VT, i test H4 e l’holdout appartengono alla campagna principale.

La prima esecuzione di collaudo usava lo snapshot della Security per calcolare il nozionale delle commissioni. Al timestamp condiviso da tick e chiusura H1 differiva dal midpoint eseguibile, fino a 0,000003 USD per ordine. La seconda esecuzione utilizza il bid/ask del tick effettivamente usato per l’ordine. Entrambi i risultati sono conservati sul Debian.

## Riproduzione

Eseguire dalla radice del progetto. I due nomi di output devono individuare cartelle nuove, per preservare le esecuzioni precedenti. Il campione comprende soltanto gennaio 2010. Si possono anche fornire i tre CSV canonici completi, il convertitore si ferma dopo il 29 gennaio 2010.

```bash
F="$HOME/.local/share/quant-monitor/forex"
python3 lean/forex/lean_check/convert.py "$F/validation-feed" "$F/lean-check-ripetizione-data"
python3 ops/lean-local --algorithm lean/forex/lean_check/main.py \
  --data "$F/lean-check-ripetizione-data" --output "$F/lean-check-ripetizione-run"
python3 -m lean.forex.lean_check.reconcile "$F/lean-check-ripetizione-run" "$F/validation-feed"
```

[Riconciliazione con il simulatore FX-01](../../../risultati/FX-01/provenienza/lean-check-201001-dev-02/reconciliation.json) · [Tutti gli ordini e cash book LEAN](../../../risultati/FX-01/provenienza/lean-check-201001-dev-02/storage/check.json) · [Riepilogo nativo LEAN](../../../risultati/FX-01/provenienza/lean-check-201001-dev-02/QuantMonitor-summary.json)
