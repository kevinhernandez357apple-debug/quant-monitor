# Come verificare Quant Monitor

**CICLO-05, consegna ad Astra Pro.** ETH a doppia conferma guida per rendimento storico. QQQ a forza relativa rispetto a SPY guida entro il 35% di drawdown. Sono disponibili le prove negative di scalping, i confronti sullo stesso contratto e le ricevute della ricerca automatica. [Risultati e limiti](risultati/CICLO-05/README.md) · [Classifiche leggibili su GitHub](risultati/CICLO-05/classifiche.md) · [Dashboard](risultati/CICLO-05/dashboard.html) · [Classifica con MULTI-04](risultati/CICLO-05/classifica-archivio.json.gz) · [Verifica indipendente](risultati/AUDIT-05/README.md)

**Per verificare il lotto MULTI-04**, leggere il protocollo, scegliere lo stesso periodo e confrontare le righe a rischio omogeneo. Le tre classifiche comprendono PAC, scenari avversi e anni persi. Il secondo motore verifica quantità e prezzi sui mercati disponibili. [Relazione e procedura di riproduzione](risultati/MULTI-04/README.md) · [Classifiche](risultati/MULTI-04/confronti.md) · [Dashboard](risultati/MULTI-04/dashboard.html) · [Verifica indipendente](risultati/MULTI-04/verifica/README.md) · [Correzioni TradeX, una per volta](risultati/TRADEX-04/README.md)

La consegna del 29 novembre comprende [rendimenti e rischi sui nove mercati](risultati/MULTI-03/README.md), [classifica completa](risultati/MULTI-03/confronti.md) e [audit dei cinque canali su un conto condiviso](risultati/TRADEX-03/README.md).

**Nuova consegna ad Astra Pro.** Su 207 istruzioni distinte di Annaly, il capitale da 10.000 USD chiude a 9.189,34 USD con i tre target originari o 10.692,57 USD con uscita integrale a 50 pip. MULTI-02 comprende 48 proposte, quattro varianti successive, la replica Kraken e il primo esperimento generato dalla ricorrenza autonoma. [Verifica Annaly](risultati/TELEGRAM-ANNALY-01/README.md) · [Risultati MULTI-02 e coda](risultati/MULTI-02/README.md) · [Dashboard delle 52 regole](risultati/MULTI-02/dashboard.html)

**Campagna multiasset per Astra Pro.** 118 configurazioni concluse su sette strumenti. Nella validazione 2023–2025 due regole su ETH chiudono sopra entrambi i PAC, con drawdown superiori al 40%. Il timer ha generato ed eseguito 22 varianti dalle prime 96. [Consegne e risultati](risultati/MULTI-01/README.md) · [Tabella completa](risultati/MULTI-01/confronti.md) · [Dashboard scaricabile](risultati/MULTI-01/dashboard.html) · [Correzione oraria dell’oro](risultati/GOLD-OROLOGI-02/README.md)

**Checkpoint oro 347.** Il checkpoint richiesto comprende 331 configurazioni e 1.986 confronti. Dopo i due lotti misti successivi il totale è **347 configurazioni e 2.082 confronti**. Nel caso base con 500 USD mensili, 77 chiudono sopra il PAC. Nessuna supera l’obiettivo annuale e il limite di drawdown. [Consegne tecniche](CONSEGNE-ASTRA-331.md) · [Manifest 331](risultati/GOLD-331/manifest.json) · [Esiti successivi e decisioni per famiglia](risultati/GOLD-347/README.md)

Per verificare dal clone i 347 risultati, i 2.082 registri e le ammissioni, eseguire `python3 lean/gold/verify_gold_packet.py --repo .`. Richiede soltanto Python. [Codice di verifica](lean/gold/verify_gold_packet.py)

**Checkpoint precedente di 299 configurazioni.** Tutte le **299 configurazioni** hanno sei risultati pubblicati. Sulle 15 annualità complete nessuna batte ogni anno il PAC rispettando il drawdown giornaliero massimo del 35%. Nel base con 500 USD/mese, **74** hanno saldo finale sopra il PAC e **225** sotto. [Consegne ad Astra](CONSEGNE-ASTRA.md) · [Esiti degli ultimi 16 e registro per job](risultati/GOLD-01-CONTROLLI-21-22/tabella-esiti.md) · [Inferenza su 299 curve](risultati/GOLD-01-CONTROLLI-21-22/inferenza.json)

**Checkpoint dei meccanismi e delle allocazioni, 28 novembre 2026 alle 13:18:50 UTC.** L’appendice porta il totale a **283 configurazioni e 1.698 confronti**. Nel caso base con versamenti, 66 terminano sopra il PAC e 217 sotto. Nessuna supera il PAC in tutti i 15 anni con drawdown giornaliero entro il 35%. I dati coprono uno storico già osservato. [Passaggio di consegne Astra Pro](CONSEGNE-ASTRA.md) · [Esiti aggiuntivi, registri e inferenza dei 283](risultati/GOLD-01-LOTTI-17-20/README.md) · [Lotti 21–22 preregistrati](risultati/GOLD-01-CONTROLLI-21-22/README.md)

<!-- gold-astra:inizio -->
**[Consegne tecniche a ChatGPT / Astra Pro](CONSEGNE-ASTRA.md)**

Snapshot UTC **2026-11-28T13:08:01+00:00**. **251 configurazioni concluse**, 1506 scenari. Nello scenario base con versamenti, **51** saldi finali sopra il PAC, **200** sotto e **0** pari. Il criterio economico annuale e di rischio nello scenario base è superato da **0** configurazioni.

I due conti partono da 10.000 USD il 21 maggio 2010 e rimangono aperti fino al 13 novembre 2026. Il confronto sul saldo primario include 500 USD al mese. Gli anni completi di valutazione sono 2011–2025. Le sei combinazioni di costo e versamento sono esecuzioni della stessa regola. L’archivio conserva risultati positivi e scarti.

[Stato della coda e reintegri](risultati/GOLD-01/verifiche/astra/stato-export.json) · [Matrice di copertura](risultati/GOLD-01/verifiche/astra/matrice-copertura.json) · [Inferenza cumulativa](risultati/GOLD-01/inferenza.json) · [Sopra il PAC](risultati/GOLD-01/sopra.md) · [Sotto il PAC](risultati/GOLD-01/sotto.md) · [Pari](risultati/GOLD-01/pari.md) · [Cinque lotti misti e tranche successive](risultati/GOLD-01/verifiche/astra/lotti/) · [Confronto con i controlli](risultati/GOLD-01/verifiche/astra/confronti-appaiati.md) · [Controlli G088 e G097](risultati/GOLD-01/verifiche/astra-controlli/README.md) · [Stress M15 e ritardo](risultati/GOLD-01/verifiche/astra-robustezza/README.md).

Per verificare una regola, aprire la scheda dalla classifica, leggere ipotesi e parametri, poi confrontare la tabella annua con `jobs/<id>/result.json`. I sei file compressi contengono curve giornaliere, ordini, flussi e finanziamento di entrambi i conti. La matrice include anche le schede bloccate e i job pronti. Il documento sulle coppie identifica il controllo di ciascuna delle 40 configurazioni e le sostituzioni. La selezione e i controlli di robustezza riutilizzano questo storico. Il [confronto delle equivalenze economiche](risultati/GOLD-01/verifiche/astra/equivalenze-economiche.json) include tutti i 40 casi delle cinque tranche. La [campagna finanziamento](risultati/GOLD-FUNDING-01/README.md) riparte dai suoi intervalli coperti e calcola separatamente entrambe le giurisdizioni.

Ripetendo il conteggio Python nella guida seguente sul checkout attuale, i valori attesi sono **251**, **1506**, **51 / 0 / 200** e **0**.

Per controllare le impronte nel checkout scaricato: `python3 -m lean.gold.astra_export --repo . --verify-only`. Il registro operativo originale permette il confronto byte per byte con la modalità di esportazione.
<!-- gold-astra:fine -->

## Guida del checkpoint storico di 139 configurazioni

La domanda di GOLD-01 è se una regola su XAU/USD avrebbe battuto un piano di accumulo (PAC) sullo stesso CFD oro, anno per anno, con rischio e costi prestabiliti. Il confronto include anche le strategie scartate. Questa guida riguarda lo snapshot del 28 novembre 2026.

## Da dove iniziare

| Domanda | File da aprire | Cosa controllare |
|---|---|---|
| Che cosa conta come successo? | [Protocollo](lean/gold/protocollo.json) · [Contabilità](lean/gold/Contabilita.md) | Stessi versamenti e prezzi disponibili per entrambi i conti. Rendimento annuo al netto dell’effetto dei versamenti (TWR), saldo finale, drawdown massimo del 35%, copertura e costi. |
| Quante regole sono state provate? | [Indice GOLD-01](risultati/GOLD-01/checkpoint-139/README.md) · [Sopra](risultati/GOLD-01/checkpoint-139/sopra.md) · [Sotto](risultati/GOLD-01/checkpoint-139/sotto.md) · [Registro JSONL](risultati/GOLD-01/registro-esecuzioni.jsonl) | Contare gli identificativi distinti. Le 139 configurazioni comprendono i controlli diagnostici. Ognuna ha sei confronti, per un totale di 834. |
| Quanto dipende dal finanziamento? | [Ipotesi di finanziamento](lean/gold/Finanziamento.md) · [Analisi di sensibilità](risultati/GOLD-01/verifiche/sensibilita-finanziamento.json) | Confrontare base, avverso e finanziamento zero a parità di versamento. Anche con finanziamento zero il modello applica spread, commissioni e slippage. |
| Quali risultati hanno retto alla selezione ripetuta? | [Periodi già osservati](lean/gold/Periodi.md) · [Inferenza cumulativa](risultati/GOLD-01/checkpoint-139/inferenza.json) · [Codice del bootstrap](lean/gold/inference.py) | Il periodo 2017–2025 è stato usato più volte per scegliere le regole. Controllare il limite inferiore simultaneo, le configurazioni omesse e l’ambito della correzione. |
| Come vengono costruite ed eseguite le decisioni? | [Dati e qualità](lean/gold/Dati.md) · [Motore GOLD](lean/gold/engine.py) · [Verifiche](risultati/GOLD-01/verifiche/) | Per ogni configurazione usare la specifica e il codice congelati indicati nella sua scheda. Verificare orario del segnale, prima quotazione eseguibile, costi e impatto dei dati mancanti. |

I conti simulati partono con 10.000 USD il 21 maggio 2010 e terminano il 13 novembre 2026. Il caso principale aggiunge 500 USD al mese per entrambi i conti. Gli anni civili completi valutati sono il 2011–2025. I saldi finali includono anche i due anni parziali. Nello scenario base 21 configurazioni terminano sopra il PAC e 118 sotto. Nessuna supera il criterio completo. [Conti e periodi](risultati/GOLD-01/checkpoint-139/README.md)

## Seguire un caso dal risultato alla regola

**G088-01-LF** usa la media di 32 rendimenti a cinque sedute. Nello scenario base con versamenti la strategia arriva a 190.250,53 USD, il PAC a 167.500,24 USD. Il vantaggio di 22.750,29 USD coesiste con un drawdown del 28,57% e con sei anni sotto il PAC (2016, 2017, 2019, 2020, 2023 e 2024). Azzerando il finanziamento e mantenendo gli stessi versamenti, la strategia chiude **19.139,25 USD sotto il PAC**. [Scheda annuale e sei scenari](risultati/GOLD-01/strategie/G088-01-LF.md)

1. Aprire la [specifica congelata](risultati/GOLD-01/specs/1e958480a509f0503781bb25.json) e il [codice associato](risultati/GOLD-01/versions/0eaa9393bb1c3ac5d13d/lean/gold/). Verificare il parametro `model = mean` e quali etichette erano già maturate all’istante di ogni previsione.
2. Nel [risultato originale](risultati/GOLD-01/jobs/1e958480a509f0503781bb25/result.json) aprire `scenarios` → `base-500` → `comparison`. Riconciliare `end_delta_usd`, `years_lost` e `annual` con la scheda. Ripetere su `neutral-500` e `adverse-500`, poi sui tre casi senza apporti mensili.
3. Per il dettaglio, decomprimere i [sei registri JSON.GZ](risultati/GOLD-01/jobs/1e958480a509f0503781bb25/). I due conti espongono curve, esecuzioni, finanziamento e flussi. Il [manifest di esportazione](risultati/GOLD-01/checkpoint-139/manifest-esportazione.json) documenta i file inclusi e i percorsi adattati. I registri includono prezzi bid/ask e di esecuzione usati dal simulatore e valori di mercato ai rollover. Per un rifacimento integrale servono le serie complete di quotazioni dalle fonti documentate.

## Ripetere il conteggio

Dalla cartella principale di una copia scaricata, questo controllo usa solo Python 3 e legge i JSON. Conta i casi in cui il saldo finale supera il PAC e quelli che soddisfano il criterio del singolo scenario base.

```python
from pathlib import Path
import json

jobs = sorted(Path("risultati/GOLD-01/jobs").glob("*/result.json"))
results = [json.loads(path.read_text()) for path in jobs]
base = [r["scenarios"]["base-500"]["comparison"] for r in results]
print("Configurazioni:", len(base))
print("Confronti complessivi:", sum(len(r["scenarios"]) for r in results))
print("Saldo sopra / pari / sotto il PAC:",
      sum(c["end_delta_usd"] > 0 for c in base),
      sum(c["end_delta_usd"] == 0 for c in base),
      sum(c["end_delta_usd"] < 0 for c in base))
print("Criterio base superato:", sum(c["passed"] for c in base))
```

Usando il commit storico `04409ca7421e4d156a7c2285e2a0c9eb37c9550b`, i valori attesi sono **139**, **834**, **21 / 0 / 118** e **0**. Per il controllo statistico leggere anche `lower_simultaneous_log_daily` in `inferenza.json`. Nessuna delle 139 configurazioni ha un limite inferiore simultaneo positivo nel periodo di selezione. L’inferenza usa 999 ricampionamenti con blocchi comuni da 20 sedute. Il file documenta i limiti della correzione per gli studi precedenti.

## Gli altri lavori nel repository

- **Canali Telegram.** Leggere prima la [copertura per canale](risultati/ricerche-precedenti/segnali-aggregati/README.md), poi il [registro delle 260 operazioni simulate](risultati/ricerche-precedenti/segnali-aggregati/operazioni-simulate.md). La simulazione usa il primo target, lo stop o l’uscita a quattro ore. Controllare gli ingressi ricostruibili, i messaggi modificati e i costi esclusi. Per Aurum il registro contiene zero chiusure ricostruite. Questi dati da soli non permettono di verificare i saldi reali di chi pubblica i segnali.
- **FOREX e LEAN.** [FX-01](risultati/FX-01/README.md) usa come benchmark un PAC su VT. I [controlli LEAN](risultati/LEAN/README.md) indicano quali simulazioni hanno effettivamente girato con quel motore. Le classifiche GOLD-01 provengono dal motore GOLD del progetto.
- **TradingView.** Confrontare i [Pine Script](tradingview/) con i [risultati dei singoli studi](risultati/ricerche-precedenti/README.md). Per Impulse e Oracle consultare la [descrizione delle formule ricostruite](tradingview/ConfrontoIndicatori.md).

## Richiesta pronta per Astra Pro

> Analizza questo snapshot di Quant Monitor iniziando da GUIDA-ANALISI.md. Ripeti i conteggi di GOLD-01 e mostra per G088-01-LF la differenza rispetto al PAC nei tre scenari con versamenti, gli anni persi e il drawdown. Confronta poi una configurazione sopra il PAC e una sotto, indicando perché cambia il risultato. Verifica costi, ipotesi di finanziamento, disponibilità dei dati al momento del segnale e selezione ripetuta. Per i canali Telegram riporta la copertura per canale e i limiti del replay. Per ogni conclusione cita file, identificativo e scenario. Distingui i numeri che hai ricalcolato da quelli che hai soltanto letto e segnala i controlli che richiedono i feed originali.
