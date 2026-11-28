"""GOLD-01, lotto misto G077–G082. Protocollo del 28 novembre 2026 congelato
prima di qualsiasi rendimento di queste sei configurazioni. Un solo candidato per
scheda, nessuna ricerca a griglia. Stesso conto, costi, partizioni già consultate e
criterio annuale del protocollo GOLD-01. Test finale prospettico riservato.
"""
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import numpy as np

A = 3600
DAY = 86400
LONDON = ZoneInfo("Europe/London")
NEW_YORK = ZoneInfo("America/New_York")
FAMILIES = {"A":"Trend e persistenza","B":"Breakout e continuazione","C":"Ritorno alla media",
            "D":"Intraday e sessioni","I":"PAC e allocazione","F":"Calendario"}

# Gli ID e le regole sono la registrazione preventiva. Ogni riga identifica anche la
# differenza sostanziale rispetto alle schede G001–076 già studiate.
REGISTRY = {
  "G077": ("A","Momentum a medio termine con settimana esclusa",
     "Il movimento dell’ultima settimana può avere dinamica diversa dalla tendenza a sei mesi.",
     "Una volta al primo feriale osservato del mese, target 100% se la chiusura di cinque sedute prima supera quella di 126 sedute prima, 0% altrimenti. Il riferimento è l’ultima D1 già conclusa. G003 include gli ultimi rendimenti e ribilancia giornalmente.",
     "D1",{"history":126,"skip":5,"rebalance":"monthly"}),
  "G078": ("B","Rottura persistente su un livello fissato",
     "La prosecuzione per una seconda seduta può distinguere una rottura persistente da una effimera.",
     "Chiusura oltre il massimo delle precedenti 55 sedute memorizza livello e close. Entra soltanto se la seduta immediatamente seguente chiude sopra quel livello e sopra il close di rottura. Una conferma fallita può impostare un nuovo setup se è da sola un breakout a 55. Esce sotto il minimo delle precedenti 10 sedute. G009 entra subito, G015 richiede contatto col livello e G076 usa la posizione del close nel range.",
     "D1",{"entry":55,"exit":10,"confirm":1}),
  "G079": ("C","Riassorbimento del gap di manutenzione feriale",
     "Un vuoto negativo al cambio di seduta può essere parzialmente riassorbito nelle ore successive.",
     "Lunedì–giovedì di New York, richiedi ore H1 consecutive osservate nell’archivio con aperture 16 e 18 locali della stessa data e assenza di un’ora osservata intermedia. La prima quotazione delle 18 deve essere entro il minuto 10; le ultime quotazioni delle due ore devono arrivare negli ultimi 120 secondi. Gap di apertura rispetto al close delle 16 almeno −0,10%. Entra long solo se il close delle 18 recupera almeno metà del gap senza aver raggiunto il vecchio close. Ordine dalle 19 alla prima quotazione, con scadenza dopo un’ora. Uscita al primo close H1 che raggiunge il vecchio close o dopo quattro ore dalla conferma. G032 studia riaperture dopo almeno 30 ore, G023 tratta distanze fra chiusure D1.",
     "H1",{"gap_min":.001,"max_hold_hours":4,"recovery":.50}),
  "G080": ("D","Accordo fra le aperture di Londra e New York",
     "Se la forza di entrambe le aperture concorda, la direzione può proseguire nel primo pomeriggio americano.",
     "Feriali. Dalle due H1 08–10 Europe/London e dalle due H1 09–11 America/New_York, ricava ciascun rendimento dall’open midpoint della prima al close midpoint della seconda. Richiedi tutte e quattro le ore della medesima data civile e due rendimenti strettamente positivi. Ordine long dalle 11 locali NY, valido un’ora, chiusura alle 14 NY alla prima quotazione disponibile. Orari separati con DST proprio. G029 e G031 misurano la sola sessione anticipatrice.",
     "H1",{"london_first":8,"ny_first":9,"entry":11,"exit":14}),
  "G081": ("I","Allocazione con fascia di rischio a due soglie",
     "Una fascia di inerzia può limitare il turnover provocato da piccoli cambi della volatilità.",
     "Alla prima seduta disponibile di ciascuna settimana ISO, osserva la volatilità dei 20 log rendimenti D1 già conclusi, deviazione standard popolazione annualizzata con radice di 252. Stato iniziale 50%. Sotto 10% passa a 100% oro, sopra 18% passa a 25%, altrimenti conserva lo stato. Ribilancia al peso corrente una volta a settimana. G068 usa il reciproco della volatilità senza isteresi e G069 commuta sul drawdown.",
     "D1",{"vol_window":20,"low":.10,"high":.18,"min_weight":.25,"initial":.50}),
  "G082": ("F","Esposizione pianificata da venerdì a lunedì",
     "Il rischio di chiusura del mercato durante il fine settimana potrebbe essere compensato da un premio.",
     "Ordine ore 15 venerdì America/New_York, valido solo nell’ora delle 15. Acquisto a target 100% se è disponibile una quotazione. Chiusura dalle 09 del successivo lunedì locale alla prima quotazione disponibile, anche dopo chiusure festive. Calendario e ora di uscita sono noti prima dell’ingresso. G044 apprende il segno dal rendimento dello stesso weekday; G032 reagisce a un gap già realizzato.",
     "H1",{"open_friday":15,"close_monday":9}),
}


def extra_cards():
    return [dict(id=card,card=card,title=title,hypothesis=hypothesis,family=family,
                 family_title=FAMILIES[family],rule=rule,extension=True,
                 dependencies=["H1 XAUUSD sorgente congelata"],status="pending",reason="",
                 next_step="Confronto con PAC oro su tutti gli anni e gli stessi sei scenari.")
            for card,(family,title,hypothesis,rule,tf,params) in REGISTRY.items()]


def extra_configs():
    return [dict(row,id=row["card"]+"-01-LF",direction="LF",params=params.copy(),
                 priority=100+rank,timeframe=tf,
                 sizing="Un conto USD, once intere su XAU/USD, esposizione all’ingresso fino a 1×.")
            for rank,(row,(_,_,_,_,tf,params)) in enumerate(zip(extra_cards(),REGISTRY.values(),strict=True))]


def _order(weight,decision,until=None):
    result=dict(target=float(weight),style="target",decision_time=int(decision))
    if until is not None:
        result["valid_until"]=float(until)-.001
    return result


def _daily_signals(card,params,days,high,low,close):
    target=np.full(len(days),np.nan)
    if card=="G077":
        n,skip=params["history"],params["skip"]
        if len(close)>n:
            target[n:]=(close[n-skip:-skip]>close[:-n]).astype(float)
    elif card=="G078":
        n,exit_n=params["entry"],params["exit"]
        long=False
        pending=None
        for j in range(n,len(days)):
            if long:
                if close[j]<min(low[j-exit_n:j]):
                    long=False
            else:
                confirmed=(pending is not None and close[j]>pending[0] and close[j]>pending[1])
                pending=None
                if confirmed:
                    long=True
                else:
                    level=max(high[j-n:j])
                    if close[j]>level:
                        pending=(level,close[j])
            target[j]=float(long)
    elif card=="G081":
        # Vol is computed daily, regime state is changed only at weekly execution.
        n=params["vol_window"]
        logp=np.log(close)
        for j in range(n,len(days)):
            target[j]=np.std(np.diff(logp[j-n:j+1]))*np.sqrt(252)
    else:
        raise ValueError(card)
    return target


def _daily_orders(bars,card,params):
    from .signals import daily_view
    ts,_,days,_,hi,lo,close=daily_view(bars)
    desired=_daily_signals(card,params,days,hi,lo,close)
    _,first=np.unique(ts//DAY,return_index=True)
    rows={}
    group=None
    weight=params.get("initial",0)
    for k in first:
        hour=int(ts[k]); day=hour//DAY
        if (day+3)%7>=5:
            continue
        j=int(np.searchsorted(days,day)-1)
        if j<0 or not np.isfinite(desired[j]):
            continue
        if card=="G078":
            weight=desired[j]
        else:
            current=datetime.fromtimestamp(hour,ZoneInfo("UTC")).date()
            period=(current.year,current.month) if card=="G077" else current.isocalendar()[:2]
            if period==group:
                continue
            group=period
            if card=="G077":
                weight=desired[j]
            elif desired[j]<params["low"]:
                weight=1.
            elif desired[j]>params["high"]:
                weight=params["min_weight"]
        rows[hour]=_order(weight,(int(days[j])+1)*DAY)
    return rows


def _open_and_close(rows,ts,open_idx,decision,exit_after):
    """Calendar exit placed in advance, also carried over an unquoted holiday."""
    opening=int(ts[open_idx])
    rows[opening]=_order(1,decision,opening+A)
    k=int(np.searchsorted(ts,exit_after))
    if k<len(ts):
        rows[int(ts[k])]=_order(0,decision)


def _maintenance(bars,params,fields):
    ts=bars["time"]
    opening=(bars["bid_open"]+bars["ask_open"])/2
    close=(bars["bid_close"]+bars["ask_close"])/2
    rows={}
    for i in np.flatnonzero((fields[:,1]<4)&(fields[:,2]==18)):
        t=int(ts[i]); decision=t+A
        if (not i or ts[i-1]!=t-2*A or fields[i-1,2]!=16 or fields[i-1,0]!=fields[i,0]
            or bars["first_tick_utc"][i]-t>600 or t+A-bars["last_tick_utc"][i]>120
            or ts[i-1]+A-bars["last_tick_utc"][i-1]>120):
            continue
        prior=close[i-1]
        gap=prior-opening[i]
        if (gap/prior<params["gap_min"] or not
                opening[i]+params["recovery"]*gap <= close[i] < prior):
            continue
        k=i+1
        if k>=len(ts) or ts[k]!=decision:
            continue
        rows[decision]=_order(1,decision,decision+A)
        deadline=decision+params["max_hold_hours"]*A
        # Never use a future close to place an earlier exit; each check is available
        # only after its own H1 closes.
        while k<len(ts) and ts[k]<deadline:
            if close[k]>=prior:
                exit_signal=int(ts[k]+A)
                z=int(np.searchsorted(ts,exit_signal))
                if z<len(ts):
                    rows[int(ts[z])]=_order(0,decision if ts[z]>=deadline else exit_signal)
                break
            k+=1
        else:
            if k<len(ts):
                rows[int(ts[k])]=_order(0,decision)
    return rows


def _intraday_orders(bars,card,params):
    from .signals import calendar_fields
    ts=np.asarray(bars["time"])
    if not len(ts):
        return {}
    idx=(ts-ts[0])//A
    fields=calendar_fields(int(ts[0]),int(ts[-1]),"America/New_York")[idx]
    if card=="G079":
        return _maintenance(bars,params,fields)
    rows={}
    if card=="G082":
        for i in np.flatnonzero((fields[:,1]==4)&(fields[:,2]==params["open_friday"])):
            t=int(ts[i])
            friday=datetime.fromtimestamp(t,NEW_YORK)
            monday=(friday+timedelta(days=3)).replace(hour=params["close_monday"])
            _open_and_close(rows,ts,i,t-1,int(monday.timestamp()))
        return rows
    if card!="G080":
        raise ValueError(card)
    london=calendar_fields(int(ts[0]),int(ts[-1]),"Europe/London")[idx]
    by_ts={int(t):i for i,t in enumerate(ts)}
    open_px=(bars["bid_open"]+bars["ask_open"])/2
    close=(bars["bid_close"]+bars["ask_close"])/2
    london_start={int(d):int(ts[i]) for i,(d,wd,hour,_) in enumerate(london)
                  if wd<5 and hour==params["london_first"]}
    for i in np.flatnonzero((fields[:,1]<5)&(fields[:,2]==params["entry"])):
        t=int(ts[i]); london_t=london_start.get(int(fields[i,0]))
        if london_t is None:
            continue
        ny_t=t-(params["entry"]-params["ny_first"])*A
        keys=(london_t,london_t+A,ny_t,ny_t+A)
        if any(k>=t or k not in by_ts for k in keys):
            continue
        l0,l1,n0,n1=(by_ts[k] for k in keys)
        if close[l1]>open_px[l0] and close[n1]>open_px[n0]:
            _open_and_close(rows,ts,i,t,t+(params["exit"]-params["entry"])*A)
    return rows


def build_extra(bars,config):
    card=config["card"]
    if card not in REGISTRY or config["params"]!=REGISTRY[card][5]:
        raise ValueError("Configurazione GOLD aggiuntiva non registrata")
    if card in ("G077","G078","G081"):
        return _daily_orders(bars,card,config["params"])
    return _intraday_orders(bars,card,config["params"])
