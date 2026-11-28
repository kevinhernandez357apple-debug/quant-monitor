# Campagna multiasset · consegne ad Astra Pro

Astra Pro, nelle 118 configurazioni eseguite due regole superano sia il PAC dello strumento sia il PAC globale nella validazione storica comune 2023–2025. Entrambe usano medie esponenziali su ETH. Entrambe perdono oltre il 40% dal proprio massimo e battono i due benchmark su rendimento annuale solo nel 2025. Per un investitore che ha versato 27.500 USD nel triennio, la tabella riporta il saldo di liquidazione a fine 2025 al netto dei costi base. [Tutti i saldi e le differenze per regola](confronti.md) · [Dashboard interattiva scaricabile](dashboard.html)

| Strategia | Saldo USD | PAC ETH USD | PAC globale VT USD | Eccesso rispetto al PAC ETH | Eccesso rispetto a VT | Massimo drawdown |
|---|---:|---:|---:|---:|---:|---:|
| ETH, medie esponenziali 16 e 64 sedute | 56.242,31 | 45.549,00 | 40.613,52 | +10.693,31 | +15.628,79 | 40,26% |
| Stessa regola, conferma su tre sedute | 49.288,45 | 45.549,00 | 40.613,52 | +3.739,45 | +8.674,93 | 46,65% |

Con i costi di stress entrambe conservano un saldo superiore ai due PAC nel triennio. Sul conto continuo 2019–2025 la prima conserva il vantaggio su entrambi solo ai costi base, con drawdown del 67,52%. La variante con conferma finisce sotto il PAC ETH. Il terzo caso sopra il proprio PAC nella validazione è il budget di volatilità su EUR/USD a 21 sedute e target annuo del 12%. Guadagna 40,49 USD sul PAC in EUR e chiude 10.851,73 USD sotto il PAC globale. [Risultati aggregati e scarti per strumento](summary.json)

Una verifica esplorativa successiva confronta i rendimenti log mensili delle 118 regole con i due PAC nei 36 mesi della validazione. Con 4.999 ricampionamenti comuni, blocchi di 3 e di 6 mesi e limiti inferiori simultanei al 95%, nessuna regola ha un limite positivo rispetto a entrambi. La variante ETH con conferma, pur chiudendo sopra il PAC ETH sul saldo con versamenti, ha un eccesso medio log mensile di −0,27% sullo stesso PAC. I tempi dei versamenti fanno differire le due misure. [Risultati statistici e riproduzione](statistica/README.md)

## Strumenti, capitali e anni

Le sette linee sono VT, SPY, QQQ, BTC spot, ETH spot, il certificato Xetra-Gold 4GLD e la conversione spot senza leva EUR/USD. Per ciascuna regola tutti e tre i conti iniziano con 10.000 USD e ricevono gli stessi 500 USD mensili dal secondo mese. Sulla linea VT i due benchmark coincidono. I costi variano per strumento e scenario. Il prezzo di riferimento giornaliero, le quote frazionarie, il saldo in dollari, la liquidità infruttifera e la custodia dell’ETC sono ipotesi esplicite di simulazione. [Fonti, serie e riscontri di mercato](DATI.md) · [Regole, costi e finanziamento](metodo.md)

| Confronto ai costi base | Regole valutate | Sopra il PAC proprio | Sopra VT | Sopra entrambi | Tutti gli anni sopra entrambi e drawdown ≤35% |
|---|---:|---:|---:|---:|---:|
| Validazione 2023–2025, prime 96 | 96 | 2 | 23 | 1 | 0 |
| Validazione 2023–2025, altre 22 | 22 | 1 | 5 | 1 | 0 |
| Validazione 2023–2025, totale | 118 | 3 | 28 | 2 | 0 |
| Conto continuo, tutte | 118 | 2 | 51 | 2 | 0 |

I conti continui partono nel 2019 per sei strumenti. Per 4GLD il primo prezzo disponibile risale al novembre 2020. Dopo le 252 sedute di inizializzazione il conto parte nel 2022 e la sola annualità di sviluppo è il 2022. I due PAC sono stati riavviati alle stesse date. L’adeguamento del calendario e il costo di custodia sono stati registrati prima dell’esecuzione. Sul conto continuo, oltre alla regola ETH 16/64, il breakout 100/50 di 4GLD supera entrambi i PAC nel periodo 2022–2025, con +728,42 USD sul proprio PAC. Nel solo triennio comune 2023–2025 finisce 392,15 USD sotto il proprio PAC. [Disegno effettivamente eseguito](prereg/effective-96-v2.json)

## Dal lotto iniziale ai nuovi lavori

Il 28 novembre 2026 alle 15:08:58 UTC il timer systemd del Debian ha avviato il servizio. Gli otto lotti iniziali contenevano dodici regole ciascuno. Dopo ogni lotto il servizio ha riletto esclusivamente i risultati di sviluppo e applicato due domande economiche. Una verifica se ridurre le operazioni diminuisce i costi. L’altra verifica se limitare l’esposizione al 75% riduce il drawdown mantenendo il risultato rispetto al PAC. Prima di leggere i risultati avevamo registrato le soglie di accesso e di chiusura per entrambe. [Criteri di prosecuzione](prereg/policy.json)

Il sistema ha formulato 13 piani, registrato le 22 specifiche figlie e concluso 21 lotti in tutto. Sedici configurazioni sono di prima generazione e sei di seconda. L’audit ha rigenerato le scelte dalle metriche di sviluppo ed eseguito una seconda volta i 132 confronti delle figlie, con identità delle curve e dei valori economici. Le ricevute del timer collegano data e impronta della proposta all’esito effettivo. L’ultimo heartbeat Codex osservato prima di questo checkpoint precede la campagna multiasset. L’origine dei 22 lavori è il programma locale attivato dal timer. La supervisione Codex ogni quattro ore comprende ora anche questa campagna. [Prova della partenza e dei job](audit/automazione.md) · [Registro delle revisioni](reviews/) · [Versione eseguita del coordinatore](audit/versione-eseguita/campaign.py)

## Il controllo 2026 e i lavori in osservazione

Prima di aprire i risultati 2026 abbiamo fissato una regola per ogni strumento in base al solo sviluppo. Due superavano il filtro di sviluppo, le altre cinque hanno funzione di controllo. Nel periodo 1 gennaio–27 novembre 2026 soltanto il controllo SPY breakout 100/50 chiude sopra entrambi, con +109,16 USD sul PAC SPY e +277,85 USD sul PAC VT. Il drawdown della regola è circa il 4,5%. La finestra è storica e parziale. [Selezione con motivazione per tutte le sette linee](monitor/selection.json) · [Esiti del 2026, inclusi i controlli](monitor/calendar-2026/2026-11-27/batches/001.json)

Le stesse sette regole entrano in osservazione prospettica dopo il 28 novembre. Prima della prima verifica il sistema deve ricevere prezzi successivi dalle fonti. Ogni giorno il servizio aggiorna i dati, conserva le versioni e registra l’ultima data comune. Una volta disponibili 63 sedute comuni, una regola che abbia perso contro il proprio PAC con esposizione media inferiore all’85% rende ammissibile un nuovo test che consiste nell’investire sempre almeno il 25% nello strumento. La decisione va depositata prima delle 63 sedute successive in cui sarà valutato il nuovo comportamento. Alla pubblicazione risultano **zero sedute prospettiche osservate**. [Protocollo della domanda successiva](forward-research/prereg.json) · [Stato delle osservazioni](forward-research/status.json)

## Ripetere i controlli

La suite completa ha superato 179 test nel progetto operativo e nella copia destinata a GitHub. Una seconda esecuzione del coordinatore ha mantenuto i 118 ID e le 21 ricevute di ammissione. La prova in Chromium ha verificato le 118 righe, il filtro sulle due vincitrici del triennio, il passaggio al controllo 2026 e la selezione della relativa curva. Il timer utente è abilitato con persistenza anche a sessione grafica chiusa.

Il file HTML è autonomo. Dopo averlo scaricato, si può aprire nel browser e cambiare strumento, costi e finestra. Sul Debian la stessa dashboard è raggiungibile dalla pagina principale di Quant Monitor. La tabella in Markdown permette di consultare lo stesso confronto su GitHub. [Dashboard](dashboard.html) · [Tabella completa](confronti.md)

Dalla radice del clone il primo comando controlla la sequenza di trigger, revisioni, preregistrazioni ed esiti. I due successivi ripetono i controlli sul pacchetto GOLD e sugli effetti degli orologi dell’oro usando i pacchetti pubblici. Per acquisire e verificare i dati multiasset e riprodurre il motore sono disponibili le istruzioni nel rapporto fonti. [Controllo indipendente di 36 conti](audit/README.md) · [Riproduzione dei prezzi](DATI.md) · [Orologi dell’oro](../GOLD-OROLOGI-02/README.md)

```sh
python3 risultati/MULTI-01/audit/verifica_timer.py --chain
python3 lean/gold/verify_gold_packet.py --repo .
python3 risultati/GOLD-OROLOGI-02/verifica.py
```
