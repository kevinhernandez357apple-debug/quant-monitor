# TradeX · Durata, capitale condiviso e rischio durante le operazioni

Astra Pro, con due correzioni verificate nella lettura delle istruzioni, 707 segnali e quattro ore per entrare più 24 ore di detenzione, il conto condiviso da **5.000 USD chiude a 3.315,36 USD**. Il drawdown durante le posizioni è **38,05%**. Sono state chiuse 609 operazioni, di cui 412 positive. Alla fine rimane una posizione a −12,32 USD su una cassa di 3.327,67 USD. [Conti corretti](parser-corretto/e4h24-managed.json) · [Origine delle differenze](parser-corretto/effetti.json)

[Dashboard interattiva dei 15 scenari](dashboard.html) · [Audit tra i due motori e ambiguità residue](indipendente.md)

Sul campione corretto, il conto condiviso da 5.000 USD aveva 12 chiusure imposte dalle quattro ore, per un netto di −34,22 USD su quei ticket. Con quattro ore per entrare e 24 ore per detenere la posizione, 36 delle 608 chiusure presenti in entrambi gli scenari cambiano importo e cinque cambiano segno. Anche le ammissioni e la valorizzazione finale cambiano. L’effetto totale sul conto è −47,92 USD. [Attribuzione sul campione corretto](parser-corretto/expiry-attribution.json)

### Risultato per sala dopo il controllo degli originali

| Capitale iniziale USD | 4h complessive, gestito | 4h per entrare più 24h dal fill, TP1 statico | Stesso orologio, gestito | Drawdown del gestito |
|---|---:|---:|---:|---:|
| TITAN · 1.000 | 893,82 | 899,37 | 886,36 | 13,02% |
| AURUM · 1.000 | 1.000,00 | 1.000,00 | 1.000,00 | 0,00% |
| SNIPER · 1.000 | 1.010,09 | 1.010,09 | 1.010,09 | 0,95% |
| APEX · 1.000 | 955,90 | 963,01 | 955,90 | 5,07% |
| NINJA · 1.000 | 840,29 | 837,74 | 839,24 | 20,25% |
| In comune · 1.000 | 748,75 | 755,94 | 747,53 | 28,65% |
| In comune · 5.000 | 3.363,28 | 3.340,96 | 3.315,36 | 38,05% |

Sul conto corretto da 5.000 USD, mantenendo la gestione a 4h/24h e variando una sola ipotesi, il patrimonio finale è 3.510,24 USD ignorando gli allargamenti dello stop (drawdown 35,03%), 3.306,39 USD applicando la leva massima pubblicizzata a oro e Forex (38,22%) e 3.318,01 USD con costo di finanziamento zero (38,00%). La media delle 412 operazioni positive è +11,36 USD e quella delle 197 negative è −32,24 USD. Il profit factor è 0,737. [Stop](parser-corretto/e4h24-no_widen.json) · [Margine](parser-corretto/e4h24-cap500.json) · [Finanziamento](parser-corretto/e4h24-swap_zero.json)

**Correzione di bug.** Il parser troncava una zona NINJA spezzata dopo il trattino e tralasciava un ordine APEX in cui la sigla dello stop era adiacente alle cifre. Con le durate separate i due interventi portano il conto comune da 3.242,10 a 3.315,36 USD. L’effetto comprende le variazioni delle quantità ammesse sui segnali successivi. Dei cinque conti separati cambiano i risultati APEX e NINJA. Nel portafoglio corretto da 5.000 USD ignorare soltanto gli allargamenti dello stop porta il saldo a 3.510,24 USD. Gli esiti dei due parser e la verifica diretta sul testo sono conservati separatamente. [Contabilità indipendente dei 105 conti corretti](parser-corretto/indipendente-confronto.json) · [Verifica diretta dei segnali](parser-corretto/indipendente-messaggi.json) · [Stop invariato quando l’aggiornamento allargherebbe il rischio](parser-corretto/e4h24-no_widen.json)

I paragrafi seguenti quantificano l’effetto isolato dei tempi, dei costi e del rischio **sugli stessi 706 ticket del checkpoint 02**, con il relativo parser congelato. [Protocollo iniziale](protocollo.json) · [Conti prima delle due correzioni](e4h24-managed.json) · [Controllo indipendente sui 105 conti a pari campione](indipendente-confronto.json)

## Regola delle quattro ore

Ho esaminato nello storico 4.363 messaggi e i richiami a orari, durata, validità, fine seduta e mantenimento overnight. La ricerca lessicale estesa ha individuato 128 messaggi per lettura mirata. APEX descrive livelli del grafico a quattro ore, una condizione sulla chiusura di una candela e una seduta di mercato. NINJA comprende commenti sulla validità di rientri e una possibilità overnight. SNIPER riferisce anche una posizione mantenuta nel fine settimana. In nessuna delle cinque sale ho trovato un’istruzione generale che imponga di chiudere dopo quattro ore. La rassegna precedente comprendeva le 36 foto visibili e i cinque post fissati. Le chiamate vocali e il testo precedente a edit già avvenuti possono contenere informazioni ulteriori. [Copertura per sala](scope.json) · [Immagini e fonti già controllate](../TRADEX-02/fonti.json)

Il confronto conserva gli stessi 706 ticket, la prima versione numerica documentabile, l’ingresso in zona e il medesimo feed bid/ask Exness. Le durate e i criteri di ammissione sono stati fissati prima del ricalcolo. In tutti i casi un preavviso NOW senza stop attende che esistano livelli sufficienti per dimensionare la posizione. I due bracci adottano TP1 come primo e unico obiettivo di liquidazione del residuo. Il secondo applica anche gli aggiornamenti attribuibili, le modifiche dello stop e le parziali. La quantità di una parziale non precisata è modellata al 50% del residuo e arrotondata per difetto. Le istruzioni discrezionali e quelle che riguardano soltanto gli strati migliori hanno copertura parziale. Le risposte con collegamento nativo restano ammesse anche dopo quattro ore. Una sola istruzione collegata, su TITAN, supera le quattro ore senza generare un movimento ulteriore. Per i messaggi privi di collegamento è stata conservata la precedente regola di attribuzione a un solo candidato nelle quattro ore. Restano 76 post con istruzioni riconosciute privi di un ticket attribuibile, di cui 38 su SNIPER. La cronologia privata identifica il messaggio iniziale, gli aggiornamenti e le dichiarazioni, con gli eventi di prezzo e i movimenti del conto. I confronti a due ingressi e il raggruppamento dei possibili reinvii rimangono disponibili al checkpoint precedente. [Preregistrazione](protocollo.json) · [Ingressi a strati](../TRADEX-02/strati.json) · [Ripetizioni](../TRADEX-02/ripetizioni.json)

| Conto | Vecchie 4h complessive, gestito | 4h per entrare e 24h dal fill, TP1 statico | Stesso orologio, gestito | Entrate / chiuse / positive, gestito | Drawdown durante le posizioni |
|---|---:|---:|---:|---:|---:|
| TITAN · 1.000 USD | 893,82 | 899,37 | 886,36 | 22 / 22 / 3 | 13,02% |
| AURUM · 1.000 USD | 1.000,00 | 1.000,00 | 1.000,00 | 0 / 0 / 0 | 0,00% |
| SNIPER · 1.000 USD | 1.010,09 | 1.010,09 | 1.010,09 | 2 / 2 / 2 | 0,95% |
| APEX · 1.000 USD | 947,65 | 957,41 | 947,65 | 47 / 47 / 28 | 5,89% |
| NINJA · 1.000 USD | 845,80 | 840,53 | 844,76 | 329 / 328 / 222 | 18,88% |
| Tutte · 1.000 USD totali | 748,04 | 755,53 | 749,90 | 331 / 331 / 207 | 27,97% |
| Tutte · 5.000 USD totali | 3.283,28 | 3.291,20 | 3.242,10 | 608 / 607 / 409 | 38,50% |

Con la vecchia regola, nei singoli conti gestiti da 1.000 USD TITAN ha nove uscite a tempo per −13,24 USD netti sui relativi ticket, NINJA ne ha una per −2,03 USD. Le altre sale ne hanno zero. Nei conti comuni a 1.000 e 5.000 USD si contano rispettivamente nove e dodici uscite a tempo. Sui dodici ticket del conto più grande il netto è −32,71 USD. Cambiando orologio, il conto intero perde altri 41,18 USD, comprendendo le operazioni ammesse successivamente, le quantità e la posizione ancora aperta. Su TITAN cinque operazioni comuni cambiano segno. Con 24 ore dal fill, togliere del tutto la scadenza della posizione lascia gli stessi sette saldi in questo campione. Quattro chiusure TITAN rimangono uscite convenzionali sulla prima quotazione dopo una lacuna. [Tutti i confronti sugli stessi ticket](expiry-attribution.json) · [4h complessive](legacy4-managed.json) · [4h di detenzione](e4h4-managed.json) · [1h di attesa](e1h24-managed.json) · [24h di attesa](e24h24-managed.json) · [Nessun timer dopo il fill](e4h_open-managed.json)

Il vuoto di quotazioni che interrompeva quattro posizioni TITAN durava da 61 a 120 secondi. Ho conservato l’ammissione originaria e ripetuto solo i percorsi Forex già aperti, tollerando tre minuti senza una nuova quotazione. Un percorso raggiunge TP1, due finiscono in stop e uno resta incerto per un’interruzione successiva. Il conto TITAN passa da 886,36 a 881,31 USD. Il conto comune da 5.000 USD passa da 3.242,10 a 3.236,53 USD. Durante un intervallo senza quote il broker potrebbe avere eseguito ordini a prezzi diversi. [Regola congelata](gap-protocollo.json) · [Esiti, inclusi i casi incerti](fx-gap.json)

## Capitale condiviso e allargamento degli stop

Con 5.000 USD il portafoglio gestito sostiene fino a quattro posizioni contemporanee e fino a tre sale attive insieme. In alcune fasi tutte e quattro le posizioni aperte sono sull’oro. Su 185,38 ore con posizioni aperte, per 32,42 ore sono attive più sale e per 8,07 ore ci sono posizioni opposte sullo stesso strumento. Il margine di ricerca considera il valore lordo di ciascuna gamba. Il drawdown ai soli eventi del conto è 38,29%. Misurato su oltre due milioni di istanti quotati a risoluzione del millisecondo durante le posizioni arriva a 38,50%. L’equity usa bid per i long e ask per gli short. Tick distinti con lo stesso timestamp sono marcati insieme. Nei gap resta indeterminato l’andamento intra-gap. [Rischio, sovrapposizioni e perdite per causa](e4h24-managed.json)

Sul medesimo conto sono applicati 20 allargamenti di stop su 20 posizioni. L’aumento massimo di distanza, valorizzato sulla quantità residua, è di 56 USD per evento. Il rischio complessivo misurato al nuovo stop raggiunge il 3,002% dell’equity. Il limite del 3% all’ammissione può essere superato dopo l’ingresso. Il controfattuale che ignora solo le modifiche peggiorative chiude a 3.425,46 USD, ossia +183,37 USD rispetto al gestito, inclusi i successivi cambi di quantità e di ammissione. Sul conto da 1.000 USD gli allargamenti sono 12 e la differenza è +14,31 USD. Nel conto gestito da 5.000 USD la vincita media è 11,13 USD, la perdita media 31,81 USD e le tre maggiori perdite ammontano a 271,94 USD. Per NINJA separata si osservano 305 tocchi di TP1 sul totale dei percorsi potenziali, ma soltanto 222 chiusure finanziate positive. [Singolo cambiamento congelato](stop-protocollo.json) · [Risultati senza allargamenti](e4h24-no_widen.json)

## Contratto e finanziamento

Bullwaves presenta lo Standard STP con zero commissioni separate, minimo pubblicizzato 0,01 lotti, stop-out del 50% e leva fino a 1:500. La pagina dei metalli riporta lo stesso massimale. Il broker usa come esempio un lotto EUR/USD di 100.000 unità e indica che il margine dipende dal simbolo e dalla modalità di calcolo. Un movimento EUR/USD di 0,0001 equivale a 0,10 USD su 1.000 EUR. Nel modello oro un dollaro per oncia su un’oncia vale un dollaro. Restano da verificare il moltiplicatore, il tick e il passo per ciascun simbolo MT5 dello specifico conto, soprattutto oro e BTC, la leva assegnata, la copertura delle posizioni opposte e gli swap giornalieri effettivi. [Standard STP](https://bullwaves.com/helpcenter/what-is-a-standard-stp-account) · [Condizioni di conto](https://bullwaves.com/) · [Metalli](https://bullwaves.com/markets/metals) · [Margine per strumenti](https://bullwaves.com/ar/helpcenter/how-to-calculate-margin-requirements)

I conti principali mantengono il margine del 5%, il finanziamento stimato dell’8% annuo, il passo di un’oncia, 1.000 unità Forex o 0,01 BTC. A parità di tutto il resto, applicando 1:500 a Forex e oro e lasciando BTC a 1:20, il conto comune da 5.000 chiude a 3.244,90 USD. Portando soltanto il finanziamento a zero, chiude a 3.252,69 USD. Un NAV diverso modifica i lotti ammissibili. Nel caso gestito ordinario il minimo osservato di equity/margine sul conto comune da 5.000 è 100,67%, sopra il 50% STP. Queste sensibilità descrivono assunzioni di conto. La serie di esecuzioni reali Bullwaves resta sconosciuta. [Disegno](contratti-protocollo.json) · [Sensibilità della leva](e4h24-cap500.json) · [Sensibilità degli swap](e4h24-swap_zero.json)

## Ricezione e conto dell’utilizzatore

La raccolta conserva localmente nuove pubblicazioni, versioni con edit, orario locale di arrivo e contatore Telegram dove disponibile. Prima dell’aggiunta della telemetria di recupero, una rilettura senza nuovi contenuti lasciava il registro invariato. Il servizio ora registra anche inizio, fine, esito e numero di post verificati per sala a ogni passaggio. Dopo un riavvio controllato, la prima rilettura è riuscita in tutte le sale, verificando 456 post. Alle verifiche del 29 novembre zero nuove consegne o modifiche successive alla prima acquisizione e zero nuovi segnali prospettici completi. Restano possibili edit intermedi persi durante una disconnessione e post fuori dagli ultimi 100 per sala. I tempi dello storico sono quelli della prima versione documentabile. Il ritardo individuale del follower storico resta ignoto. [Stato osservato del servizio e del timer](receiver.json)

Per il +50% riferito mancano un estratto conto autorizzato e il periodo di confronto. Nei documenti forniti e nei file di esportazione individuabili nelle cartelle locali pertinenti non è emerso un rendiconto attribuibile all’amico. La riconciliazione è aperta. I due saldi iniziale/finale, flussi esterni, posizione iniziale e finale, eseguiti con fuso e quantità, entrate parziali, chiusure, commissioni e swap servono a ricostruire il rendimento netto. Le differenze per selezione dei segnali, esecuzione, volumi, gestione, costi e prezzo di valorizzazione restano sconosciute. [Schema di riconciliazione](follower.json)

## Riproduzione

Dal checkout pubblico, con le fonti private autorizzate del checkpoint 02 disponibili sul Debian, eseguire i moduli nell’ordine seguente. La cartella riservata conserva le traiettorie prima del dimensionamento, i registri del conto e le fonti per singolo ticket. Nei JSON pubblici sono presenti le impronte. I movimenti di cassa, i drawdown e le conversioni sono stati verificati anche con una seconda contabilità che rilegge quotazioni grezze e determina in proprio la quantità finanziabile. [Percorsi](../../lean/tradex03/paths.py) · [Portafogli](../../lean/tradex03/accounts.py) · [Verifica indipendente](indipendente-confronto.json)

```sh
python -m lean.tradex03.paths
python -m lean.tradex03.accounts
python -m lean.tradex03.evidence
python -m lean.tradex03.fx_gap
python -m lean.tradex03.dashboard
python -m unittest discover -s tests -p 'test_tradex*.py'
```
