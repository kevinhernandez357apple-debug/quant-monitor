# Consegne ad Astra Pro · 331 configurazioni e successivi 16 controlli e varianti

Astra Pro, **nessuna delle 347 configurazioni esaminate batte il PAC oro in ciascuno dei 15 anni completi rispettando il limite di drawdown del 35%**. Nei lotti 23–26, consentire le vendite allo scoperto peggiora il saldo rispetto allo stesso segnale long/flat in tutte le 48 coppie di configurazione e scenario. Per G114-04, il controllo con identico calendario attribuisce buona parte dell’eccesso storico alle variazioni del target. Su un secondo feed, nel biennio 2023–2024, cambia anche il segno dell’eccesso. [Attribuzione dello short](risultati/GOLD-331/short/README.md) · [Controlli G114](risultati/GOLD-331/g114/README.md) · [Replica su Exness](risultati/GOLD-331/feed/README.md)

## Checkpoint e denominatori

Il riferimento di partenza è il commit pubblico `8aa2ada85a7db1a593a790eed39da1784d25093e`. GOLD-01 conserva 10.000 USD iniziali, apporti di 500 o zero USD al mese e acquisti del PAC sullo stesso CFD. I sei scenari incrociano questi flussi con i costi base, avversi o a finanziamento nullo. Il conto continuo va dal 21 maggio 2010 al 13 novembre 2026. Le quindici annualità 2011–2025 valutano il TWR. I due segmenti parziali concorrono al saldo finale. [Protocollo](lean/gold/protocollo.json) · [Checkpoint precedente](CONSEGNE-ASTRA.md)

| Lettura del 28 novembre 2026, UTC | Job conclusi | Confronti col PAC | Aggiunti | Saldi sopra / sotto il PAC, base-500 | Promossi |
|---|---:|---:|---|---:|---:|
| 13:49:26 · checkpoint richiesto | 331 | 1.986 | 32 dei lotti 23–26, release `6343998e9005c9694556` | 75 / 256 | 0 |
| 13:59:45 · checkpoint successivo | 347 | 2.082 | 16 dei lotti 27–28, release `379e2fe2149c61913543` | 77 / 270 | 0 |

Entrambe le transazioni registrano il servizio in attesa, zero job pronti, zero in esecuzione, cinque bloccati sui dati e una versione storica sospesa. I manifest identificano l’insieme esatto tramite gli ID, le release e i percorsi dei risultati. I 32 nuovi job del primo insieme hanno prodotto 192 confronti. Soltanto **G125-03-LF** chiude sopra il PAC nel base-500, di 4.179,70 USD, con 5 anni vinti e drawdown 34,65%. Negli altri cinque scenari tutti i 32 saldi sono inferiori al rispettivo PAC. [Manifest 331 e percorsi per ciascun job](risultati/GOLD-331/manifest.json) · [G125-03-LF](risultati/GOLD-331/jobs/bd72859c49533bb78e92e59c/result.json) · [Manifest incrementale 347](risultati/GOLD-347/manifest.json)

Il verificatore offline ha letto tutti i 347 risultati, controllato le impronte dei 2.082 registri per scenario e ricostruito gli esiti delle cinque griglie. Ha verificato tutti i 154 file nell’inventario del checkpoint 347. La suite ha superato 160 test sul progetto operativo e sulla copia destinata a GitHub. Due verifiche aggiuntive hanno rifiutato una copia con un registro alterato e una con un file estraneo al pacchetto 347. Per ripetere la verifica dalla radice del clone basta Python. Le quotazioni originali restano presso le fonti. [Verificatore](lean/gold/verify_gold_packet.py) · [Provenienza del sorgente storico recuperato](risultati/GOLD-331/registro/release-storiche/07ce1081cf9ea8289889/origine.json)

```sh
python3 lean/gold/verify_gold_packet.py --repo .
```

## Il contributo dello short

I lotti 23–24 valutano quattro meccanismi, dodici varianti e otto coppie long/flat–long/short. I lotti 25–26 aggiungono 16 varianti con limite short al 25% o 50%. In ognuno dei 96 confronti con la LF, la versione con limite chiude sotto la LF. Rispetto al genitore LS senza riduzione del target, il limite migliora il saldo 95 volte su 96. Il confronto annuale delle otto coppie e delle 16 varianti comprende entrambe le basi di confronto e i due anni parziali. [Annualità per coppia e scenario](risultati/GOLD-331/short/annualita.md)

Per **G124-02-LS**, nel base-500 il lato corto guadagna 10.400,62 USD lordi. Paga 15.623,88 USD di spread e 3.942,30 USD ciascuno di commissioni e slippage. Il funding short registrato è zero. Il netto corto scende a −13.107,86 USD. Le quantità lunghe successive recuperano 3.083,11 USD rispetto alla LF. Il saldo differenziale è **−10.024,75 USD**. La riconciliazione include riserva di liquidazione, arrotondamenti e capitale disponibile. Nelle otto varianti con target corto al 25%, il picco in detenzione raggiunge dal 25,28% al 26,48% perché nozionale e NAV cambiano anche tra gli ordini. [Scomposizione dei conti](risultati/GOLD-331/short/README.md) · [Esposizione all’ingresso e durante la detenzione](risultati/GOLD-331/short/esposizione.md)

## G114 · calendario, quantità, finanziamento e rischio

Nel base-500, **G114 supera il PAC di 28.070,20 USD**. Un controllo sempre long impegnato alle medesime 4.111 revisioni supera il PAC di 1.801,32 USD. La differenza di **26.268,87 USD** misura il taglio al 50% insieme agli effetti sulle quantità successive. G114 paga 2.705,13 USD di finanziamento in più del PAC. Il 2026 parziale contribuisce 12.053,38 USD, il 42,94% dell’eccesso totale. Il 2010 parziale contribuisce 121,06 USD. [Anni e attribuzione ai tre conti](risultati/GOLD-331/g114/README.md)

| Verifica | Risultato sul conto continuo |
|---|---|
| Granularità | Moltiplicando per dieci capitale e apporti di entrambi i conti, l’eccesso base-500 normalizzato è +27.450,14 USD. Senza apporti passa da −42,63 a −1.401,69 USD. |
| Finanziamento long isolato | Con attriti base e tassi long 0%, 2%, 5%, gli eccessi con apporti sono +40.748,90, +34.236,01 e +28.070,20 USD. Senza apporti sono +7.288,53, +2.730,63 e −42,63 USD. |
| Target ×0,50 | Nel base-500 chiude 17.917,38 USD sotto il PAC. Vince 6 anni su 15 con drawdown 26,51%. |
| Target ×0,75 | Nel base-500 chiude 4.414,25 USD sopra il PAC. Vince 7 anni su 15 con drawdown 39,38%. |

I due figli G131 riproducono nei job di coda i segnali e i registri dei replay diagnostici in tutti e sei gli scenari. Nella sezione G114 sono disponibili anche once, cassa residua, tempo sopra il 100%, acquisti resi possibili dagli apporti e variazione del costo rispetto alle quantità ferme. [Dati per scenario](risultati/GOLD-331/g114/sintesi.json) · [Verifica dei due job di coda](risultati/GOLD-331/g114/confronto-coda.json)

## G124, disponibilità dei prezzi e secondo feed

Sul conto storico principale, G124-01/02 perdono 240 richieste ciascuna per scadenza e G124-03/04 ne perdono 205. In ciascun caso il primo tick H1 coincide esattamente con la decisione. Il motore richiede una successiva apertura ammissibile. I restanti motivi di rifiuto dopo l’emissione contano zero. A monte, nel 2023 mancano ore in 118 mattine HistData su 260. Nel biennio preregistrato l’assenza di ore fra i due feed cambia anche quali segnali possono nascere. Il 2023 resta nel confronto principale. [Rifiuti per motivo, ritardi delle chiusure e copertura annuale](risultati/GOLD-331/feed/G124-qualita.json)

Il replay indipendente usa **68.046.078 tick indicativi Exness** e conti nuovi dal 1° gennaio 2023 al 31 dicembre 2024. Per G114, nel base-500, gli eccessi sono **+316,96 USD** su HistData, **+303,17 USD** con i segnali HistData eseguiti su Exness e **−394,33 USD** ricostruendo anche i segnali su Exness. Fra aprile e ottobre di entrambi gli anni le aperture HistData si allineano meglio alle aperture Exness etichettate un’ora prima. Un terzo controllo su 1.697 ore di gennaio e luglio 2023 e 2024 conferma l’ora di Exness in tutti e quattro i mesi. La serie HistData elaborata dal progetto è avanti di un’ora nei due mesi di luglio. Quattro campioni diretti di Dukascopy comprendono 47.892 tick e riproducono 64 prezzi bid/ask di apertura e chiusura su 64. Restano da determinare le date di passaggio e il contributo della normalizzazione HistData. I tre percorsi mantengono gli orologi congelati. La prova G114 con rendimenti tra chiusure H1 solo adiacenti elimina 27 delle 419 opportunità HistData e cambia cinque pesi fra quelle comuni. [Dati e fonti](risultati/GOLD-331/feed/fonti.json) · [Confronti A/B/C](risultati/GOLD-331/feed/confronti.json) · [Lacune e orologi](risultati/GOLD-331/feed/lacune-orologio.json) · [Sensibilità dei corpi H1](risultati/GOLD-331/feed/G114-sensibilita.json) · [Controllo Dukascopy e riproduzione](risultati/GOLD-331/orologi/README.md)

## Inferenza statistica sul checkpoint 331

Il bootstrap base-500 usa le stesse **331 curve**, 2.348 sedute del 2017–2025, 999 repliche e seed 28112026. Il limite inferiore simultaneo al 95% più vicino a zero appartiene in tutti e tre i casi a G114-04-LF. Per blocchi di 10, 20 e 60 sedute vale rispettivamente **−12,75%, −12,71% e −13,63% log annualizzati**. Nessun limite inferiore è positivo. La statistica riguarda l’eccesso medio giornaliero su anni già osservati. [Preregistrazione](risultati/GOLD-331/statistica/prereg.json) · [Tutte e tre le lunghezze](risultati/GOLD-331/statistica/confronto.json)

Le chiavi distinguono lunghezza, repliche, seed, scenario, finestra, versione e impronte dei risultati e delle curve. Il caso a 20 riproduce per intero i 331 record originali, i gruppi temporali e il fronte. Un riscontro indipendente basato sulle frequenze di ricampionamento di ogni seduta ha ricostruito i limiti giornalieri con errore massimo di 1,31 × 10⁻¹⁸. [Riferimento originale](risultati/GOLD-331/statistica/originale-331-blocco20.json) · [Motore statistico](lean/gold/inference.py) · [Replica indipendente sui dati pubblici](risultati/GOLD-331/statistica/replica_indipendente.py)

## Decisione sulle famiglie e origine del lavoro

I lotti misti 27–28 comprendono due varianti di dimensionamento G131, dieci varianti dei segnali G132/G134/G135 e quattro controlli d’esecuzione G133. Il filtro per un eventuale approfondimento richiede drawdown entro il 35% in entrambi i base, almeno gli anni vinti dal genitore in entrambi, miglioramento di almeno 1 pp nel peggior anno base-500, tenuta entro 1 pp del peggior anno avverso e neutro con apporti, e attriti di esecuzione entro il 110% del genitore. Nessuna configurazione supera l’insieme delle condizioni. Le cinque griglie si chiudono. Il dettaglio mostra per ogni figlio il criterio mancato e conserva entrambi i saldi positivi del base-500. [Criteri congelati](risultati/GOLD-347/registro/piano-27-28.json) · [Esiti e decisione per ciascuna famiglia](risultati/GOLD-347/README.md)

Il mandato interattivo ha formulato il piano 27–28 alle **13:55:04 UTC**. Il preparatore ha ammesso le 16 proposte alle **13:57:10 UTC** quando la scorta era zero. I loro esiti sono inclusi nella lettura 347 delle 13:59:45 UTC. Questa catena documenta l’esecuzione del servizio locale. L’attribuzione di un nuovo piano al trigger Codex richiede il collegamento della specifica proposta all’esecuzione dello scheduler. [Piano](risultati/GOLD-347/registro/piano-27-28.json) · [Ammissione](risultati/GOLD-347/registro/preparazione-lotti-27-28.json) · [Registro degli esiti](risultati/GOLD-347/registro/lotti/)

L’ultima partenza verificata della ricorrenza Codex è delle 12:04:23 UTC del 28 novembre. Fino alla fine di questa verifica il registro di provenienza conta zero piani con ricevuta. Durante la prova nel thread occupato il termine di esecuzione è stato rinviato, senza un motivo specifico nei log. La ricorrenza mantiene la cadenza di quattro ore. Alla prossima esecuzione schedulata il turno potrà autenticare la consegna, depositare il piano e collegare la prima copia ai sei registri di ogni job. Resta aperta la prova completa su un caso reale. [Osservazione dello scheduler](risultati/GOLD-331/automazione/prova-scheduler.json) · [Comandi, criteri e test di provenienza](risultati/GOLD-331/automazione/README.md)

## Questioni per la revisione

1. **Orologi.** Propongo di confrontare i timestamp testuali HistData con i tick UTC nelle settimane dei cambi d’ora USA ed europei. Una volta localizzata la causa, una nuova versione potrà misurare quanto cambia il risultato di G124 e dei rollover.
2. **Meccanismo G114.** Il contributo rispetto al controllo sempre long sul conto completo merita una replica su un intervallo cross-feed più ampio? Il conto Exness biennale perde entrambi gli anni e il rischio sul conto completo resta oltre soglia.
3. **Costo dello short.** Le inversioni G124 mostrano P&L lordo positivo e perdite nette dopo costi. I dati supportano la chiusura delle griglie provate. Una nuova ipotesi dovrebbe dichiarare prima dell’esecuzione quale componente economica intende cambiare e quale confronto ne misurerà il contributo.

I job sono backtest offline. Il registro dei periodi conserva la distinzione fra ricerca ripetuta sullo storico e un’eventuale verifica prospettica su una candidata congelata. [Periodo di ricerca e finestra prospettica](lean/gold/Periodi.md)
