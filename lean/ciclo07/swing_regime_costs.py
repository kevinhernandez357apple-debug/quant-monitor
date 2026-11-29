"""Attribute cash debits and signed execution slippage to the regime observable that day."""
from collections import defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path
import numpy as np
from bs4 import BeautifulSoup
from lean.ciclo06.eth_audit_data import LEGACY
from lean.ciclo06.eth_audit_fees import schedule
from lean.multi03.core import save
from .swing_books import crypto,equity,equity_data,euro
from .swing_data import OUT as MAIN,minute,bars_from_minute
from .swing_run import stamps,pack,DAY,EPOCH,signals,regimes
from .swing_tier_full import replay


@lru_cache
def market(asset,tf):
    if asset in ('BTC','ETH'):
        m=minute(asset);bars,starts=bars_from_minute(m,DAY if tf=='D1' else 14400)
        d=bars if tf=='D1' else bars_from_minute(m,DAY)[0]
        idx=np.r_[starts,len(m)].astype('int64')
    else:
        m=idx=None;bars=equity_data(asset)[0];d=bars
    signal=signals(bars,tf,asset)
    return bars,d,{k:np.r_[float(k=='PAC'),v[:-1]] for k,v in signal.items()},m,idx


def holding_fees(bars,qty,dates):
    daynum=np.array([(d-EPOCH).days for d in dates])
    i=np.searchsorted(bars[:,0],daynum*DAY,side='right')-1
    fx=euro();keys=sorted(fx);lookup=np.searchsorted(np.asarray(keys),np.array(dates),side='right')-1
    usd_px=bars[i,4]*np.asarray([fx[keys[j]] for j in lookup])
    return qty*usd_px*.0036/365.25


def main():
    table,=[t for t in BeautifulSoup((LEGACY/'fees.html').read_bytes(),'html.parser').select('table')
        if t.find('tr') and 'SPOTTAKER' in t.find('tr').get_text('').replace(' ','').upper() and len(t.select('tr'))==18]
    thresholds,rates=[np.asarray(a,float) for a in schedule(table)]
    for group in ('SWING-01','SWING-TIER','SWING-TIER-ALL'):
        root=MAIN.parent/group
        ids=set(pack(root/'curves.json.gz'))
        rows=[];reconciled=defaultdict(float)
        for row in pack(root/'accounts.json.gz'):
            ident=row['id']
            if ident not in ids:continue
            a,tf,rule=row['asset'],row['timeframe'],row['rule']
            b,d,weights,m,ix=market(a,tf);lo,hi=map(date.fromisoformat,(row['start'],row['end']))
            dt=stamps(lo,hi);flow=np.array([row['monthly'] if j and v.day==1 else 0. for j,v in enumerate(dt)])
            cap=row['cap'];fee=row['cost'];amount=row['initial']
            if group=='SWING-01' and m is None:
                _,v,_,_=equity(a,b,weights[rule],lo,hi,amount,flow,fee,False)
            elif group=='SWING-01':
                _,v,_,_=crypto(a,m,b,ix,weights[rule],lo,hi,amount,flow,cap,fee,False)
            else:v,_,_,_=replay(m,b,ix,weights[rule],amount,flow,lo,hi,cap,a,fee=='stress',thresholds,rates)
            if not np.isclose(v[-1,0],row['final'],rtol=1e-10,atol=1e-6):raise ValueError(('Archive change',ident))
            ph=regimes(d,dt)
            fees=np.diff(v[:,7],prepend=0.)
            exec_or_fx=np.diff(v[:,8],prepend=0.)
            slippage=np.diff(v[:,9],prepend=0.) if m is not None else None
            financing=holding_fees(b,v[:,3],dt) if a=='GOLD_ETC' else np.zeros(len(dt))
            debit=fees+exec_or_fx+financing
            over=np.diff(v[:,13],prepend=0.)
            fills=np.diff(v[:,10],prepend=0.).astype(int)
            closing_delta=np.diff(v[:,11],prepend=0.)
            series={'exchange_or_broker_fee':fees,'modeled_execution_charge':exec_or_fx if m is not None else None,
                'fx_conversion_charge':exec_or_fx if a=='GOLD_ETC' else None,'financing_or_custody':financing,
                'charged_total':debit,'signed_slippage_vs_reference':slippage,'change_in_open_liquidation_reserve':closing_delta,
                'gross_traded_usd':over,'fills':fills}
            windows={}
            for phase,k in [('bull',1),('bear',-1),('sideways',0)]:
                pick=ph==k
                windows[phase]={name:None if arr is None else int(arr[pick].sum()) if name=='fills' else float(arr[pick].sum()) for name,arr in series.items()}
                windows[phase]['days']=int(pick.sum())
                if windows[phase]['fills']!=row['regimes'][phase]['fills']:raise ValueError('Execution regime mismatch')
            reported={'exchange_or_broker_fee':row['fees'],'modeled_execution_charge':row['spread'] if m is not None else None,
                'fx_conversion_charge':row.get('fx_cost') if a=='GOLD_ETC' else None,'financing_or_custody':row['financing'],
                'charged_total':row['fees']+(row.get('fx_cost') or 0.)+(row['spread'] or 0.)+row['financing'],
                'signed_slippage_vs_reference':row['slippage'],'change_in_open_liquidation_reserve':row['reserve'],'gross_traded_usd':row['turnover'],'fills':row['orders']}
            for name,ref in reported.items():
                if ref is None:continue
                delta=abs(sum(s[name] for s in windows.values())-ref)
                reconciled[name]=max(reconciled[name],delta)
                if delta>1e-5+abs(ref)*1e-9:raise ArithmeticError((ident,name,delta))
            rows.append(dict(id=ident,phases=windows,book_total=reported))
        if len(rows)!=len(ids):raise ValueError('Curve coverage incomplete')
        save(root/'costi-regimi.json.gz',dict(definition='Regime determined strictly from 126 prior native daily closes. USD charged_total = exchange/broker fee + modeled execution allowance (crypto) or FX charge (ETC) + realized custody. Signed slippage versus previous contiguous minute close changes realized fill prices and is separate; it must not be added to performance twice. Open liquidation reserve is a valuation estimate and its change is reported separately. Equity market quotes at execution and separate stock spreads are unavailable, so signed slippage and split-out spread there are null. Counts are actual child fills. The sample covers every publicly exported curve of this campaign.',rows=rows,max_reconciliation_error_usd_or_count=dict(reconciled)))
        print(group,len(rows),dict(reconciled),flush=True)


if __name__=='__main__':main()
