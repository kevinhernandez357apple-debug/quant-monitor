# Provenienza dei lavori multiasset

Il primo avvio osservato del timer **ha formulato e valutato 22 configurazioni oltre le 96 preregistrate**. In 21 lotti il servizio ha completato 118 configurazioni uniche. Le 22 nuove comprendono 16 figlie dirette e 6 di seconda generazione, distribuite su 13 nuovi piani. La numerazione deriva dal lotto del genitore. I rami senza candidati si chiudono e lasciano alcuni numeri non assegnati. Il conteggio distingue le sette regole valutate separatamente nel controllo del 2026.

## Prova del trigger

Il turno interattivo ha predisposto le 96 configurazioni iniziali, la politica di scelta e l’unità utente systemd. L’attivazione del timer è stata osservata alle **15:08:52,868679 UTC** del 28 novembre 2026. La prima scadenza relativa di `OnActiveSec=5s` è scattata alle **15:08:58,208940 UTC**. Systemd ha avviato il processo del servizio alle **15:08:58,209464 UTC**, 524 microsecondi dopo. Il journal collega l’avvio, i digest stampati dal motore, il riepilogo e l’uscita con codice 0 all’invocazione `65e6851d18ad413b866a3b9a6a9dd741`. La scadenza giornaliera prevista alla lettura era il 28 novembre alle 19:40 UTC. La prova riguarda il trigger di prima attivazione. [Estratti systemd e journal in UTC](timer.json) · [Configurazione del timer](../../../ops/quant-monitor-multiasset.timer)

In questo ciclo systemd ha attivato il servizio Python. La politica ha costruito automaticamente le figlie partendo dalle metriche di sviluppo di ogni genitore e da due domande preregistrate su attriti e drawdown. Un’esecuzione autonoma del heartbeat Codex dedicato a GOLD richiede la distinta prova di provenienza del progetto oro.

## Dal primo esito alla prima coppia di figlie

| Passaggio | Ora UTC |
|---|---|
| Conclusione registrata del lotto 1 | 15:08:58,922859 |
| Revisione del turnover e del rischio dei genitori | 15:08:58,925698 |
| Preregistrazione della coppia per il lotto 9 | 15:08:58,927383 |
| Conclusione registrata del lotto 9 | 15:09:06,002657 |

La revisione del lotto 1 ha prodotto **M09-turnover-BTC-sma-1** e **M09-risk-ETH-sma-2**. Il digest del risultato del genitore entra nella revisione, quello della revisione entra nel piano, quello del piano nell’ammissione e nell’esito. La ricevuta di completamento del lotto 9 richiama sia il file risultato sia la ricevuta di ammissione. La catena comprende tutte le 13 derivazioni verificate. [Piano 9](../prereg/after-001.json) · [Revisione del lotto 1](../reviews/001.json) · [Ricevuta del lotto 9](../receipts/009-completed.json) · [Tutti i passaggi con ID, orari e digest](catena.json)

## Come ripetere i controlli

Dalla radice del repository, il primo comando usa solo la libreria standard. Rigenera scelte, priorità, modifiche di parametri e filtri di prosecuzione dai risultati di sviluppo delle due tariffe. Controlla gli ID, i digest, la sequenza UTC, gli eccessi contro i due PAC in tutte le finestre e i risultati registrati dal journal. Il secondo comando verifica anche il contenuto identico della tabella pubblicata.

```sh
python3 risultati/MULTI-01/audit/verifica_timer.py
python3 risultati/MULTI-01/audit/verifica_timer.py --chain | cmp - risultati/MULTI-01/audit/catena.json
```

Un replay in una directory temporanea ha riprodotto **tutte le 22 figlie** dal clone sui dati congelati. Per entrambe le tariffe e tutte le finestre coincidono esattamente saldi, costi, curve mensili e confronti con entrambi i PAC. I 13 record nella replica permettono di confrontare l’impronta dell’insieme dei risultati economici di ogni lotto al netto dei timestamp di esecuzione. Le due prove negative hanno rifiutato l’attribuzione di un evento a una diversa invocazione e una preregistrazione retrodadata con digest ricalcolato. Il journal e l’orologio sono quelli della macchina locale. [Impronte delle 22 repliche](replica-figlie.json)
