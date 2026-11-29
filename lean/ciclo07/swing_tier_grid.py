"""Complete the already registered crypto signal matrix at a single shared fee/cap scenario."""
from pathlib import Path
from datetime import datetime,timezone,date
import json
import numpy as np
from bs4 import BeautifulSoup
from lean.ciclo06.eth_audit_fees import schedule
from lean.ciclo06.eth_audit_data import LEGACY
from .swing_tier_full import BASE,OUT as RISK,replay,minute,bars_from_minute,DAY,EPOCH,signals,save,digest,pack,key,stamps,regimes,phase_book,summarize,recovery
from .swing_rules import RULES
OUT=BASE.parent/'SWING-TIER-ALL'


def freeze():
    f=OUT/'prereg.json'
    if f.exists():raise FileExistsError(f)
    before=json.loads((RISK/'prereg.json').read_bytes())
    target={}
    for a in ('ETH','BTC'):
        for tf in ('D1','H4'):
            k=a+'|'+tf
            target[k]=[r for r in RULES if r=='PAC' or r not in before['target'].get(k,[])]
    save(f,dict(created=datetime.now(timezone.utc).isoformat(),id='SWING-TIER-ALL',target=target,
        parent=digest(BASE/'prereg.json'),tier_prereg=digest(RISK/'prereg.json'),periods=before['periods'],
        initial=10000,monthly=0,cost='base',cap=.0025,
        scope='Coverage completion irrespective of earlier returns. Every still missing crypto swing rule will be re-executed with volume tiers and same matching PAC. PAC references duplicated by design to allow self-contained comparisons; do not count them as separate selections. Unchanged Kraken native M1 accounting, prior 30D executed volume only. No new signals.'))


def run():
    spec=json.loads((OUT/'prereg.json').read_bytes());r0={r['id']:r for r in pack(BASE/'accounts.json.gz')}
    rows=[];curves={};maxgap=0.
    table,=[t for t in BeautifulSoup((LEGACY/'fees.html').read_bytes(),'html.parser').select('table')
        if t.find('tr') and 'SPOTTAKER' in t.find('tr').get_text('').replace(' ','').upper() and len(t.find_all('tr'))==18]
    thresholds,rates=[np.asarray(a,float) for a in schedule(table)]
    for pair,names in spec['target'].items():
        ccy,tf=pair.split('|');m=minute(ccy);step=DAY if tf=='D1' else 14400
        bars,ix=bars_from_minute(m,step);g=np.r_[ix,len(m)].astype('int64');w=signals(bars,tf,ccy)
        d1=bars if tf=='D1' else bars_from_minute(m,DAY)[0]
        for l,h in spec['periods']:
            lo,hi=map(date.fromisoformat,(l,h));dates=stamps(lo,hi);iso=list(map(str,dates));n=len(dates)
            cap=spec['cap'];initial=spec['initial'];flow=np.zeros(n)
            yy=np.array([d.year for d in dates]);cuts=np.r_[np.flatnonzero(np.diff(yy)),n-1]
            ph=regimes(d1,dates);eligible=np.isin([(d-EPOCH).days for d in dates],np.unique(bars[:,0]//DAY))
            each={};paths={}
            for rule in names:
                goal=np.r_[float(rule=='PAC'),w[rule][:-1]];oldid=key(ccy,tf,rule,lo,hi,initial,0,'base',cap)
                fixed,_,_,_=replay(m,bars,g,goal,initial,flow,lo,hi,cap,ccy,False,np.array([0.]),np.array([.004]))
                ref=r0[oldid];gap=abs(fixed[-1,0]-ref['final']);maxgap=max(gap,maxgap)
                if gap>1e-7*ref['final']:raise ValueError('Constant-fee reference')
                x,t,cl,volume=replay(m,bars,g,goal,initial,flow,lo,hi,cap,ccy,False,thresholds,rates)
                yr=x[cuts,1]/np.r_[1.,x[cuts[:-1],1]]-1;degree,rc,ow,long=recovery(x[:,1])
                err=np.max(abs(x[:,0]-initial-x[:,4]-x[:,5]))
                if err>1e-7*np.max(x[:,0]):raise ValueError('Unmatched USD cash')
                ident=oldid.replace('SWING-01','SWING-TIER-ALL',1)
                row={k:ref[k] for k in ('asset','venue','timeframe','product','rule','start','end','initial','monthly','cost','cap','is_passive','deposited','flow_dates')}
                cagr=x[-1,1]**(365.25/n)-1
                row.update(id=ident,parent_fixed=oldid,fixed_final=ref['final'],fixed_cagr=ref['cagr'],final=x[-1,0],twr=x[-1,1]-1,cagr=cagr,xirr=cagr,
                    dd=degree,within_dd_upper=x[-1,12],dd_recovery_days=rc,unrecovered_at_end=ow,longest_underwater_days=long,
                    fees=x[-1,7],spread=x[-1,8],slippage=x[-1,9],financing=0.,exposure=x[:,6].mean(),reserve=x[-1,11],
                    orders=int(t[1]),closed=int(t[0]),mean_hold_days=t[2]/DAY/t[0] if t[0] else None,turnover=t[9],peak_margin=0.,
                    realized_net=x[-1,4],unrealized_net=x[-1,5],max_reconciliation_usd=err,effective_bp=1e4*x[-1,7]/t[9] if t[9] else None,
                    max_prior30d=t[10],highest_tier=int(t[11]+1),tier_notional=volume.tolist(),fee_model='current official taker 30D rolling',
                    daily=summarize(iso,x[:,0],flow,initial,eligible,cl),annual=dict(zip(map(str,yy[cuts]),map(float,yr))),regimes=phase_book(x,ph,initial,flow))
                each[rule]=row;paths[rule]=x[:,0].tolist()
            own=each['PAC']
            for rule,r in each.items():
                r.update(own_id=own['id'],own_final=own['final'],own_cagr=own['cagr'])
                full=[str(v) for v in range(lo.year,hi.year+1) if lo<=date(v,1,1) and date(v,12,31)<=hi]
                ex=[r['annual'][z]-own['annual'][z] for z in full]
                r.update(years_won=sum(y>1e-10 for y in ex),years_lost=sum(y< -1e-10 for y in ex),years_total=len(full),worst_annual_gap_pp=100*min(ex))
                curves[r['id']]=dict(dates=iso,nav=paths[rule],own_nav=paths['PAC']);rows.append(r)
    save(OUT/'accounts.json.gz',rows);save(OUT/'curves.json.gz',curves)
    save(OUT/'ricevuta.json',dict(rows=len(rows),curves=len(curves),max_fixed_gap=maxgap,prereg=digest(OUT/'prereg.json'),code=digest(Path(__file__))))
    print(len(rows),len(curves),maxgap)

if __name__=='__main__':
    import sys
    if sys.argv[1:]==['freeze']:freeze()
    else:run()
