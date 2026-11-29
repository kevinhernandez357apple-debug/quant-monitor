# QQQ · Da dove vengono i 7,22 punti annui

Sul conto da 10.000 USD al 30 settembre 2026 la revisione mensile arriva a **76.837,11 USD**, la trimestrale a **42.658,18 USD**, il PAC QQQ a **66.070,73 USD** e VT a **31.358,50 USD**. Si tratta del conto senza versamenti dal 1º gennaio 2017, con indice di rendimento totale, costo proporzionale dello 0,03% e 1 USD per ordine. Le due strategie hanno lo stesso drawdown giornaliero, arrotondato al 28,56%. La regola confronta la performance di QQQ e SPY sulle 252 sedute comuni precedenti. Se prevale QQQ detiene QQQ, altrimenti rimane in USD. SPY è il segnale di confronto, VT è il benchmark globale.

| Periodo | Mensile | Trimestrale gennaio | PAC QQQ | Cosa è accaduto |
|---|---:|---:|---:|---|
| 2022 | +0,96% | 0,00% | −32,58% | Entrambe le strategie hanno evitato quasi tutta la discesa. |
| 2023 | +27,70% | +10,96% | +54,86% | La mensile ha partecipato al rialzo maggio–inizio luglio, quando la trimestrale era liquida. Entrambe hanno perso parte del recupero rispetto al PAC. |
| 2025 | +29,80% | +4,18% | +20,77% | La mensile era liquida durante la discesa febbraio–inizio aprile, poi investita durante il rialzo maggio–inizio luglio. |
| Gennaio 2017 – settembre 2026, annualizzato | +23,27% | +16,05% | +21,38% | Nove intervalli di esposizione diversa. Undici ordini per la mensile, sette per la trimestrale. |

Il 2023 e il 2025 spiegano insieme il **61,25% della differenza logaritmica complessiva** fra le due strategie. Il rapporto finale fra i due patrimoni è 1,801. Eliminare matematicamente i fattori di rendimento del 2022 riduce quel rapporto a 1,784. Eliminarli sia per il 2022 sia per il 2023 lo riduce a 1,550. L’operazione mantiene le decisioni originali e serve solo all'attribuzione.

Il divario da calendario è **7,2403 punti annui** senza attrito e **7,2223** dopo i costi. Il costo fisso assorbe 0,0010 punti, quello proporzionale 0,0170. Il ponte comprende la valutazione al netto del costo di liquidazione. Il mensile ha pagato complessivamente 118,05 USD, il trimestrale 52,09 USD. Per ciascun intervallo sono archiviati la chiusura della seduta precedente, la prima seduta con rendimento e il lato investito. I fine settimana contano solo nella durata in calendario. [Riconciliazione sugli ordini e sulle curve](controllo-indipendente.json) · [Tutti gli scenari 0 e 500 USD, base e stress](attribution.json).

## Quanto pesa la scelta del calendario

Mantenendo la revisione trimestrale e cambiando solo il primo mese, il rendimento passa dal **16,05%** di gennaio al **23,84%** di febbraio o al **18,12%** di marzo. Sono diagnostiche retrospettive. La candidata mensile resta congelata. Un lotto successivo ha diviso capitale e versamenti in tre quote indipendenti, una per calendario. La strategia combinata rende **19,74%** dal 2017 contro **21,38%** del PAC, e **20,87%** dal 2020 contro **20,70%** del PAC. La prova chiude sotto il criterio preregistrato. La motivazione viene dal lavoro di Hoffstein, Faber e Braun sulla sensibilità alla data di ribilanciamento. [Fonte primaria](https://www.thinknewfound.com/rebalance-timing-luck) · [Specifiche](../ratei/protocollo.json) · [Conti](../ratei/result.json) · [Ricevuta del servizio](../ratei/receipt.json).

La replica esistente con quote intere, prezzi d’apertura e dividendi porta la mensile a **22,40%** contro **21,27%** del PAC, con drawdown a chiusura del **28,44%** e intraday ricostruito del **30,27%**. La differenza rispetto alla simulazione sull’indice dipende da ipotesi di esecuzione diverse. [Conti fisici congelati](../../CICLO-05/qqq-verifica/conti.json.gz).

## Dati successivi al congelamento

L'estensione 1º ottobre–27 novembre 2026 era già disponibile nelle precedenti analisi. Su questo breve intervallo, ripartendo da 10.000 USD, il mensile perde **8,29%** e il trimestrale e il PAC perdono **12,34%**. Sono rendimenti cumulati. La finestra ha valore descrittivo.

La raccolta esistente mantiene il mensile di dicembre. Per il confronto accoppiato è stata preregistrata la **prima seduta comune del gennaio 2027, il 4 gennaio**. Entrambi i conti iniziano con lo stesso capitale e seguono le rispettive frequenze per un anno. Ogni revisione deve avere un'intenzione registrata prima dell'apertura sulla chiusura precedente. Il programma controlla hash, calendario, salti e tempestività prima di usare le osservazioni. Al congelamento la seduta più recente era il 27 novembre e nessun rendimento prospettico era maturato. Le serie future sono valori di fine giornata del fornitore. Il protocollo non deduce eseguiti da quei dati. [Protocollo](protocollo.json) · [Prima esecuzione osservata](ricezione.json) · [Calendario delle borse](https://www.nyse.com/trade/hours-calendars).
