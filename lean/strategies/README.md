# Strategie XAU/USD per LEAN

Ogni directory contiene un `main.py` indipendente. Si può copiare il file in un nuovo progetto Python di QuantConnect oppure avviarlo con il motore LEAN locale. I due algoritmi di seguito rifiutano l'avvio in modalità live. Il backtest usa il simbolo XAUUSD del mercato OANDA, rappresentato in LEAN come CFD sull'oro. La disponibilità del dataset e la sua copertura sul Web dipendono dall'account.

| Progetto | Parametri | Valori iniziali |
|---|---|---|
| `medie_20_100` | `fast`, `slow`, `monthly-deposit` in USD | 20, 100, 500 |
| `impulse_oracle_ricerca` | `exit-bars`, `stop-atr` | 240, 3 |

Entrambi accettano `start` e `end` nel formato AAAA-MM-GG, estremi inclusi. L'intervallo predefinito va dal 1° gennaio 2022 al 31 dicembre 2023. Il conto parte da 10.000 USD, con leva massima 1. La sottoscrizione a quotazioni bid/ask da un minuto ha il riempimento dei dati mancanti disattivato. Ogni decisione viene fissata al termine della barra. Il market order usa la prima successiva quotazione al minuto disponibile. Con dati al minuto si può osservare uno scarto rispetto all'esecuzione all'apertura M15 di Pine. Gap, differenze fra feed e il modello di riempimento degli stop possono cambiare gli eseguiti. Il codice non aggiunge un modello di swap specifico di Bullwaves. [CFD OANDA in LEAN](https://www.quantconnect.com/docs/v2/writing-algorithms/securities/asset-classes/cfd/requesting-data) · [Modello dei prezzi di esecuzione](https://www.quantconnect.com/docs/v2/writing-algorithms/reality-modeling/trade-fills/supported-models/latest-price-model)

Il benchmark standard LEAN su XAUUSD usa il file orario `cfd/oanda/hour/xauusd.zip`, con il membro `xauusd.csv` e gli orari di inizio in UTC. Il convertitore `quant_monitor.lean_quotes` aggrega automaticamente le quotazioni al minuto già importate. Su un archivio esistente si può eseguire `python3 -m quant_monitor.lean_hourly --data CARTELLA_DATI`. Il calcolo mantiene separati bid e ask e produce una candela solo per le ore effettivamente osservate.

## Medie a 20 e 100 sedute

Il campionamento usa la quotazione che termina alle 16:00 di Londra nelle sedute feriali. Il segnale usa il punto medio fra bid e ask. In caso di assenza di quel minuto la seduta viene saltata. Un intervallo superiore a dieci giorni fra osservazioni azzera le medie. La strategia richiede anche uno storico precedente alla data di inizio del test per il riscaldamento. La commissione è di 0,05 USD per oncia e per lato. Il Tester LEAN opera su un'oncia e gli ordini sono contrassegnati BUY, SELL o INIT LONG per l'acquisto di allineamento a inizio test. Il grafico «Conti con versamenti USD» espone due simulazioni distinte che partono da zero, ricevono gli stessi versamenti, applicano spread bid/ask e commissioni e arrotondano gli acquisti al millesimo di oncia. I depositi sono virtuali e non entrano nel rendimento calcolato da LEAN per la strategia a un'oncia.

La verifica della logica sui prezzi midpoint dello studio precedente ha riprodotto gli orari di tutti i 26 segnali su 247.178 barre M15, inclusi il BUY del 27 agosto e il SELL del 5 ottobre 2026 alle 16:00 di Londra. Il confronto ha usato esclusivamente i prezzi di mercato già presenti nel progetto, senza inviare archivi di quotazioni sul Web.

## Impulse + Oracle Ricerca

Il modello consolida le quotazioni in barre M15 e calcola la media zero lag, le bande ATR, il momentum Hull e la media a 960 barre. Gli estremi per l'uscita a canale escludono la barra in corso. La dimensione in once intere è limitata sia all'85% del patrimonio, sia allo 0,75% rispetto alla distanza dello stop; il rischio effettivo può aumentare in presenza di gap. Lo stop viene collocato sul prezzo eseguito. La commissione è di 0,25 USD per oncia e per lato, oltre allo spread di mercato. Formule e attribuzioni sono conservate nel sorgente Pine originale. [Sorgente Pine](../../tradingview/ImpulseOracleRicerca.pine)

Nella verifica su 23.555 barre M15 del 2017, tutte le 22.596 osservazioni utilizzabili hanno restituito la stessa direzione di ingresso, lo stesso esito del filtro di uscita e la stessa distanza di stop del replay precedente a parità di prezzi e tick. Si tratta di 114 segnali di ingresso candidati prima dei filtri posizione e dimensione. Questa verifica confronta la logica delle strategie. Il motore e gli eseguiti vanno confrontati usando feed e costi dichiarati.
