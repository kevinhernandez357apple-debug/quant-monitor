"""Freeze the read-only cutoff and economic tests for the existing Kraken book observer."""
from datetime import datetime, timezone
import hashlib,json,subprocess,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'risultati/CICLO-09/PROSPETTICO'
SPEC=OUT/'protocollo.json'
PARENT=ROOT/'risultati/CICLO-08/FORWARD/protocollo.json'
STORE=Path.home()/'.local/share/quant-monitor/ciclo08/book'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def iso(t):return datetime.fromtimestamp(t,timezone.utc).isoformat()
def freeze():
    seen=time.time();end=int(seen)//60*60
    obj=dict(id='C09-L2-OBS-01',frozen=iso(seen),cutoff_exclusive_utc=iso(end),
        last_slot_allowed=end//60-1,protocol08=sha(PARENT),collector_code=sha(ROOT/'lean/ciclo08/forward.py'),
        code=sha(Path(__file__).with_name('prospect_audit.py')),start_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        primary='Replay esatto C08 per BTC/USD ed ETH/USD spot Kraken. Trigger size L1 imbalance (qb−qa)/(qb+qa)≥0,60, effettivamente ricevuto al minuto t. Primo t+1, ultimo t+6; richiedere tutte e sei le ricevute accettate. Bloccare ogni nuovo segnale sino a t+6 incluso. Ordini indipendenti da $100/1000/10000 con zero volume precedente per la tranche. 0,80% taker per lato; max 10% della quantità pubblicata per ciascun livello. Decimali e minimi dal contratto congelato dal monitor. Nessuna frizione implicita oltre spread, attraversamento della scala e fee. Calcolo Decimal in proprio e riscontro contro il kernel originario.',
        counterfactuals=['LAG30 e LAG90: per ciascun segnale primario maturo e integralmente osservato, acquisire il primo snapshot accettato ricevuto almeno 30 o 90 secondi dopo il tempo effettivo della rispettiva gamba primaria. Attesa extra ≤90 s rispetto al target, finestra interamente contigua dall’ingresso al nuovo exit. Risultati soltanto su coppie con entrambe le gambe ricevute prima del cutoff. Confronto primario riabbinato sugli stessi eventi, riportare sovrapposizioni fra eventi.',
                         'DEPTH3: stessi tempi del primario; ammettere al massimo 3% della quantità esposta per livello, separata dal ritardo.'],
        control='Per ciascuna size: cash a zero; PAC spot simulato al medesimo primo snapshot valido e liquidato all’ultimo, con le stesse due commissioni e ladder. Diagnostico separato sul prezzo midpoint tra le leg t+1/t+6 per ogni segnale; prezzo mai spacciato per trade. Conto long compounding ricalcolato cronologicamente con stessa fee orig conservativa, qty precisa non fissa; marcare in modo esplicito conti pendenti/incompleti e NAV finale alla scala disponibile.',
        data='SQLite mode=ro e query_only, transazione di lettura; usare soltanto sampling.slot ≤ cutoff-1 e received < cutoff, mai nuovi record per valorizzare un evento precedente. Nessuna acquisizione esterna di prezzi.',
        inference='Censura a cutoff fisso; conteggio operazioni per effettiva data UTC e finestra osservata. Quantificare ricevute vs previste, gap distinti ed età bid/ask. Prima di 200 eventi e 14 giorni: valori descrittivi, nessuna inferenza o proiezione daily/annua.',
        sources=[dict(ref='Gould & Bonart (2015), Queue Imbalance as a One-Tick-Ahead Price Predictor, abstract.',url='https://arxiv.org/abs/1512.03492',adaptation='Segnale del monitor C08 prende lo sbilanciamento delle migliori quantità bid/ask, ma cambia asset, orizzonte temporale, soglia e protocollo di esecuzione.'),
                 dict(ref='Kraken Spot REST Get Order Book, sezione Get Order Book.',url='https://docs.kraken.com/api-reference/market-data/get-order-book',use='Snapshot L2 aggregato per prezzo, né una transazione né la posizione dell’ordine simulato nella coda.'),
                 dict(ref='Kraken Pro fees, All fee tiers / tier 1, e AssetPairs già archiviato dal monitor.',url='https://www.kraken.com/pro/fees',use='Tariffa iniziale spot taker 0,80%/lato e minimo corrente del prodotto per ciascun evento isolato.')])
    with SPEC.open('x') as f:f.write(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__':freeze()
