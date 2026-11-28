"""G095–G098. Quattro meccanismi registrati prima degli esiti del lotto G083–G094."""
from collections import deque
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np

from .signals import D, H, calendar_fields, daily_view, lag, roll

LONDON = ZoneInfo("Europe/London")
NEW_YORK = ZoneInfo("America/New_York")
FAMILIES = {"D":"Intraday e sessioni","E":"Regimi","B":"Breakout e continuazione","C":"Ritorno alla media"}
RULES = {
    "G095": ("D","Rendimento notturno per ora contro seduta londinese",
        "Se l'apprezzamento si concentra fuori dall'orario di Londra, l'esposizione selettiva può conservarne il contributo.",
        "G029 e G080 trasferiscono il segnale alla sessione successiva. Qui si confrontano medie di due segmenti su 20 giorni e si negozia il solo overnight.",
        "Lun–gio alle 16 Londra, considera le ultime 20 coppie entro 45 giorni. Ciascuna confronta il prezzo alle 08 con la chiusura delle 16 del giorno civile precedente e con la chiusura delle 16 di oggi. Richiede le otto H1 08–16 odierne e le due quote di confine entro due minuti. Se il log rendimento medio overnight è positivo e, diviso per 16, maggiore del log rendimento medio diurno diviso per 8, long entro le 17.",
        "Ordine di uscita previsto alle 08 locali del giorno seguente, prima quotazione disponibile; nessun weekend intenzionale.",
        "H1",["G029-01-LF","G031-01-LF","G080-01-LF"],dict(pairs=20,max_days=45)),
    "G096": ("E","Riduzione prima della chiusura settimanale secondo il rischio del gap",
        "Il rischio di repricing durante la chiusura può richiedere una frazione di rischio diversa da quella mantenuta durante la settimana.",
        "G082 prende una posizione weekend a calendario fisso e G068 riduce il rischio per tutta la settimana. Qui solo la frazione detenuta nel weekend risponde ai gap storici osservati.",
        "Alla prima apertura feriale di ogni data locale target 100%. Venerdì alle 15 New York, usa le ultime 13 coppie verificate in 140 giorni. Ogni coppia contiene il gap log effettivo tra l'ultima quotazione H1 venerdì 16 e la prima domenica 18, e la media dei rendimenti log open–close H1 al quadrato nelle ore 09–15 lun–ven della stessa settimana (almeno 15 ore). Peso = min(1,radice(media dei quadrati orari / media dei gap settimanali quadratici)). Se storia insufficiente o denominatore nullo, target 100%. Ultimo tick venerdì e primo domenica richiesti entro due e quindici minuti dal confine locale. Le H1 ordinarie devono avere entrambi gli estremi entro due minuti.",
        "L'ordine del venerdì scade alle 16 New York. Target di ripristino 100% dalle 18 locali della domenica seguente, alla prima quotazione; commissioni e finanziamento maturano secondo il protocollo.",
        "H1",["G082-01-LF","G068-01-LF","G067-04-LF"],dict(weeks=13,max_days=140,min_hours=15)),
    "G097": ("B","Partecipazione oraria alla rottura giornaliera",
        "Una rottura sostenuta per più chiusure orarie della stessa seduta può contenere più informazione di un singolo superamento.",
        "G009 usa un solo close D1 e G078 attende una seconda seduta. Qui si conta quante chiusure H1 hanno superato lo stesso livello fissato prima della seduta.",
        "Prima di una D1 feriale UTC con almeno 12 ore osservate, fissa il massimo H20 delle 20 D1 precedenti. Alla chiusura della seduta richiedi close D1 > H20 e almeno quattro H1 distinte con close midpoint > H20 e ultimo tick entro due minuti dal confine dell'ora. Target 100% alla prossima apertura feriale.",
        "Dopo una chiusura D1 sotto il minimo L10 fissato la seduta precedente, target zero.",
        "D1/H1",["G009-01-LF","G078-01-LF","G076-01-LF"],dict(lookback=20,exit_days=10,hours=4)),
    "G098": ("C","Riassorbimento di tre corpi giornalieri negativi contenuti",
        "Una serie di flussi ribassisti modesti può esaurirsi diversamente da un unico shock.",
        "G020 usa una singola perdita estrema e G036 una seduta shock. Qui contano tre corpi negativi moderati consecutivi, con uscita su riferimento fissato.",
        "Tre D1 feriali consecutive nell'insieme ammesso, massimo sette giorni civili fra la prima e la terza: ogni close deve essere inferiore al proprio open e ogni corpo assoluto inferiore a un ATR14, calcolato sempre prima della singola seduta. Alla terza chiusura long soltanto se il close è sotto l'open della prima. Un ingresso per terna e nessun nuovo ingresso mentre long.",
        "Cash dopo una chiusura che recupera l'open della prima delle tre sedute oppure dopo tre ulteriori sedute ammissibili, prima eventualità.",
        "D1",["G020-01-LF","G036-01-LF","G023-01-LF"],dict(atr=14,run=3,holding=3)),
}


def cards():
    result=[]
    for key,(family,title,idea,difference,entry,exit_rule,frame,controls,_) in RULES.items():
        result.append(dict(id=key,card=key,family=family,family_title=FAMILIES[family],title=title,
                           hypothesis=idea,difference=difference,entry=entry,exit=exit_rule,rule=entry+" "+exit_rule,
                           direction="LF",timeframe=frame,controls=controls.copy(),dependencies=["H1 XAUUSD sorgente congelata"],
                           data="H1 bid/ask HistData XAU/USD congelato; midpoint per le decisioni, primo lato osservabile per le esecuzioni.",
                           sizing="Un conto USD, once intere e esposizione massima all'ingresso di 1×; nessuno stop di prezzo.",
                           costs="Commissioni, spread, slippage e finanziamento nei tre scenari GOLD-01, con 500 e zero USD mensili.",
                           criterion="Superare il PAC oro in ciascuno degli anni completi 2011–2025, saldo finale e drawdown massimo 35% come da protocollo.",
                           extension=True,status="pending",reason="",next_step="Confrontare con i controlli ed esaminare anni, costi ed esposizione."))
    return result


def configs():
    return [dict(row,id=row["card"]+"-01-LF",params=RULES[row["card"]][-1].copy(),priority=410+i)
            for i,row in enumerate(cards())]


def _order(target, decision, expiry=None):
    order=dict(target=float(target),style="target",decision_time=int(decision))
    if expiry is not None:
        order["valid_until"]=float(expiry)-.001
    return order


def _scheduled(orders, hours, target, eligible, decision, expiry=None):
    index=int(np.searchsorted(hours,eligible))
    if index<len(hours) and (expiry is None or hours[index]<expiry):
        orders[int(hours[index])]=_order(target,decision,expiry)


def _london(bars,p):
    hours=bars["time"]
    fields=calendar_fields(int(hours[0]),int(hours[-1]),"Europe/London")[(hours-hours[0])//H]
    opening=(bars["bid_open"]+bars["ask_open"])/2
    close=(bars["bid_close"]+bars["ask_close"])/2
    index_by_time={int(t):i for i,t in enumerate(hours)}
    previous_day=None
    previous_close=None
    observations=deque(maxlen=p["pairs"])
    orders={}
    for i in np.flatnonzero((fields[:,1]<5)&(fields[:,2]==15)):
        hour=int(hours[i]); day,weekday=fields[i,:2]
        if hour+H-bars["last_tick_utc"][i]>120:
            continue
        first=index_by_time.get(hour-7*H)
        complete=(first is not None and i-first==7 and bars["first_tick_utc"][first]-hours[first]<=120)
        if previous_day==day-1 and complete:
            overnight=np.log(opening[first]/previous_close)
            intraday=np.log(close[i]/opening[first])
            observations.append((day,overnight,intraday))
        previous_day,previous_close=day,close[i]
        if (not complete or weekday>=4 or len(observations)<p["pairs"]
                or day-observations[0][0]>p["max_days"]):
            continue
        _,overnight,intraday=np.asarray(observations).T
        if overnight.mean()>0 and overnight.mean()/16>intraday.mean()/8:
            decision=hour+H
            _scheduled(orders,hours,1,decision,decision,decision+H)
            tomorrow=(datetime.fromtimestamp(decision,LONDON)+timedelta(days=1)).replace(hour=8)
            _scheduled(orders,hours,0,int(tomorrow.timestamp()),decision)
    return orders


def _weekend(bars,p):
    hours=bars["time"]
    fields=calendar_fields(int(hours[0]),int(hours[-1]),"America/New_York")[(hours-hours[0])//H]
    opening=(bars["bid_open"]+bars["ask_open"])/2
    close=(bars["bid_close"]+bars["ask_close"])/2
    first=bars["first_tick_utc"]; last=bars["last_tick_utc"]
    history=deque(maxlen=p["weeks"])
    week_start=None
    gap_base=None
    hourly_squares=[]
    orders={}
    # Un target iniziale per ogni seduta feriale, per ripristinare il 100%
    # anche se l'avvio contabile segue il warm-up del generatore.
    prior_day=None
    for i, (ordinal,weekday,clock,_) in enumerate(fields):
        t=int(hours[i])
        monday=int(ordinal-weekday)
        if monday!=week_start:
            hourly_squares=[]
            gap_base=None
            week_start=monday
        if weekday<5 and ordinal!=prior_day:
            orders[t]=_order(1,t-1)
            prior_day=ordinal
        if weekday==4 and clock==15:
            weight=1.
            if len(history)==p["weeks"] and ordinal-history[0][0]<=p["max_days"]:
                _,risk,gap=np.asarray(history).T
                if gap.mean()>0:
                    weight=min(1.,np.sqrt(risk.mean()/gap.mean()))
            orders[t]=_order(weight,t-1,t+H)
            sunday=(datetime.fromtimestamp(t,NEW_YORK)+timedelta(days=2)).replace(hour=18)
            _scheduled(orders,hours,1,int(sunday.timestamp()),t-1)
        if (weekday<5 and 9<=clock<=15 and first[i]-t<=120 and t+H-last[i]<=120):
            hourly_squares.append(np.log(close[i]/opening[i])**2)
        if weekday==4 and clock==16 and t+H-last[i]<=120 and len(hourly_squares)>=p["min_hours"]:
            gap_base=(ordinal,close[i],float(np.mean(hourly_squares)))
        if weekday==6 and clock==18 and gap_base is not None and first[i]-t<=900:
            friday,friday_close,risk=gap_base
            if ordinal-friday==2:
                history.append((ordinal,risk,np.log(opening[i]/friday_close)**2))
    return orders


def _daily(bars, card, p):
    hours,midpoint,days,opening,high,low,close=daily_view(bars)
    weights=np.zeros(len(days))
    if card=="G097":
        upper=lag(roll(high,p["lookback"],np.max))
        lower=lag(roll(low,p["exit_days"],np.min))
        fresh=hours+H-bars["last_tick_utc"]<=120
        long=False
        for i,d in enumerate(days):
            start,end=np.searchsorted(hours,[d*D,(d+1)*D])
            crossings=np.count_nonzero(fresh[start:end] & (midpoint[3][start:end]>upper[i]))
            if close[i]<lower[i]:
                long=False
            elif close[i]>upper[i] and crossings>=p["hours"]:
                long=True
            weights[i]=long
        warmup=p["lookback"]
    else:
        previous=lag(close)
        tr=np.maximum(high-low,np.maximum(abs(high-previous),abs(low-previous)))
        atr=lag(roll(tr,p["atr"],np.mean))
        bodies=opening-close
        negative=(bodies>0)&(bodies<atr)
        start=None
        target=None
        for i in range(p["run"]-1,len(days)):
            begin=i-p["run"]+1
            if start is not None:
                if i-start>=p["holding"] or close[i]>=target:
                    start=None
            elif (days[i]-days[begin]<=7 and negative[begin:i+1].all() and close[i]<opening[begin]):
                start=i
                target=opening[begin]
            weights[i]=start is not None
        warmup=p["atr"]+p["run"]
    orders={}
    weekdays=hours[(hours//D+3)%7<5]
    for i in range(warmup,len(days)):
        decision=int(days[i]+1)*D
        eligible=decision
        while (eligible//D+3)%7>=5:
            eligible+=D
        _scheduled(orders,weekdays,weights[i],eligible,decision,eligible+72*H if weights[i] else None)
    return orders


def build_orders(bars,config):
    card=config["card"]; p=config["params"]
    if card not in RULES or p!=RULES[card][-1]:
        raise ValueError("Regola G095–G098 non preregistrata")
    if card=="G095":
        return _london(bars,p)
    if card=="G096":
        return _weekend(bars,p)
    return _daily(bars,card,p)
