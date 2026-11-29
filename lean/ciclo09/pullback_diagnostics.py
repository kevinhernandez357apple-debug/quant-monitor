"""Concentration and same-quantity quote timing diagnostics on the frozen original orders."""
from collections import Counter
from math import floor
import numpy as np
from .pullback_audit import PUBLIC,parse,store,PRIVATE,load_grid,src_records,windows
from .pullback_replay import FEE,LOT,MIN,MIN_ORDER


def concentration(series):
    order=sorted(series,reverse=True);profits=sum(v for v in order if v>0)
    return dict(top_1=order[0],top_3=sum(order[:3]),bottom_1=order[-1],bottom_3=sum(order[-3:]),
                top_1_share_all_positive=order[0]/profits if profits else None,
                top_3_share_all_positive=sum(v for v in order[:3] if v>0)/profits if profits else None,
                total_minus_best_one=sum(order[1:]),total_minus_best_three=sum(order[3:]))


def main():
    accounts=parse(PUBLIC/'conti.json.gz');trips=parse(PUBLIC/'round-trips.json.gz');daily=parse(PUBLIC/'giorni.json.gz')
    out={};matched=[]
    for a in accounts:
        k=a['id']
        out[k]=dict(complete=concentration([t['strict_usd'] for t in trips[k] if t['closed']]),
                    calendar_nav=concentration([d['nav_change'] for d in daily[k]]))
    for left,right in windows():
        case=('Bybit','ETH',left,right,'continuous')
        grid=load_grid(src_records(*case[:4]),left,right)
        original=parse(PRIVATE/'runs'/('-'.join(map(str,case))+'-ledgers.json.gz'))
        for capital in [100,1000,10000]:
            key=f'CBBO08|Bybit|ETH|PULL60|{left}|{right}|{capital}|base|continuous'
            contrib=covered=original_value=0.;different=[];t=Counter()
            for stamp,side,q,p,fee,fx,cash,held,r in original[key]:
                i=int((stamp-grid[0,0])//MIN);u=grid[i]
                bbo1=u[12:18];bbo3=u[18:24]
                original_value+=q*p*fx
                if not bbo3[0]:t['missing_3s_quote']+=1;continue
                offer=side==1;liquidity=.10*bbo3[4 if offer else 3]
                q2=floor(min(q,liquidity)/LOT+1e-11)*LOT
                price=bbo3[2 if offer else 1]*(1+side*.0001)
                if min(p,price)*q2<MIN_ORDER or q2<LOT:t['below_minimum']+=1;continue
                if q2+LOT<q:t['reduced_to_common_size']+=1
                # Immediate same-quantity cash change before fee. Buy fees in ETH are
                # the same quantity in both cases; sell fees are proportional to USDT proceeds.
                diff=-side*(price-p)*q2*fx*(1. if offer else 1-FEE)
                covered+=q2*p*fx;contrib+=diff;t['compared']+=1
                different.append(side*(price/p-1)*10000)
            matched.append(dict(id=key,base_fill_count=len(original[key]),qualifications=dict(t),
               strict_same_minute_min_qty_timing_pnl_usd=contrib,common_size_notional_usd=covered,
               original_notional_usd=original_value,coverage=covered/original_value,
               signed_adverse_executable_side_bp_median=float(np.median(different))))
    store(PUBLIC/'diagnostiche.json.gz',dict(concentration=out,matched_price_only=matched))


if __name__=='__main__':main()
