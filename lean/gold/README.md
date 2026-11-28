# GOLD-01 · XAU/USD contro un PAC sullo stesso oro

[Dashboard GOLD sul Debian](../../risultati/GOLD-01/report.html) · [Stato del coordinatore](../../risultati/GOLD-01/stato.html) · [Registro delle singole esecuzioni](../../risultati/GOLD-01/registro-esecuzioni.jsonl) · [Protocollo](protocollo.json) · [Catalogo e regole](catalog.py) · [Implementazioni](signals.py)

L’obiettivo richiede che la stessa regola superi il PAC oro in **ciascuno dei 15 anni civili dal 2011 al 2025**, dopo i costi. Nel conto principale deve anche chiudere con un saldo superiore, contenere il drawdown della curva unitaria al 35%, rispettare il limite di esposizione all’ingresso e superare la verifica della copertura. Ogni configurazione usa le stesse regole dal primo all’ultimo giorno. Una media dei rendimenti o il saldo complessivo non sostituiscono la verifica dei singoli anni.

## Conti confrontati e periodi osservati

Per ciascuna strategia, due conti con 10.000 USD iniziali simulano la strategia e il PAC sul medesimo CFD XAU/USD di ricerca. Nel confronto principale entrambi ricevono 500 USD alla prima quotazione disponibile di ogni mese successivo, prima dell’acquisto del PAC. Nel controllo gli apporti successivi sono zero. I flussi emettono quote del conto al NAV liquidabile immediatamente precedente al versamento. Il TWR misura le variazioni di valore di quelle quote. Il portafoglio continua attraverso ogni 31 dicembre. Gli ordini sono in once intere. Il PAC acquista al lato ask e continua a detenere l’inventario accumulato. Anche il PAC sostiene spread, commissioni, slippage, eventuale finanziamento e costi di chiusura. [Contabilità, rischio e finanziamento](Contabilita.md)

Le quotazioni sono bid/ask indicativi HistData. Il contratto è modellato con le caratteristiche dimensionali XAUUSD CFD del database LEAN OANDA. Le barre sono formate solo con osservazioni effettive. La regola sul warm-up di 252 sedute colloca l’avvio il 21 maggio 2010. Il 2010 e il 2026 fino al 13 novembre figurano separatamente come parziali. Le ore mancanti nel 2023 restano nel test. Spreads, orari, quote respinte e divergenze con il precedente archivio sono documentati. [Dati e verifiche indipendenti](Dati.md) · [Dati CFD QuantConnect](https://www.quantconnect.com/docs/v2/writing-algorithms/datasets/quantconnect/cfd-data)

Il capitale iniziale e i 198 versamenti mensili da giugno 2010 a novembre 2026 portano a 109.000 USD di capitale versato. I tre scenari congelati sono il caso base, il caso di attriti avversi anche relativamente al PAC e il controllo diagnostico a finanziamento zero. Per ogni configurazione ci sono quindi sei confronti, ciascuno con strategia e PAC. L’assenza di un’intera serie storica verificata di tassi del broker impone cautela nella lettura di qualsiasi vantaggio che dipende dal finanziamento. La relazione mostra per ciascun anno TWR e differenza in punti, saldi, flussi, utile, esposizione e costi. I rendimenti precedono eventuali imposte personali. [Finanziamento dei CFD OANDA](https://www.oanda.com/bvi-en/cfds/financing-costs/)

Lo sviluppo arriva al 2016. Il 2017–2025 è un intervallo di selezione storica. Il confronto precedente aveva già ispezionato il 2005–2026, inclusi i periodi di verifica che allora seguirono la selezione. Il registro riporta anche almeno 35 varianti storiche del precedente studio, parzialmente sovrapposte, con costi e capitali differenti. La conferma finale indipendente richiede una candidata congelata prima della prima nuova osservazione e almeno un intero anno successivo. Nessun esito del runner su questo archivio può ricevere da solo tale conferma. [Ricerca precedente sul PAC oro](../../tradingview/StrategieControPAC.md) · [Registro statistico corrente](../../risultati/GOLD-01/inferenza.json)

## Coda, lotti e continuazione

La coda SQLite registra famiglie, schede, configurazioni, dipendenze, motivi di esclusione, tentativi tecnici e PID. Gli scarti economici hanno stato `rejected`, gli errori esauriti `failed` e le dipendenze mancanti `blocked_data`. Dopo due errori tecnici la configurazione viene isolata. I lotti di otto privilegiano famiglie diverse e passano automaticamente alle ipotesi successive. Il tempo massimo è 15 minuti per configurazione e un’ora per lotto. Le esecuzioni vere e le repliche di controllo sono conteggiate separatamente. Una variante non altera gli input né gli esiti delle versioni precedenti. Il servizio impiega un worker, priorità di sistema ridotta, fino a un core e 3 GiB RAM. Sospende le nuove prove sotto 8 GiB di spazio libero.

Lo stato corrente, lo storico dei lotti e gli errori si trovano in [queue.sqlite3](../../risultati/GOLD-01/queue.sqlite3). Ogni voce eseguibile conserva la configurazione e il congelamento in `specs/`. I sorgenti immutabili sono in `versions/`, i resoconti in `jobs/ID/result.json`. In ogni cartella di risultato si trovano sei archivi con curve, ordini, singoli addebiti di finanziamento e versamenti. `logs/ID-TENTATIVO.log` registra l’output del worker; gli orari, il PID, gli hash e la decisione sono in SQLite e negli artefatti. Una coda senza voci pronte va in attesa. L’automazione Codex **Ricerca continua GOLD · Quant Monitor**, configurata ogni quattro ore, ha il compito distinto di formulare e provare nuove ipotesi, sbloccare fonti e approfondire l’evidenza. Le sue esecuzioni dipendono dalla disponibilità dell’app e dell’account.

Eseguire i comandi dalla radice del progetto. La pausa lascia terminare la prova in corso. L’arresto del servizio consente il recupero delle prove interrotte al successivo avvio. Per fermare anche il lavoro di ideazione, mettere in pausa l’automazione nelle Automazioni di Codex.

```bash
python3 -m lean.gold.coordinator status
journalctl --user -u quant-monitor-gold.service -n 20 --no-pager
python3 -m lean.gold.coordinator pause
python3 -m lean.gold.coordinator resume
systemctl --user stop quant-monitor-gold.service
systemctl --user start quant-monitor-gold.service
```

Per impedire anche l’avvio al login, usare `systemctl --user disable --now quant-monitor-gold.service`. Per riabilitarlo, `systemctl --user enable --now quant-monitor-gold.service`. Il servizio utente ha linger abilitato su questo Debian. Nuove configurazioni sono registrate in modo idempotente da `python3 -m lean.gold.coordinator register`. Una voce singola in attesa può essere sospesa o ripresa con `--job ALIAS` accanto a `pause` o `resume`. Un risultato negativo resta disponibile per le successive correzioni per selezione.

Per replicare una configurazione, usare il suo ID dalla dashboard. Il comando usa la directory privata che contiene la copia congelata dei sorgenti e scrive in una nuova cartella di verifica. Il worker controlla gli hash degli input e confronta le decisioni con un prefisso dello storico di sviluppo. Il conto riconcilia i movimenti anche quando il finanziamento è diverso da zero.

```bash
BASE="$HOME/.local/share/quant-monitor/gold/GOLD-01"
ID=f50d1ecf36e5207f1826b37a
VERSION=08a5dd0eccd6b5b1f43a
(cd "$BASE/versions/$VERSION" && /usr/bin/python3 -m lean.gold.run_job "$BASE/specs/$ID.json" "$BASE/verifiche/$ID")
```

## Controlli storici, letture e inferenza

GoldSessionAverages e ImpulseOracleResearch sono stati rieseguiti nei sorgenti originari con LEAN nativo sul 2022–2023. Il conto LEAN a un’oncia delle medie termina a 10.232,58 USD su 10.000, con cinque ordini. Sono separati i conti virtuali dei versamenti. Impulse termina a 9.525,06 USD con 313 ordini. Questi due controlli conservano i parametri storici e non concorrono alla classifica annuale GOLD-01. [GoldSessionAverages](../../risultati/GOLD-01/controls/medie_20_100/QuantMonitor-summary.json) · [ImpulseOracleResearch](../../risultati/GOLD-01/controls/impulse_oracle_ricerca/QuantMonitor-summary.json)

| Lettura consultata | Scelta applicata | Limite |
|---|---|---|
| D. Aronson, *Evidence-Based Technical Analysis*, discussione sull’impiego della performance osservata a p. 270 e caso del cap. 8, pp. 389–392 | Conservare tutti i tentativi, usare blocchi temporali comuni e una correzione simultanea sul gruppo di strategie con calendari comparabili. | Il rendimento del migliore storico dipende anche dalla ricerca che lo ha selezionato. Le vecchie campagne prive di curve compatibili non possono entrare in una stima numerica unica. |
| E. Chan, *Quantitative Trading*, cap. 3, pp. 50–51 | Misurare i segnali su un prefisso e poi aggiungere dati futuri. Confrontare le decisioni comuni e inviare l’ordine alla prima quotazione ammissibile. | Il controllo individua anticipazioni riproducibili, senza certificare il prezzo effettivo ottenibile da un broker. |
| E. Chan, *Algorithmic Trading*, cap. 4, esempio di mean reversion intraday ai gap | G032 verifica una riapertura realmente osservata, attende conferma e usa soltanto l’oro per gli ordini. | Il lavoro originale usa azioni. Il risultato sull’oro va stimato separatamente. |
| R. Pardo, *The Evaluation and Optimization of Trading Strategies*, cap. 11, sezione sullo scopo della walk-forward analysis | Per le regole che stimano parametri, mantenere cronologia, training precedente alla decisione, aggiornamenti causali e contabilità continua. | Il 2017–2025 è già osservato. Una finestra temporalmente successiva all’addestramento non elimina la selezione compiuta dal ricercatore. |

Sono stati consultati i passi indicati. Le copie dei libri restano private. La correzione a blocchi stima l’incertezza della differenza media giornaliera sul periodo comune di selezione. Vincere ciascun anno è una prova più specifica, valutata nel motore contabile. [Studio sul rischio di overfitting nei backtest](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf)


## Verifica della base FX e riscontri della campagna oro

La versione archiviata [FX-01](../forex/campagna.py) enumerava sette coppie di famiglia e intervallo. Alla fine del ciclo registrava la campagna come terminata. Calcolava il TWR di ogni anno in `calendar_year_twr`, ma il primo criterio di selezione confrontava il TWR aggregato nella finestra di validazione. I due aspetti sono stati verificati nei sorgenti. Il riepilogo storico FX ha SHA-256 `356f3cc3ba1ce79fd76dbd433d75d4cdb6f19b12acf24a4db89274986619b83f`. [Risultati di FX-01](../../risultati/FX-01/summary.json)

Al termine delle prime 104 configurazioni erano state valutate tutte e nove le famiglie. Il campione comprende 15 anni civili completi. I saldi seguenti includono anche i periodi parziali d’inizio e fine e i 198 versamenti mensili. Il PAC dello scenario base termina a 167.500,24 USD. I suoi 198 versamenti sono tutti accreditati. Poiché l’ordine minimo è un’oncia e il conto paga il finanziamento, gli acquisti effettivi sono 37 includendo quello iniziale. Il saldo residuo passa al mese successivo.

| Configurazione | Anni vinti / 15 | Saldo finale base con versamenti | Drawdown massimo | Anni sotto il PAC |
|---|---:|---:|---:|---|
| G074, rapporto fra variabilità al ribasso e al rialzo | 10 | 173.713,44 USD | 48,63% | 2015, 2017, 2021, 2024, 2025 |
| G077, momentum a sei mesi che esclude l’ultima settimana | 9 | 173.331,66 USD | 31,25% | 2012, 2017, 2019, 2021, 2022, 2023 |
| G002, medie 20 e 100 | 6 | 189.270,78 USD | 42,08% | 2012, 2014, 2015, 2017, 2019, 2020, 2021, 2023, 2025 |

G074 registra un peggior scarto annuale di −3,44 punti e supera il limite di rischio del 35%. Senza ulteriori versamenti chiude sotto il PAC di 3.247,83 USD. G077 rispetta il limite di rischio nello scenario base e registra un peggior scarto annuale di −9,64 punti. Nel confronto senza addebiti overnight, mantenendo spread e commissioni base, G077 accumula 27.883,37 USD in meno del PAC. Nel confronto con attriti avversi chiude sotto di 11.341,58 USD. Il finanziamento dello specifico broker resta da verificare prima di qualsiasi eventuale promozione.

G052, basata sul rapporto oro/argento con ordini soltanto sull’oro, chiude sotto il PAC di 58.679,86 USD, con un limite aggiuntivo nel 2023. Per quell’anno l’archivio contiene 171 coppie di quotazioni abbastanza fresche rispetto alle 220 sedute minime. Il resoconto conserva l’anno nel confronto e lo segna come incompleto per il segnale esterno. La regola G079 di riassorbimento del gap ha dato un solo ingresso in tutto lo storico, quindi il suo campione è insufficiente per inferire la frequenza di successo del segnale. [Copertura oro e argento](../../risultati/GOLD-01/provenienza/independent-silver-check.json) · [Verifica delle decisioni G077–G082](../../risultati/GOLD-01/audit-segnali-G077-G082.json)

Cinque dipendenze esterne sono aperte. Per G050 e G051 occorrono le versioni dei dati sui tassi effettivamente disponibili alla data di decisione. Per G054 manca la ricostruzione delle date di pubblicazione dei rapporti COT, per G055 il consenso macro contemporaneo e per G056 gli orari di pubblicazione dei flussi o delle giacenze. La coda registra la dipendenza di ciascuna scheda e le nuove versioni possono sbloccarla singolarmente. La pagina dei risultati riporta i conteggi correnti dopo ciascuna esecuzione.


Il controllo di sensibilità post-selezione fissa lo spread, la commissione e lo slippage base e varia solo il tasso annuo sulle posizioni long. G077 termina sotto il PAC di 5.140 USD al 3% e sopra di 904 USD al 4%. G074 termina sopra il PAC in tutti e sei gli scenari dallo 0% al 5%, ma il suo drawdown supera il 35% anche a finanziamento zero. I due estremi di entrambe le strategie riproducono i saldi e i rendimenti annuali delle versioni congelate. Le 12 simulazioni di sensibilità sono conteggiate a parte. [Risultati completi](../../risultati/GOLD-01/verifiche/sensibilita-finanziamento.json) · [Script di replica](funding_check.py)

L’ultimo lotto di questo aggiornamento porta il totale a 107 configurazioni con 107 sequenze di segnali distinte. Lo short isolato sulle medie 20/100 e quello sul breakout Londra battono entrambi il PAC in 5 anni su 15 e chiudono sotto di 76.521 e 72.340 USD. L’uscita trailing basata sulla chiusura H1 nella strategia contrarian supera il PAC in 6 anni su 15 e termina sotto di 59.231 USD. Le tre varianti si sommano alle 104 del riscontro precedente. [Regole e vincoli](variants.py)

## Ricerca successiva al checkpoint delle 107 configurazioni

Il registro iniziale contiene 63 schede con una prova, 12 con un confronto sufficiente per la domanda specificata nella matrice, due con copertura parziale e cinque bloccate per dati. La matrice conserva regole, parametri, direzione, risoluzione, sizing, uscite, sei scenari e impronte degli esiti originali. [Matrice delle 107 configurazioni](../../risultati/GOLD-01/verifiche/copertura-107.html)

Il lotto di 24 ha provato due varianti per ciascuna delle schede G083–G094 in otto famiglie, usando un unico conto per strategia e gli stessi flussi del PAC. Tre configurazioni hanno superato il saldo finale del PAC nello scenario base. G084-01 e G084-02 superano il limite di drawdown. G088-01, controllo con sola intercetta sulle etichette non sovrapposte a cinque sedute, vince 9 anni ma perde nel 2016, 2017, 2019, 2020, 2023 e 2024. Il suo saldo supera il PAC di 22.750,29 USD con il finanziamento base e resta sotto di 19.139,25 USD con finanziamento zero. La variante ridge G088-02 vince 4 anni e registra un drawdown del 44,72%. [Risultati annuali, stabilità e controlli](../../risultati/GOLD-01/verifiche/risultati-lotto-24.html) · [Preregistrazione e input](../../risultati/GOLD-01/verifiche/prereg-lotto-24.json)

I portafogli con nucleo e componente tattica G092 e le combinazioni G093 migliorano il saldo di 1.777–2.644 USD rispetto ai corrispondenti due sottoconti segregati su identico capitale complessivo. Tutti e quattro terminano sotto il PAC. Il prospetto riconcilia costi, patrimonio, flussi e TWR annuale aggregato dei sottoconti. [Scomposizione dei portafogli](../../risultati/GOLD-01/verifiche/componenti-lotto-24.html)

La prosecuzione G095–G098 copre la sessione notturna, il dimensionamento prima del weekend, la partecipazione oraria a una rottura e il recupero dopo tre sedute ribassiste. G096 supera il PAC in 12 anni, con un saldo finale inferiore di 134,73 USD e un drawdown del 55,97%. Solo 47 venerdì generano una riduzione del peso. Il confronto appaiato con il target fisso al 100% isola quanto dipende dal calendario di ribilanciamento. [Prosecuzione e controlli diagnostici](../../risultati/GOLD-01/verifiche/prosecuzione-risultati.html) · [Audit indipendente delle 28 configurazioni](../../risultati/GOLD-01/verifiche/audit-post107.json)

Il registro dei periodi esplicita quali date erano già state utilizzate nelle precedenti ricerche. Il registro delle fonti di finanziamento distingue entità giuridica e periodo, conserva i tassi pubblicati ottenuti e indica le quantità utilizzate nelle attribuzioni. [Date osservate e verifica prospettica](Periodi.md) · [Finanziamento e attribuzione](Finanziamento.md) · [Attribuzione annuale dei conti](../../risultati/GOLD-01/verifiche/attribuzione-annuale.csv)

I quattro controlli diagnostici post-lotto sono stati eseguiti e figurano a parte nella relazione. Il controllo G096 con ribilanciamento agli stessi istanti e target fisso del 100% supera il PAC in dieci anni e chiude sopra di 1.451,70 USD, con drawdown 55,95%. Applicare il filtro weekend aumenta gli anni vinti da 10 a 12 ma riduce il saldo di 1.586,43 USD rispetto a questo controllo. Altri tre confronti isolano la prima conferma intraday di G089, la disponibilità del segnale senza soglia sullo spread di G090 e il calendario 14–16 londinese di G094. La variante preliminare di G091 con crescita limitata di 25 punti di peso replicava il controllo senza limite; un ulteriore controllo G097 senza conferma oraria replicava le 128 transizioni del Donchian G009. Entrambi sono documentati prima di eventuali misure di rendimento ed esclusi dal conteggio economico.

La ricerca ha così archiviato un primo checkpoint di 107 configurazioni, un successivo lotto di 24, quattro approfondimenti e quattro controlli diagnostici. Il registro contiene 139 voci con esiti economici. Le nove repliche di attribuzione dei componenti e le sensibilità di finanziamento restano distinte. [Registro](../../risultati/GOLD-01/registro-esecuzioni.jsonl) · [Preregistrazione dei quattro controlli](../../risultati/GOLD-01/verifiche/prereg-controlli-post107.json)

## Preparazione e revisione continua dei lotti Astra

La fase di preparazione controlla due prefissi temporali e confronta il calendario completo delle opportunità con le configurazioni precedenti. Include ordini ripetuti, quantità richieste, stile, stop, scadenze ed eventuale banda di ribilanciamento. Ogni proposta acquisisce parametri, controllo appaiato, codice e input congelati prima dell’esecuzione. Le sostituzioni conservano sia la richiesta originale sia la variante ammessa. Le schede e il calendario della prima griglia sono in [astra_wave.py](astra_wave.py). La prosecuzione finita per quattro famiglie è in [astra_followup.py](astra_followup.py).

Il comando `python3 -m lean.gold.coordinator prepare` registra le specifiche in SQLite e salva la preregistrazione in `verifiche/astra/prereg-*.json`. Ripeterlo sullo stesso insieme restituisce una lista vuota. Il servizio trasferisce le proposte preparate alla coda in tranches complete di otto quando restano meno di 16 job pronti. Dopo ciascuna tranche archivia i sei scenari di ogni proposta, compresi anni, costi e controllo appaiato, in `verifiche/astra/lotti/`. Il registro `intake_events` documenta il numero di voci prima e dopo ogni reintegro. La pausa manuale e la soglia di spazio libero precedono ogni ammissione.

Il produttore locale usa una seconda soglia di 16 su proposte preparate più job pronti. Quando sono disponibili i confronti dei quattro genitori, applica la [politica di selezione e conferma](adaptive_program.py), controlla la deduplicazione, registra le specifiche e lascia eseguire il worker. La griglia ha limiti espliciti. L’automazione Codex configurata ogni quattro ore può formulare famiglie ulteriori, con la stessa procedura. Un’attivazione del timer e un nuovo risultato economico hanno evidenze distinte. Il comando `python3 -m lean.gold.coordinator status` mostra job in esecuzione, pronti e proposte preparate.

Il preparatore controlla la scorta eseguibile, considerando anche le specifiche già pronte al rilascio. Sotto 16 prepara i lotti 17–18 dopo la revisione 13. Dopo la revisione 17 prepara i lotti 19–20 sui medesimi otto genitori con un nucleo oro prefissato. I quattro lotti coprono quattro famiglie in parti uguali. Esaurito lo spazio dichiarato, il registro indica il punto di ripresa per il successivo ciclo di ricerca.

Dopo la revisione 18, i lotti 21–22 misurano il ritardo di esecuzione con 16 controlli appaiati. Lo spazio è limitato ai primi due genitori di ciascuna famiglia G111–G114 e a due ritardi prefissati. Il PAC segue il calendario ordinario.
