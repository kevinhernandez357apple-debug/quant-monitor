"""Second batch: a scheduled relative-strength decision between BTC and ETH."""
import argparse
from datetime import date, datetime, timezone
from pathlib import Path
import numpy as np
from lean.ciclo08.swing_run import read,summarize_book
from lean.ciclo08.swing_export import save
from lean.ciclo08.swing_plan import OUT,HERE,sha
from lean.ciclo08.swing_trace import crypto_replay
from lean.ciclo07.swing_data import minute,bars_from_minute
from lean.ciclo07.swing_run import stamps,regimes
from lean.ciclo07.swing_books import EPOCH,DAY


def freeze():
    p=OUT/'lotto-B-prereg.json'
    if p.exists():raise FileExistsError(p)
    save(p,dict(freeze=datetime.now(timezone.utc).isoformat(),code=sha(HERE/'swing_second.py'),first_results=sha(OUT/'accounts.json.gz'),
        reason='Nessuna delle 30 regole da sola supera il proprio PAC al costo base 2020–25. Controllo distinto della forza relativa rispetto al guadagno dovuto al solo calendario.',
        source='Ernest P. Chan, Algorithmic Trading (2013), cap. 6, esempio 6.2, pp. 145–147, sulla classifica cross-sectional di momentum fra azioni USA.',
        original='Ordina titoli in base a rendimento passato e acquista/vende gruppi opposti. Il passaggio descrive più mesi e campioni azionari ampi.',
        input='Prezzi D1 spot Kraken ETH/USD e BTC/USD; esatto match delle due chiusure sulle due date. Per il nuovo lunedì quindicinale, confronto close precedente sul close di 21 giorni civili prima. Se manca uno dei quattro prezzi o pareggio, nessuna esposizione. Prima apertura disponibile, ingresso solo nel conto della moneta relativamente più forte. Uscita dopo sette giorni civili alla prima barra. Nessun segnale assoluto, short o rollover. Contrasto diretto CLOCK7 della stessa moneta; importi completamente separati. Non va sommato il capitale dei due per ricavare un ipotetico portafoglio condiviso.',
        rationale='La persistenza della leadership fra le due crypto potrebbe evitare ingressi nel sottostante temporaneamente debole. Elevata correlazione e rotazioni frequenti potrebbero eliminare il vantaggio.',
        markets=['BTC','ETH'],rule='REL21CLOCK7',tf='D1',accounts=[100,1000,10000],cost=['base','stress'],primary_cap=.0025,
        periods=read(OUT/'prereg.json')['periods'],test='CAGR vs CLOCK7 e PAC su due trienni riavviati e periodo 2020–25, costi avversi; tutta storia già osservata. Due configurazioni addizionali.'))


def weights(b,other,left,right):
    other_closes={int(t//DAY):p for t,_,_,_,p,_ in other}
    closes={int(t//DAY):p for t,_,_,_,p,_ in b}
    ts=b[:,0].astype('int64');days=ts//DAY
    a,z=np.searchsorted(ts,[left,right]);out=np.zeros(len(ts));entered=None
    for i in range(a,z):
        d=days[i]
        if entered is not None:
            if d-entered>=7:entered=None
        elif (d-4)//14 != (days[i-1]-4)//14:
            y,s=d-1,d-22
            if all(j in prices for prices in (closes,other_closes) for j in (y,s)):
                if closes[y]/closes[s]>other_closes[y]/other_closes[s]:entered=d
        out[i]=float(entered is not None)
    return out


def run():
    plan=read(OUT/'lotto-B-prereg.json');base=read(OUT/'prereg.json')
    if sha(HERE/'swing_second.py')!=plan['code'] or sha(OUT/'accounts.json.gz')!=plan['first_results']:raise ValueError('Stale B freeze')
    rows={r['id']:r for r in read(OUT/'accounts.json.gz')};archives=read(OUT/'curves.json.gz')
    series={};tapes={};pointers={}
    for a in plan['markets']:
        tapes[a]=minute(a);series[a],idx=bars_from_minute(tapes[a],DAY);pointers[a]=np.r_[idx,len(tapes[a])].astype('int64')
    out=[];curves={};fills={}
    for asset in plan['markets']:
        bars=series[asset];other=series['ETH' if asset=='BTC' else 'BTC']
        for j,(l,h) in enumerate(plan['periods']):
            lo,hi=map(date.fromisoformat,(l,h));dates=stamps(lo,hi);axis=list(map(str,dates))
            start=(lo-EPOCH).days*DAY;end=((hi-EPOCH).days+1)*DAY
            w=weights(bars,other,start,end);reg=regimes(bars,dates)
            mask=np.isin(np.arange(start//DAY,end//DAY),bars[:,0]//DAY)
            for initial in plan['accounts']:
                for cost in plan['cost']:
                    d,pnl,ends,extra=crypto_replay(asset,tapes[asset],bars,pointers[asset],w,lo,hi,initial,cost,.0025,
                        np.array(base['tariff']['taker']),np.array(base['tariff']['thresholds']),True)
                    row,tr=summarize_book(plan['rule'],asset,'D1',dates,bars,d,pnl,ends,extra,initial,cost,.0025,reg,mask)
                    def comparator(name):return rows[row['id'].replace(plan['rule'],name)]
                    pac=comparator('PAC');clock=comparator('CLOCK7')
                    row.update(parent=clock['id'],parent_final=clock['final'],cash_final=initial,own_final=pac['final'],own_id=pac['id'],own_cagr=pac['cagr'])
                    row['excess_annual']={yr:v-pac['annual'][yr] for yr,v in row['annual'].items()}
                    full=[y for y in row['annual'] if lo<=date(int(y),1,1) and date(int(y),12,31)<=hi]
                    row['years_won']=sum(row['excess_annual'][y]>1e-10 for y in full)
                    row['years_lost']=sum(row['excess_annual'][y]< -1e-10 for y in full)
                    if j==0:curves[row['id']]=dict(dates=axis,nav=d[:,0].round(8).tolist(),own_nav=archives[pac['id']]['nav'],eligible=mask.tolist())
                    out.append(row);fills[row['id']]=tr
    save(OUT/'lotto-B-accounts.json.gz',out);save(OUT/'lotto-B-curves.json.gz',curves);save(OUT/'lotto-B-cicli.json.gz',fills)
    save(OUT/'lotto-B-ricevuta.json',dict(utc=datetime.now(timezone.utc).isoformat(),freeze=sha(OUT/'lotto-B-prereg.json'),count=len(out),curves=len(curves),
        evidence={n:sha(OUT/n) for n in ['lotto-B-accounts.json.gz','lotto-B-curves.json.gz','lotto-B-cicli.json.gz']}))
    print('Second batch',len(out),len(curves))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','run'])
    if p.parse_args().action=='freeze':freeze()
    else:run()
