"""Freeze SWING-08 before computation. It refuses to replace prior instructions."""
import hashlib, json, subprocess
from datetime import datetime, timezone
from pathlib import Path
from lean.ciclo07.swing_data import OUT as BASE
from lean.ciclo08.swing_rules import RULES

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1]/'risultati/CICLO-08/SWING'
PERIODS = [('2020-01-01','2025-12-31'), ('2020-01-01','2022-12-31'), ('2023-01-01','2025-12-31'),
           ('2026-01-01','2026-09-30'), ('2017-01-01','2026-09-30')]
CODES = ['swing_rules.py','swing_plan.py','swing_trace.py','swing_run.py']
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def freeze():
    path=OUT/'prereg.json'
    if path.exists(): raise FileExistsError(path)
    prior=json.loads((BASE/'prereg.json').read_bytes())
    tier=json.loads((BASE.parent/'SWING-TIER/ricevuta.json').read_bytes())
    plan=dict(id='SWING-08',utc=datetime.now(timezone.utc).isoformat(),commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
        rules=RULES,periods=PERIODS,initial=[100,1000,10000],flow=0,costs=['base','stress'],
        primary_cap=.0025,cap_sensitivity={'capital':10000,'period':PERIODS[0],'cap':[.001,.01],'cost':'base'},
        markets={'BTC':['D1','H4'],'ETH':['D1','H4'],'GOLD_ETC':['D1']},
        attempts='30 attivi = 3 famiglie × 2 orizzonti × 5 serie; 10 controlli di calendario, 5 PAC e 5 liquidità; scenari e sottoperiodi sono ricorrenze.',
        code={n:sha(HERE/n) for n in CODES},execution_parent=tier['kernel'],
        inputs={k:prior['data'][k] for k in ('GOLD_ETC','EURUSD','assetpairs.json','XBTUSD_1.csv','ETHUSD_1.csv')},
        tariff=dict(sha=tier['tariff_sha'],source='https://www.kraken.com/pro/fees',taker=tier['taker'],thresholds=tier['thresholds_usd']),
        signals='Apertura barra seguente, precedente chiusa. TREND evento EMA8>EMA32; BREAK primo close > massimo delle 20 chiusure precedenti; PULL primo z<−1 e EMA8>EMA32, z sul prezzo su 5 osservazioni incl. corrente, deviazione campionaria. In H4 le lunghezze sono moltiplicate per 6. Warm-up completo. Posizione long unitaria, uscita a 3 o 7 giorni civili dal target o, dopo almeno un giorno, TREND se EMA8≤32, BREAK se close < minimo delle 5 chiusure precedenti, PULL se z≥0 o cessa il trend. Nuovo evento necessario. Valutazione solo alle aperture disponibili. CLOCK3/7 entra alla prima apertura del nuovo intervallo di 14 giorni da lunedì 1970-01-05, esce per tempo. Riavvio in cash con segnali precedenti disponibilI e stato resettato.',
        sources=[
            dict(book='Robert Carver, Advanced Futures Trading Strategies (2023)',ref='Strategia 9 Multiple trend following rules, e sezioni EWMA precedenti. EPUB senza pagina stabile.',original='Forecast su più coppie di medie a diverse velocità nei futures; pesi continui e rischio normalizzato.',change='Evento binario su due medie, senza leva, timer. Ipotesi di prosecuzione dopo inversione; lateralità causa ripetute perdite.'),
            dict(book='Robert Carver, Advanced Futures Trading Strategies (2023)',ref='Strategia 21, Constructing a breakout forecast, EPUB.',original='Posizione della chiusura nel range di chiusure per il forecast dei futures.',change='Breakout binario sulle precedenti 20 giornate equivalenti, uscita corta. Ricerca la persistenza dopo espansione; falsi breakout e costi la penalizzano.'),
            dict(book='Ernest P. Chan, Algorithmic Trading (2013)',ref='Cap. 3, Bollinger Bands, esempio 3.2, pp. 70–72.',original='Reversione di uno spread GLD/USO. Scarto standardizzato, ingresso a ±1, uscita al ritorno alla media.',change='PULL compra un solo strumento dopo arretramento standardizzato in trend positivo; nessun hedge. Testa la normalizzazione, può fallire in rottura di trend.')],
        controls='CASH USD a tasso zero e PAC fisico senza apporti; CLOCK3/7 controllo di sola periodicità con identica durata massima. Per 7 giorni genitore della stessa famiglia a 3. VT gestito dal coordinatore. Nessuno short sui prodotti spot/ETC.',
        cost_model='Kraken 17 fasce spot rolling su turnover precedente, minimo 0,001 BTC o 0,01 ETH per child, 8 decimali e minimo 0,50 USD. Stessa fee oggi/storico per ipotesi; 10/25 bp di spread e impatto modellato per lato; esecuzione base al close M1, stress estremo sfavorevole M1. Cap su minimo(volume minuto precedente, volume eseguito), retry/cancellazioni secondo nuova istruzione. Liquidità USD a zero. ETC fisico intero, 4 USD + 8bp e 10bp FX a lato; stress 8 USD + 16bp e 25bp FX. Custodia annuale 36bp; apertura giornaliera e ultimo fixing ECB precedente, mark al fixing della data; bid/ask ETC non osservati. Riserva liquidazione, gross NAV before taxes. Nessun interesse/staking, nessuna leva.',
        evaluation='Priorità confronto 2020–25, separando i due trienni ricalcolati. Esplorativo anche 2026. Frequenza e P&L netti dei cicli effettivamente chiusi; asset, timeframe e 30 scelte sempre nel conto dei tentativi. Soglia primaria delta PAC positivo sia in entrambi i trienni sia sotto stress sul periodo comune. DD storico ≤35% come graduatoria separata; rischio intraday: limite superiore high prima di low, esplicitamente diverso da DD close.',
        independent='Confronto timestamp-safe prima/dopo troncamento, NAV identità giornaliera, prospetto di operazioni e confronto con kernel congelato. Seconda venue per segnali ove disponibili; nessuna inferenza OOS indipendente sul passato visto.',
        resources='Max 2 CPU; raw privati, un output pubblico compatto; nessun ordine reale.')
    OUT.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(plan,ensure_ascii=False,indent=2)+'\n')
if __name__=='__main__': freeze()
