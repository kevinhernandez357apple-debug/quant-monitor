"""Price quote signals, size each OTC ledger from its own cash, and reconcile cash to fills."""
from collections import Counter,defaultdict
from datetime import date,timedelta,timezone,datetime
import math,sys
import numpy as np
from lean.ciclo08.otc_plan import OUT,ROOT,load,save,sha,SPECS
from lean.ciclo08.otc_ticks import collect
from lean.ciclo07.intraday_books import regimes,cfd_benchmark
from lean.ciclo07.intraday_data import exness_hours
from lean.multi04.margin_replay import inputs
from lean.ciclo07 import gold_accounts as gold
from lean.ciclo07.metrics import summarize
from lean.scalp05.paths import EPOCH,DAY,costs,PLAN

def money_book(days,opps,asset,cost,initial,step,states):
    slip,fixed,prop=costs(asset,cost)[:3]
    balance=initial;nav=[];emax=initial;dd_hi=0.;margin=0.;duration=0;excluded=0
    fee=sp=sl=gross=exposure=turnover=0.;ledger=[];phase=defaultdict(lambda:dict(closed=0,gross=0.,fees=0.,spread=0.,slippage=0.,net=0.,exposure_days=0.))
    for d,state in zip(days,states):
        ev=opps.get(d)
        if ev:
            side=ev['side'];p0=ev['price0'];p1=ev['price1']
            qty=int(.50*balance/(p0*(1+prop)+fixed)/step)*step
            if qty:
                charge=qty*(2*fixed+prop*(p0+p1));sc=qty*ev['spread'];lc=2*qty*slip
                mt=qty*side*(ev['mid1']-ev['mid0']);net=qty*side*(p1-p0)-charge
                if abs(net-mt+sc+lc+charge)>1e-6:raise ValueError(('Attribution mismatch',d))
                # Mark-to-close including hypothetical exit cost at the intratrade extrema.
                adverse=balance+qty*ev['worst']-qty*(2*fixed+prop*(2*p0+side*ev['worst']))
                favorable=balance+qty*ev['best']-qty*(2*fixed+prop*(2*p0+side*ev['best']))
                emax=max(emax,favorable);dd_hi=max(dd_hi,1-adverse/emax)
                if adverse<=.025*qty*(p0+side*ev['worst']):raise ValueError(('Maintenance reached',d))
                if balance<.05*qty*p0:raise ValueError(('Initial margin reached',d))
                held=ev['exit']-ev['entry'];duration+=held;fraction=qty*p0/balance*held/DAY
                exposure+=fraction;margin=max(margin,.05*qty*p0/balance)
                balance+=net;fee+=charge;sp+=sc;sl+=lc;gross+=mt;turnover+=qty*(p0+p1)
                bucket=phase[str(state)]
                for k,v in [('closed',1),('gross',mt),('fees',charge),('spread',sc),('slippage',lc),('net',net),('exposure_days',fraction)]:bucket[k]+=v
                ledger.append([str(d),ev['signal'],ev['entry'],ev['exit'],side,qty,p0,p1,mt,charge,sc,lc,net,balance,ev['max_tick_gap_s']])
            else:excluded+=1
        nav.append(balance)
    detail=dict(closed=len(ledger),orders=2*len(ledger),fees=fee,spread=sp,slippage=sl,financing=0.,
            realized=balance-initial,unrealized=0.,gross_mid=gross,charges=fee+sp+sl,
            dd_intratrade_upper=dd_hi,peak_margin_fraction=margin,exposure=exposure/len(days),
            mean_duration_minutes=duration/60000/len(ledger) if ledger else None,excluded_minimum=excluded,
            turnover=turnover,break_even_one_way_bp=1e4*gross/turnover if turnover else None,
            actual_cost_one_way_bp=1e4*(fee+sp+sl)/turnover if turnover else None,execution='timed market orders on full quoted lot')
    return np.array(nav),ledger,detail,phase

def prepare_cal(asset,venue,days,hourly):
    if asset=='XAUUSD':
        cal=gold.calendar_for(venue,str(days[0]),str(days[-1]))
        return np.array([x[3] for x in cal],bool),np.array([x[8] for x in cal]),cal
    ii=np.r_[np.flatnonzero(np.diff(hourly['time']//86400)),len(hourly['time'])-1]
    mids={EPOCH+timedelta(days=int(hourly['time'][i]//86400)):float((hourly['bid_close'][i]+hourly['ask_close'][i])*.5) for i in ii}
    return np.array([d.weekday()<5 and d in mids for d in days]),regimes(days,mids),None

def summarize_book(dates,nav,want,eligible,states,initial,details,book,phase):
    trades=[x[12] for x in book]
    x=summarize(dates,nav,np.zeros(len(nav)),initial,eligible,trades if book else None)
    delta=np.diff(nav,prepend=initial);weeks=defaultdict(lambda:[0,0,0.]);by_day=Counter(z[0] for z in book)
    for i,d in enumerate(dates):
        iso=d.isocalendar();w=f'{iso.year}-W{iso.week:02d}';b=weeks[w]
        b[0]+=int(eligible[i]);b[1]+=by_day[str(d)];b[2]+=float(delta[i])
    usable={w:b for w,b in weeks.items() if b[0]}
    phase_ret={}
    for name in sorted(set(states)):
        mask=states==name;bucket=phase.get(str(name),{})
        phase_ret[str(name)]=dict(days=int(sum(mask&eligible)),net=float(sum(delta[mask])),closed=bucket.get('closed'),
            exposure=bucket.get('exposure_days',0.)/sum(mask) if phase else None,
            **{k:bucket.get(k,0.) if phase else None for k in ['gross','fees','spread','slippage']})
    grid=np.r_[initial,nav];dd=1-grid/np.maximum.accumulate(grid)
    years=len(dates)/365.25;selected=sum(by_day.values());distinct=len(by_day)
    annual={};prior=initial
    for year in sorted(set(d.year for d in dates)):
        end=nav[next(i for i in range(len(dates)-1,-1,-1) if dates[i].year==year)]
        annual[str(year)]=end/prior-1;prior=end
    return dict(final=float(nav[-1]),own_final=float(want[-1]),cash_final=initial,dd=float(dd.max()),cagr=float((nav[-1]/initial)**(1/years)-1),
        own_cagr=float((want[-1]/initial)**(1/years)-1),annual=annual,net_usd=float(nav[-1]-initial),
        excess_own_usd=float(nav[-1]-want[-1]),tail_pnl=x['pnl_after_last_trading_day_usd'],days=x['days'],positive_days=x['positive'],
        negative_days=x['negative'],zero_days=x['zero'],mean_day=x['mean_day_usd'],mean_win_day=x['avg_win_usd'],mean_loss_day=x['avg_loss_usd'],
        worst_day=x['worst_day_usd'],worst_day_date=x['worst_day'],weeks=len(usable),mean_trade=x['mean_closed_trade_usd'],
        traded_days=distinct,zero_trade_days=x['days']-distinct,zero_trade_weeks=sum(not z[1] for z in usable.values()),
        round_trips_per_day=selected/x['days'],round_trips_per_week=selected/len(usable),weekly=usable,regimes=phase_ret,**details)

def run(asset,venue):
    spec=load(OUT/'protocollo.json'); windows=spec['periods']
    if asset=='EURUSD' and venue=='Exness':windows={'matched_replica':windows['matched_replica']}
    hourly=(inputs(asset) if venue=='HistData' else exness_hours(asset)) if asset=='EURUSD' else None
    seen,events,issues=collect(asset,venue,hourly)
    rows=[];curves={};trades={};receipt={}
    for label,win in windows.items():
        first,last=map(date.fromisoformat,win);days=[first+timedelta(days=i) for i in range((last-first).days+1)];ds=list(map(str,days))
        eligible,states,calendar=prepare_cal(asset,venue,days,hourly)
        receipt[label]=dict(first=win[0],last=win[1],eligible=int(sum(eligible)),eligible_with_14utc_quote=sum(bool(el and d in seen) for d,el in zip(days,eligible)))
        for cost in ('base','stress'):
            for initial in (100,1000,10000):
                if asset=='XAUUSD':
                    b,own,_=gold.passive(venue,calendar,initial,0,cost)
                else:
                    own,val,b=cfd_benchmark(days,hourly,asset,cost,initial,np.zeros(len(days)))
                    if not np.array_equal(eligible,val):raise ValueError('Benchmark trading calendar mismatch')
                own=np.asarray(own)
                for rule in (*SPECS,'PAC','CASH'):
                    detail={};book=[];phase={}
                    if rule in SPECS:
                        nav,book,detail,phase=money_book(days,events[rule,cost],asset,cost,initial,PLAN['policies']['costs'][asset]['step'],states)
                        tf=SPECS[rule][0]
                    elif rule=='PAC':
                        nav=own;tf='H1' if asset=='EURUSD' else 'M15'
                        detail=dict(closed=b['closed'],orders=b['orders'],fees=b['fees'],spread=b['spread'],slippage=b['slippage'],
                            financing=b['financing'],realized=b['realized_net'],unrealized=b['unrealized_net'],exposure=b['exposure'],
                            dd_intratrade_upper=b.get('intraday_dd_upper',b.get('dd_intratrade_upper')),peak_margin_fraction=b['peak_margin'],
                            turnover=None,mean_duration_minutes=b.get('mean_holding_minutes'),ending_reserve=b.get('terminal_reserve_usd',b.get('ending_reserve')),
                            gross_mid=None,charges=sum(b[x] for x in ('fees','spread','slippage','financing')))
                    else:
                        nav=np.full(len(days),float(initial));tf='D1'
                        detail=dict(closed=0,orders=0,fees=0.,spread=0.,slippage=0.,financing=0.,realized=0.,unrealized=0.,exposure=0.,dd_intratrade_upper=0.,peak_margin_fraction=0.,turnover=0.,mean_duration_minutes=None,gross_mid=0.,charges=0.)
                    key='|'.join(map(str,[asset,venue,rule,label,initial,cost]))
                    row=dict(id=key,asset=asset,venue=venue,rule=rule,tf=tf,start=win[0],end=win[1],initial=initial,cost=cost,window=label,
                        product='OTC margined CFD gold/USD' if asset=='XAUUSD' else 'OTC EUR/USD margined currency contract',
                        note='Net USD. Active exposure = gross entry notional/equity times holding fraction summed / calendar days. Passive = daily end gross notional/NAV. Intraday DD upper orders favorable/adverse extremes conservatively; fill sizes conditional on BBO availability. Historical samples already observed.',
                        **summarize_book(days,nav,own,eligible,states,initial,detail,book,phase))
                    if rule=='PAC':
                        # Original passive engine reports stops but no transaction timestamps by wallet here.
                        if detail['closed']:
                            for name in ('zero_trade_days','zero_trade_weeks','traded_days','round_trips_per_day','round_trips_per_week','weekly'):row[name]=None
                    if rule in SPECS and abs(row['gross_mid']-row['charges']-row['net_usd'])>1.e-5:raise ValueError(('Gross/net',key))
                    if abs(row['realized']+row['unrealized']-row['net_usd'])>1.e-5:raise ValueError(('Balance',key))
                    if row['days']!=row['positive_days']+row['negative_days']+row['zero_days']:raise ValueError(('Days',key))
                    rows.append(row);curves[key]=dict(dates=ds,nav=nav.round(8).tolist(),own_nav=own.round(8).tolist(),eligible=eligible.tolist())
                    if rule in SPECS:trades[key]=book
        print(label,len(rows),asset,venue,flush=True)
    stem='-'+asset+'-'+venue+'.json.gz'
    for name,obj in [('books',rows),('curves',curves),('fills',trades),('qa',{'coverage':receipt,'nonfilled':issues})]:
        save(CACHE/(name+stem),obj)
CACHE=__import__('pathlib').Path.home()/'.local/share/quant-monitor/ciclo08/otc'
if __name__=='__main__':run(*sys.argv[1:3])
