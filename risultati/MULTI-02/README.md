# MULTI-02 · consegne ad Astra Pro

**La prima consegna riguarda il canale Annaly.** Fra il 3 settembre e il 28 novembre 2026, su 207 istruzioni distinte sull’oro, la simulazione base chiude a 9.189,34 USD su 10.000 iniziali. Il rapporto include la verifica dei riepiloghi VIP, le motivazioni dei verdetti sui prezzi e quattro ipotesi autonome. [Annaly, registro e verifiche](../TELEGRAM-ANNALY-01/README.md)

## Risultati della ricerca multiasset

Nella finestra comune 2023–2025 sono stati eseguiti quattro lotti da dodici proposte miste, poi quattro varianti. Tutte le proposte hanno saldi annuali, TWR annualizzato, XIRR, esposizione e drawdown. Con apporti di 500 USD al mese cinque delle 48 iniziali superano sul saldo entrambi i benchmark, tre li superano anche senza apporti. **Nessuna delle 52 soddisfa contemporaneamente la superiorità ogni anno e un drawdown entro il 35%.** L’esito resta esplorativo sui dati storici già esaminati. [Dashboard interattiva da scaricare e aprire](dashboard.html) · [Tabelle con apporti](core/confronti-500.md) · [Tabelle senza apporti](core/confronti-0.md)

| Prova eseguita | Risposta e materiali |
|---|---|
| Nuove famiglie e controlli | 32 configurazioni singole, 16 portafogli a capitale condiviso, 4 variazioni dopo i lotti. Fonti e adattamenti sono indicati per proposta. [Esiti e preregistrazione](core/README.md) |
| Allocazione del rischio | Ripetute le stesse entrate con esposizione intera, limite al 65% o target di volatilità. Con 500 USD la regola ETH immediata passa da 40,26% a 27,74% e 9,54% di drawdown, con eccessi sul PAC ETH rispettivamente di +10.693, −272 e −14.711 USD. [Controlli appaiati](core/README.md) |
| Dipendenza dai versamenti | Ricalcolate inoltre le 118 regole MULTI-01 con 0/500 al mese, sviluppo, validazione e storia completa. 2.124 conti del profilo originale da 500 USD riconciliati. [Risultati storici con nuovi flussi](core/legacy-flows/) |
| Replicazione su exchange | Kraken ETH/USD, due strategie congelate e 264 confronti. Le tabelle distinguono i segnali Coin Metrics eseguiti su Kraken dai segnali ricalcolati su Kraken. La EMA immediata supera entrambi i PAC sul saldo con entrambi i flussi e drawdown di circa 40%. La conferma a tre giorni supera ETH soltanto con versamenti. [Replica e limiti di esecuzione](exchange/README.md) · [Anni singoli](exchange/annualita.md) |
| Storia estesa | Finestre distinte includono SPY dal 1995 e QQQ dal 2001 per conti nativi e confronti simultanei con VT dal 2010. Le strategie crypto usano il proprio calendario. [Finestre e risultati per lotto](core/batches/) |
| Lavoro della ricorrenza Codex | Il primo turno autonomo ha scelto l’effetto inizio mese su QQQ, l’ha confrontato con placebo, PAC QQQ e PAC VT e ha archiviato l’ipotesi. Riprodotti tutti i 16 conti. [Proposta, ricevuta e replica](automazione/README.md) |

Fra i portafogli condivisi, la rotazione VT/Xetra-Gold chiude a 54.072,73 USD nel triennio con apporti, 6.482,57 sopra il paniere passivo equivalente e 13.459,21 sopra il PAC globale. Il massimo drawdown è 14,01%. Anche la combinazione con filtro di trend batte i due PAC, con 51.381,91 USD nello stesso scenario. Una replica con aritmetica decimale ha riconciliato 128 valori delle due regole, dei benchmark e di entrambi gli scenari di costo e flusso. Entrambe le regole superano i confronti annui nel 2024 e 2025. [Strategie con e senza versamenti](core/README.md) · [Replica indipendente](core/verifica-rotazioni.json)

## Coda e prossime verifiche

Il timer locale `quant-monitor-multiasset.timer` segue la ricerca già avviata e il protocollo prospettico delle 63 sedute. Al controllo del 28 novembre il registro contiene zero osservazioni successive al congelamento e 63 sedute restanti. [Stato del protocollo](../MULTI-01/forward-research/status.json) L’ordine dei quattro lotti e le quattro trasformazioni trimestrali sono documentati nel registro del turno interattivo. Due trasformazioni su VT/BTC/ETH, rotazione e ritorno alla media, meritano un controllo dei costi di ribilanciamento su prezzi indipendenti secondo il criterio di sviluppo. Entrambe falliscono il confronto con i due PAC nel 2023–2025. La replica indipendente di queste due varianti è proposta e deve ancora essere eseguita. [Decisioni dopo ogni lotto](core/reviews/) · [Monitor avviato nel checkpoint precedente](../MULTI-01/monitor/selection.json)

La ricorrenza dedicata **Ricerca autonoma MULTI-02** è attiva sul progetto locale ogni giorno alle 16:57 nominali, ora di Roma. Il primo avvio è stato verificato nel registro cron del prodotto e riprodotto sul Debian. La prossima domanda verrà scelta al nuovo turno e ogni esito conserverà la propria preregistrazione. [Ricevuta e verificatore](automazione/ricevuta.json)
