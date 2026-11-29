"""Independent FOMC decisions and wallet using bisection on the normalized bid/ask tape."""
from bisect import bisect_left
from collections import defaultdict
from datetime import datetime
import itertools
import numpy as np
from lean.ciclo07.gold_signals import files,Q
from lean.ciclo08.otc_plan import load,save,sha
from lean.ciclo08.otc_fed import DEST

def check():
    dates=load(DEST/'calendario-fed.json')['rows']
    actual=load(DEST/'fills.json.gz')['accounts']
    books=load(DEST/'accounts.json.gz')
    curves=load(DEST/'curves.json.gz')
    rec=[];highest=0.;model_count=0
    for venue in ('HistData-EU','Exness'):
        manifests,paths=files(venue);lookup={m['month']:p for m,p in zip(manifests,paths)};prices={}
        for month,group in itertools.groupby(sorted([(s[:7].replace('-',''),r.get(k),r['date'],rule)
                  for r in dates for k,rule in [('utc','FOMC-1M'),('placebo_utc','PLACEBO-7D')] if (s:=r.get(k))]),lambda x:x[0]):
            q=np.memmap(lookup[month],dtype=Q,mode='r');times=q['time']
            for _,iso,day,rule in group:
                start=int(datetime.fromisoformat(iso).timestamp()*1000);idx0=bisect_left(times,start);idx1=bisect_left(times,start+60000)
                # Locate at least one native observation independently in all three intervals.
                good=all(bisect_left(times,start+i*20000)<bisect_left(times,start+(i+1)*20000) for i in range(3))
                if not good or idx0<1 or idx1<1 or start-times[idx0-1]>5000 or start+60000-times[idx1-1]>5000:continue
                mid=lambda i:(int(q[i]['bid'])+int(q[i]['ask']))/200000
                change=mid(idx1-1)-mid(idx0-1)
                if change==0:continue
                side=1 if change>0 else -1
                for cost,delay,slip,fee in [('base',1000,.05,.05),('stress',3000,.2,.1)]:
                    ent=bisect_left(times,start+60000+delay);ext=bisect_left(times,start+600000+delay)
                    if ent>=len(q) or times[ent]>start+60000+delay+30000:continue
                    op=(q['ask' if side==1 else 'bid'][ent])/100000+side*slip
                    cl=(q['bid' if side==1 else 'ask'][ext])/100000-side*slip
                    prices[(rule,cost,iso[:10])]=(start+60000,int(times[ent]),int(times[ext]),side,op,cl,fee)
        for b in books:
            if b['venue']!=venue or b['rule'] not in ('FOMC-1M','PLACEBO-7D'):continue
            wallet=b['initial'];pub={r[0]:r for r in actual[b['id']]};seen=set()
            for day,mark in zip(curves[b['id']]['dates'],curves[b['id']]['nav']):
                hit=prices.get((b['rule'],b['cost'],day))
                if hit:
                    decision,t0,t1,side,op,cl,fee=hit
                    qty=0
                    while (qty+1)*(op+fee)<=.5*wallet:qty+=1
                    if qty:
                        row=pub[day]
                        if [decision,t0,t1,side,qty]!=row[1:6]:raise AssertionError((b['id'],day))
                        highest=max(highest,abs(op-row[6]),abs(cl-row[7]))
                        pnl=qty*(side*(cl-op)-2*fee);wallet+=pnl
                        highest=max(highest,abs(pnl-row[12]),abs(wallet-row[13]))
                        seen.add(day);model_count+=1
                highest=max(highest,abs(mark-wallet))
            assert seen==set(pub) and abs(b['final']-wallet)<1e-7
            rec.append(dict(id=b['id'],matches=len(seen)))
    assert highest<1e-6 and len(rec)==96
    save(DEST/'verifica.json',dict(independent_active_accounts=len(rec),repeated_round_trip_matches=model_count,
        maximum_numeric_gap=highest,sources='Separate native-quote lookup using bisection, three quote-bin tests, independent side selection, order size and cash path for event/placebo, base/stress, all starting capitals and windows. Source, clock convention, marked calendar and fee assumptions shared; compares both independent vendors.',
        accounts_sha=sha(DEST/'accounts.json.gz'),calendar_sha=sha(DEST/'calendario-fed.json'),
        code_sha=sha(__import__('pathlib').Path(__file__)),per_account=rec))
    return model_count,highest

def report():
    rows=load(DEST/'accounts.json.gz');chk=load(DEST/'verifica.json');meta=load(DEST/'controlli.json')
    def num(v):return f'{v:,.2f}'.replace(',','_').replace('.',',').replace('_','.')
    lines=['# EVENTI · Oro dopo le decisioni programmate della Federal Reserve','',
           '**Astra Pro**, il conto da 10.000 USD ha chiuso a **9.948,20 USD** su HistData con orologio europeo e **9.954,33 USD** su Exness. Nel 2020–2025 il primo minuto dopo il comunicato non ha prodotto un vantaggio netto replicabile nel successivo intervallo di nove minuti.',
           '', '## Risultati storici · 2020–2025','',
           '| Fonte | Campione | Eseguiti completi | Lordo midpoint USD | Costi USD | Saldo USD | DD | Netto per seduta USD |',
           '|---|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        if r['window']!='common' or r['cost']!='base' or r['initial']!=10000 or r['rule'] not in ('FOMC-1M','PLACEBO-7D','PAC','CASH'):continue
        lines.append('| '+' | '.join([r['venue'],r['rule'],str(r['closed']),num(r['gross_mid']) if r.get('gross_mid') is not None else 'n.d.',num(r['charges']),num(r['final']),num(r['dd']*100)+'%',num(r['mean_day'])])+' |')
    lines+=['','Il placebo usa lo stesso giorno della settimana e la stessa ora di New York sette giorni prima, senza cercare sostituti. Il confronto appaiato a costo base favorisce il giorno del comunicato in 19 coppie su 41 per HistData e 22 su 46 per Exness, con differenza media rispettivamente +0,14 e +0,02 USD. I conteggi limitati, gli altri annunci possibili e la selezione fra più esperimenti rendono descrittivi questi confronti. [Confronti appaiati, copertura e scenari](controlli.json).',
      '', 'Nel 2020–2022 il conto FOMC a costo base perde 56,58 USD sul primario e 49,68 USD su Exness. Nel 2023–2025 guadagna 4,79 USD in 19 operazioni sul primario e 4,01 USD in 24 operazioni su Exness. Ai costi avversi questi ultimi saldi passano a −12,08 e −5,28 USD. Lo stesso PAC sul CFD guadagna circa 10.500 USD sui 10.000 iniziali in questo secondo periodo.',
      '', '## Costi, date e comportamento','',
      'L’aumento del ritardo a tre secondi, della commissione a 0,10 USD e dello slippage a 0,20 USD per oncia e lato porta il risultato FOMC a −98,27 USD sul primario e −71,11 su Exness. Con dieci secondi e 0,50 USD di slippage per lato le perdite salgono a −136,63 e −132,21 USD. A 100 e 1.000 USD il mezzo capitale destinato a ogni posizione non permette di comprare o vendere la singola oncia minima. Ogni giorno e settimana di negoziazione, anche senza riunione o senza trade, entra nel denominatore della frequenza.',
      '', 'Il calendario della Federal Reserve contiene sette riunioni programmate con comunicato nel 2020 e otto in ciascuno degli anni 2021–2025. Tutti i 47 comunicati ammessi riportano espressamente le 14:00 EST o EDT. Il protocollo esclude le decisioni straordinarie del 3, 15 e 23 marzo 2020. Per ogni riunione sono pubblicati collegamento, impronta HTML, orario locale e UTC. La latenza personale di ricezione del comunicato è ignota. Il segnale usa il movimento delle quotazioni successivo all’ora indicata, senza leggere il testo. [Calendario storico Fed 2020](https://www.federalreserve.gov/monetarypolicy/fomchistorical2020.htm) · [Calendario Fed](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) · [47 comunicati e tre esclusioni](calendario-fed.json).',
      '', 'Il passaggio di Chan nel capitolo 7, p. 163, discute evidenza su annunci britannici e sterlina. Il mercato dell’oro, l’annuncio FOMC, la finestra di un minuto e l’uscita a dieci minuti sono adattamenti di Quant Monitor. Lo studio di Clare e Courtenay documenta la velocità della reazione dei mercati britannici agli annunci di politica monetaria. [Studio Bank of England](https://www.bankofengland.co.uk/working-paper/2001/assessing-the-impact-of-macroeconomic-news-announcements-on-securities-prices) · [Specifica congelata prima di usare le quote](protocollo.json).',
      '', 'Un secondo programma ha ricostruito decisioni, quantità, prezzi e patrimonio consultando direttamente le quote native dei due fornitori. Ha confrontato '+str(chk['independent_active_accounts'])+' conti attivi o placebo, inclusi quelli senza operazioni, con '+str(chk['repeated_round_trip_matches'])+' round trip ripetuti negli scenari. Lo scarto massimo è inferiore a un milionesimo di dollaro. I programmi condividono nastro normalizzato, calendario e ipotesi sui costi. La liquidità disponibile alla quotazione rimane ignota. [Controllo indipendente](verifica.json) · [Eseguiti](fills.json.gz).',
      '', 'Il lotto comprende 192 conti con curva, più quattro prove di costo estremo. Le finestre 2020–22 e 2023–25 ripartono da zero posizioni e identico capitale, accanto al campione esteso e al confronto 2023–24. I risultati restano esplorativi. Il risultato giustifica la chiusura della ricerca su questa combinazione di entrata, prodotto e durata. [Conti, settimane e regimi](accounts.json.gz) · [Curve e passivo dello stesso contratto](curves.json.gz).',
      '', 'Per ripetere il replay usare il calendario congelato, gli archivi privati identificati dal protocollo e i comandi `python3 -m lean.ciclo08.otc_event_run` e `python3 -m lean.ciclo08.otc_event_check`.']
    (DEST/'README.md').write_text('\n'.join(lines)+'\n')
if __name__=='__main__':print(check());report()
