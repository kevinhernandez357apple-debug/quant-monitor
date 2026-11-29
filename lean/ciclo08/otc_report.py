"""Combine the economic scenarios and verify each fill ledger against a fresh wallet."""
from collections import defaultdict
from datetime import datetime,timezone
from pathlib import Path
from statistics import mean
import math
from lean.ciclo08.otc_plan import OUT,ROOT,load,save,sha,SPECS
from lean.ciclo08.otc_run import CACHE
from lean.scalp05.paths import costs,PLAN

COLUMNS=['date','decision_utc_ms','entry_utc_ms','exit_utc_ms','side','qty','fill_entry','fill_exit','gross_mid_usd','commission_usd','spread_usd','slippage_usd','net_usd','ending_cash_usd','max_in_position_quote_gap_seconds']
def combine():
    all_rows=[];curves={};fills={};coverage={}
    for asset,venue in [('XAUUSD','HistData-EU'),('XAUUSD','Exness'),('EURUSD','HistData'),('EURUSD','Exness')]:
        suffix='-'+asset+'-'+venue+'.json.gz'
        all_rows+=load(CACHE/('books'+suffix));curves.update(load(CACHE/('curves'+suffix)));fills.update(load(CACHE/('fills'+suffix)));coverage[asset+'/'+venue]=load(CACHE/('qa'+suffix))
    assert len(all_rows)==len(curves)==546 and len(fills)==390
    maxerr=0.;traded=0;late=0
    for r in all_rows:
        key=r['id'];trace=curves[key];assert abs(trace['nav'][-1]-r['final'])<6e-8
        if r['rule'] not in SPECS:continue
        book=fills[key];initial=r['initial'];wallet=initial
        step=PLAN['policies']['costs'][r['asset']]['step'];slip,fixed,prop=costs(r['asset'],r['cost'])[:3]
        pnl_by_day={};delay=1000 if r['cost']=='base' else 3000
        assert r['closed']==len(book) and r['orders']==2*len(book)
        for rec in book:
            day,decision,t0,t1,side,published_qty,px0,px1,gross,fee,sp,impact,net,final,gap=rec
            # Independent numerical loop: admit whole increments against the 50% spending ceiling.
            qty=0
            while (qty+step)*(px0+fixed+px0*prop)<=.50*wallet:qty+=step
            if qty!=published_qty:raise ValueError(('Independent sizing',key,day))
            if not decision+delay<=t0<=decision+delay+30000 or t1<t0 or t1//86400000!=t0//86400000:raise ValueError(('Chronology',key,day))
            price_pnl=(px1-px0)*side*qty
            independent_fees=qty*(fixed+prop*px0)+qty*(fixed+prop*px1)
            pred=price_pnl-independent_fees
            if day in pnl_by_day:raise ValueError('Overlapping daily trades')
            pnl_by_day[day]=pred;wallet+=pred;traded+=1;late+=gap>60
            maxerr=max(maxerr,abs(wallet-final),abs(pred-net),abs((gross-sp-impact)-price_pnl),abs(independent_fees-fee))
        if abs(wallet-r['final'])>1e-6:raise ValueError(('Balance',key))
        running=initial
        for d,n in zip(trace['dates'],trace['nav']):
            running+=pnl_by_day.get(d,0.)
            maxerr=max(maxerr,abs(running-n))
        if not book:
            for bucket in r['regimes'].values():
                bucket.update(closed=0,exposure=0.,gross=0.,fees=0.,spread=0.,slippage=0.)
    p={r['id']:r for r in all_rows}
    c7=load(ROOT/'risultati/CICLO-07/conti.json.gz')
    prior={ (r['venue'],r['asset'],r['rule'],r['initial'],r['cost']):r for r in c7 if r['lane']=='INTRADAY-01' and r['venue'] in ('HistData','HistDataMatched','Exness') and r['asset']=='EURUSD' and r['monthly']==0}
    legacy=[]
    for r in all_rows:
        if r['asset']!='EURUSD' or r['rule'] not in ('ORB5','MOM60') or r['initial']==100 or r['window'] not in ('common','matched_replica'):continue
        name='HistDataMatched' if r['venue']=='HistData' and r['window']=='matched_replica' else r['venue']
        old=prior[name,r['asset'],r['rule'],r['initial'],r['cost']]
        delta=r['final']-old['final']
        if abs(delta)>1e-6 or r['closed']!=old['closed']:raise ValueError(('Control regression',r['id'],delta))
        legacy.append(dict(id=r['id'],prior=old['global_id'],delta_usd=delta,round_trips=r['closed']))
    assert maxerr<1e-6
    save(OUT/'accounts.json.gz',all_rows);save(OUT/'curves.json.gz',curves);save(OUT/'fills.json.gz',dict(columns=COLUMNS,accounts=fills))
    save(OUT/'verifica.json',dict(protocol=sha(OUT/'protocollo.json'),coverage=coverage,accounts=len(all_rows),active=len(fills),curves=len(curves),
        repeated_fill_pairs_checked=traded,maximum_usd_residual=maxerr,position_paths_with_quote_gap_over_60s=late,
        source_replica='Independent native indicative Exness data. Same sizing, cost scenarios, clock and signal code. Neither feed demonstrates filled broker volume.',
        audit_scope='Independent wallet starts at each account cash, recomputes fixed-step qty and commissions from published simulated fill prices, checks temporal order and every NAV. Does not independently prove receipt latency or signal selection. HistData-EU vs fixed EST is not an independent venue.',
        earlier_control_checks=legacy,sha256={name:sha(OUT/name) for name in ('accounts.json.gz','curves.json.gz','fills.json.gz','attribuzione-precedente.json')},
        program_sha={path.name:sha(path) for path in sorted((ROOT/'lean/ciclo08').glob('otc*.py'))}))
    def fmt(v):return f'{v:,.2f}'.replace(',','_').replace('.',',').replace('_','.')
    text=['# OTC · Segnali a orario su EUR/USD e XAU/USD','',
      '**Astra Pro**, tutte le dieci combinazioni strumento/regola perdono denaro nel 2020–2025 sul primario, a costi base su 10.000 USD. Settecento ordini eseguiti in diverse simulazioni possono rappresentare gli stessi segnali ripetuti. Gli archivi distinguono dieci combinazioni, sei delle quali introducono una regola nuova, dai 546 conti e dalle due fonti di prezzo.',
      '', '## Attribuzione prima del lotto','',
      'Nel ciclo 06 otto regole su dodici avevano un margine lordo positivo nel periodo gennaio 2017–settembre 2026. Tutte e dodici hanno perso al netto. EUR/USD BO5 guadagnava 159,37 USD ai midpoint e perdeva 1.036,91 USD dopo i costi. Nel ciclo 07 anche il fade a 15 minuti sull’oro passava da +243,89 USD lordo a −575,42 USD netto. Il nuovo lotto verifica se attendere un retest, un ritracciamento o una deviazione rara riduce il costo per dollaro di movimento catturato. [30 riconciliazioni dei lotti 06/07](attribuzione-precedente.json) · [Protocollo congelato](protocollo.json).',
      '', '## Conto da 10.000 USD, base, senza apporti','',
      'La tabella usa il nastro HistData EUR/USD e il nastro HistData oro con la correzione europea congelata nel ciclo 07. Il lordo usa i midpoint agli istanti di ingresso e uscita effettivamente ammessi. Commissioni, spread e slippage sono in USD. La posizione chiude nella stessa giornata su tutti gli eseguiti osservati.',
      '', '| Mercato | Regola | Trade | Lordo | Spread | Comm. | Slippage | Netto | DD giornaliero | Trade/settimana | Minuti/trade |',
      '|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    primary=[r for r in all_rows if r['venue']!='Exness' and r['window']=='common' and r['initial']==10000 and r['cost']=='base' and r['rule'] in SPECS]
    for r in primary:
        text+=['| '+' | '.join([r['asset'],r['rule'],str(r['closed']),*[fmt(r[k]) for k in ('gross_mid','spread','fees','slippage','net_usd')],fmt(100*r['dd'])+'%',fmt(r['round_trips_per_week']),fmt(r['mean_duration_minutes'])])+' |']
    text+=['','EUR/USD REV15 conserva +41,22 USD di movimento lordo, assorbiti da 55,39 USD di costi. A stessi eseguiti servirebbe ridurre questi costi del 25,6% per il pareggio. Completa 105 operazioni in 1.565 sedute e 314 settimane. Il suo risultato netto perde anche su Exness nel 2023–2024. Il capitale da 100 e 1.000 USD resta liquido su tutte le strategie in tutti i campioni: il mezzo capitale destinato al trade è insufficiente per la quantità minima.','',
      '## Replica e finestre ordinate','','Ogni cella seguente è la variazione del capitale di 10.000 USD in dollari; il conto riparte da 10.000 alla prima data di ogni colonna. Calendari e quote sono indipendenti fra i fornitori. Il campione successivo resta storico già esaminato. Le ultime due colonne hanno date identiche.','',
      '| Mercato | Regola | 2020–22 | 2023–25 | Totale avverso 2020–25 | HistData 2023–24 | Exness 2023–24 |','|---|---|---:|---:|---:|---:|---:|']
    for r in primary:
        def result(venue,window,cost='base'):
            key='|'.join(map(str,[r['asset'],venue,r['rule'],window,r['initial'],cost]))
            return p[key]['net_usd']
        v=r['venue'];text+=['| '+' | '.join([r['asset'],r['rule'],*[fmt(z) for z in [result(v,'development'),result(v,'later'),result(v,'common','stress'),result(v,'matched_replica'),result('Exness','matched_replica')]]])+' |']
    text+=['','Il controllo MOM60 oro su Exness copre anche l’intero 2020–2025. Il movimento lordo è +760,23 USD, il netto −288,98 USD. Sul primario sono +583,41 e −1.021,23 USD. Il segno lordo concorde non basta a superare il costo del prodotto.',
      '', '## Esecuzione, copertura e limiti','',
      'Le decisioni usano barre chiuse. Il primo tick ammesso successivo al ritardo di uno o tre secondi fissa la quotazione. La prova addebita ask/bid, commissioni e slippage separati e verifica il margine su ogni percorso ammesso. Un controllo indipendente ricalcola cassa, quantità e tutti i NAV dalle stesse quotazioni simulate. Nel caso di interruzione dell’archivio durante la posizione l’uscita attende il primo tick disponibile. Un’interruzione sull’oro del 17 ottobre 2022 ha richiesto la prima quotazione oltre il termine della finestra. [Copertura, quadratura, confronti con i genitori](verifica.json).',
      '', 'Il passivo detiene lo stesso contratto, con debito di finanziamento al rollover e riserva di liquidazione. I giorni e le settimane della frequenza comprendono anche quelli senza operazioni. Le settimane ISO ai confini possono essere parziali. I regimi dell’oro usano il criterio già congelato del movimento di 20 sedute rispetto alla volatilità, EUR/USD usa il movimento delle 126 sedute precedenti con soglie ±10%. Le quotazioni HistData e Exness sono indicative. Restano ignoti quantità disponibili al prezzo, condizioni del conto del follower e slippage realizzato. Per il passivo EUR/USD il controllo di margine è orario, mentre il limite drawdown delle strategie attive usa gli estremi dei tick intratrade. [Dati del fornitore](https://www.histdata.com/f-a-q/).',
      '', 'Nei file i campi monetari sono in USD, il drawdown è una frazione positiva. Ogni ledger elenca decisione e due eseguiti in millisecondi UTC, verso, volume, prezzi simulati e attribuzione. Il conteggio di trade nei diversi scenari riutilizza le stesse date. Regimi senza warm-up sufficiente rimangono identificati. [Conti e risultati per settimana](accounts.json.gz) · [Curve giornaliere e passivo](curves.json.gz) · [Operazioni ammesse e quadratura](fills.json.gz).',
      '', 'Riproduzione dal checkout, con gli archivi privati già verificati. Eseguire i quattro abbinamenti di asset e fonte con `python3 -m lean.ciclo08.otc_run EURUSD HistData`, `EURUSD Exness`, `XAUUSD HistData-EU`, `XAUUSD Exness`, quindi `python3 -m lean.ciclo08.otc_report`. Le impronte degli archivi, del libro e delle specifiche sono nel protocollo. Le condizioni del conto sono scenari di simulazione.']
    (OUT/'README.md').write_text('\n'.join(text)+'\n')
    print(len(all_rows),len(fills),len(curves),traded,len(legacy),maxerr)
if __name__=='__main__':combine()
