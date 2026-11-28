"""Secondo ciclo successivo ad Astra A–H. Quattro domande, sedici punti prespecificati."""
from datetime import date, timedelta

import numpy as np

from .astra_wave import COSTS, CRITERION, DAILY, SIZING, SOURCE, _daily_orders
from .catalog import FAMILIES
from .signals import D, H, daily_view

EPOCH = date(1970,1,1)
SPECS = {
    "G111": dict(family="H",title="Rendimento di analoghi di mercato con embargo",
        hypothesis="Se l'eccesso G088 è concentrato in pochi anni, conoscere lo stato attuale potrebbe selezionare analoghi più informativi della media non condizionata.",
        difference="G088 usa una media o una ridge. Qui le 48 etichette disgiunte hanno distanza fra stati misurata prima dei loro rendimenti e vengono selezionati k vicini mediante una metrica fissa.",
        entry="Alle revisioni i=265,270,... misurare su 20 log-rendimenti quota positiva, somma con segno divisa per somma assoluta e quota assoluta del movimento maggiore. Denominatore nullo assegna zero ai due rapporti. Distanza euclidea senza adattamento. Scegliere i k vicini fra 48 origini di etichette tutte disgiunte a cinque sedute; ultima etichetta termina i-5. Sulle distanze pari privilegiare l'origine più antica. Target 100% se la media log dei k esiti supera la soglia.",
        exit="Alla revisione successiva target zero se la media è pari o inferiore alla soglia.",calendar=DAILY,
        next_step="Confrontare anni migliorati e concentrazione dell'eccesso con la media G088; perturbare k nella sola griglia registrata.",
        grid=[dict(neighbors=k,threshold=t) for k in (5,11) for t in (0.,.001)]),
    "G112": dict(family="F",title="Persistenza stagionale nella prima o seconda metà del mese",
        hypothesis="La domanda ricorrente in due porzioni del mese potrebbe distinguere esposizioni utili dagli ingressi intraday di G104, che hanno lasciato gran parte del premio dell'oro al PAC.",
        difference="G043 considera il passaggio di mese e G109 il weekday; qui il segnale usa le sole ultime n occorrenze concluse della stessa metà di mese.",
        entry="Dividere il mese UTC in giorni 1–15 e 16–fine. Rendimento di una metà = log(ultima chiusura D1 / ultima chiusura della metà immediatamente precedente); occorrono almeno sei D1 valide in ciascuna delle due metà. Alla frontiera calcolare la frazione strettamente positiva nelle ultime n occorrenze della medesima metà già conclusa. Comprare il 100% se la frazione supera la soglia.",
        exit="Alla frontiera successiva passare flat se la frazione è pari o inferiore alla soglia, o se una delle n osservazioni è mancante. Nessun ordine prima delle n occorrenze di calendario.",
        calendar="00:00 UTC del giorno 1 e 16, primo bordo H1 feriale disponibile strettamente prima della prossima frontiera. Prima esecuzione osservata successiva alla decisione. Scadenza alla prossima frontiera sia per long che per flat. Si ripetono anche i target invariati.",
        next_step="Verificare per ogni metà quante osservazioni di training erano valide e se il vantaggio si conserva nelle due finestre.",
        grid=[dict(months=n,fraction=q) for n in (12,24) for q in (.50,.60)]),
    "G113": dict(family="B",title="Conferma del canale dalla direzione delle H1 pesata per tick",
        hypothesis="G102 ha superato il saldo del PAC in diversi casi, ma ha perso molti anni. L'attività di quotazione nelle ore rialziste potrebbe distinguere una rottura partecipata.",
        difference="Stesso canale 90° percentile e uscita della relativa G102. G097 conta le chiusure oltre un livello. Qui contano le variazioni del midpoint fra apertura e chiusura H1 ponderate per numero di quotazioni, un proxy di attività e non volume scambiato.",
        entry="Target 100% se close > quantile lineare 90% delle precedenti n chiusure e la quota dei tick assegnata a ore crescenti supera la soglia. Conteggiare 1, 1/2 o 0 del numero di tick di ogni H1 secondo corpo del midpoint positivo, pari o negativo. Richiedere almeno 12 H1 con primo e ultimo tick distanti al massimo 120 secondi dai bordi e somma tick positiva.",
        exit="Mantenere la posizione finché la chiusura non scende strettamente sotto la mediana delle n chiusure precedenti. L'assenza della conferma attività impedisce solo un nuovo ingresso. Ripetere il target ogni D1 dopo warm-up.",calendar=DAILY,
        next_step="Confrontare numero di ingressi eliminati, spread di esecuzione e anni persi della G102 appaiata.",
        grid=[dict(window=n,tick_fraction=q) for n in (60,120) for q in (.55,.65)]),
    "G114": dict(family="E",title="Riduzione con variazione discontinua durante sedute negative",
        hypothesis="Le bande di allocazione G106 conservano drawdown elevati. Le variazioni irregolari nelle sedute negative potrebbero giustificare una temporanea riduzione prima di un drawdown prolungato.",
        difference="G091 pesa le code storiche dei rendimenti; questa regola confronta varianza realizzata e variazione bipower nei corpi H1, con sessioni mancanti esplicite.",
        entry="I feriali con meno di 12 H1 si saltano nel calendario D1. Le ultime n D1 ammesse possono essere separate da giorni civili mancanti. Per ogni D1 ammessa usare log(close/open) delle H1 con entrambi i bordi entro 120 s. Richiedere N>=12 H1 e M>=10 coppie adiacenti separate da un'ora. RV=sum(r²); BV=(π/2)(N/M)sum(|r(t)r(t-1)|) su coppie adiacenti valide. Su giorni con somma r<0 attribuire J=max(0,RV-BV), altrimenti zero. Sulle ultime n D1 tutte valide dividere somma J per somma RV (zero se RV nulla). Target 50% se la quota supera la soglia, 100% altrimenti.",
        exit="Ricalcolare il target ogni D1 idonea. Ripristinare il 100% se quota <= soglia. Quando una D1 ammessa ha qualità insufficiente, mantenere le once senza nuovi ordini finché non esce dalla finestra. La misura è un indicatore di discontinuità sensibile al campionamento.",
        calendar=DAILY,next_step="Confrontare il rischio EOD con G091 e con la riduzione G105; misurare quante sedute attivano realmente il taglio.",
        grid=[dict(window=n,jump_fraction=q) for n in (5,10) for q in (.10,.20)]),
}


def configs():
    result=[]
    for rank,(card,s) in enumerate(SPECS.items()):
        for index,params in enumerate(s["grid"]):
            paired={"G111":"G088-01-LF","G112":"G043-01-LF","G114":"G091-01-LF"}.get(card)
            if card=="G113":
                paired="G102-01-LF" if params["window"]==60 else "G102-03-LF"
            batch=17+index//2
            alias=f"{card}-{index+1:02}-LF"
            result.append(dict(card=card,id=alias,family=s["family"],family_title=FAMILIES[s["family"]],
                research_group=card,research_batch=batch,research_kind="new_hypothesis" if index==0 else "variant",
                hypothesis=s["hypothesis"],title=s["title"],difference=s["difference"],entry=s["entry"],exit=s["exit"],
                calendar=s["calendar"],rule=" ".join((s["entry"],s["exit"],s["calendar"])),sizing=SIZING,
                criterion=CRITERION,costs=COSTS,dependencies=["H1 bid/ask XAUUSD e timestamp e tick_count HistData congelati"],
                data=SOURCE,controls=[paired],paired_control=paired,timeframe="D1/H1" if card in ("G113","G114") else "D1",
                direction="LF",params=params.copy(),priority=8000+8*batch+2*rank+index%2,
                extension=True,status="pending",reason="",next_step=s["next_step"]))
    return result


ALLOCATION_PARENTS = {"G115": "G111", "G116": "G112", "G117": "G113", "G118": "G114"}
CORE_WEIGHTS = (.125, .25)


def allocation_configs():
    parents = {row["id"]: row for row in configs() if row["research_batch"] == 17}
    rows = []
    for lot_offset, core in enumerate(CORE_WEIGHTS):
        batch = 19 + lot_offset
        for family_offset, (card, parent_card) in enumerate(ALLOCATION_PARENTS.items()):
            for number in (1, 2):
                parent_id = f"{parent_card}-{number:02}-LF"
                parent = parents[parent_id]
                index = 2 * lot_offset + number
                entry = (f"Alle esatte opportunità di {parent_id}, trasformare il target w del genitore "
                         f"in {core:g} + (1 − {core:g}) × w. Partire liquidi anche durante il warm-up. "
                         "Conservare orario decisionale, scadenze, ripetizioni e quote del genitore.")
                exit_rule = ("A ogni riduzione del genitore mantenere il nucleo calcolato sul NAV del conto. "
                             "In assenza di una decisione del genitore mantenere le once senza ribilanciamento.")
                rows.append(dict(parent, id=f"{card}-{index:02}-LF", card=card, research_group=card,
                                 research_batch=batch, research_kind="variant", paired_control=parent_id,
                                 controls=[parent_id], priority=8000 + 8 * batch + 2 * family_offset + number - 1,
                                 params=dict(parent=parent_id, core=core),
                                 title=f"Nucleo oro del {100 * core:g}% con {parent_id}",
                                 hypothesis="Una quota persistente può ridurre gli anni di rialzo persi dal genitore.",
                                 difference="Varia solo il peso assegnato al segnale disponibile del genitore.",
                                 entry=entry, exit=exit_rule, rule=" ".join((entry, exit_rule, parent["calendar"])),
                                 risk="Il nucleo aumenta l'esposizione in ribasso, il finanziamento e il possibile drawdown.",
                                 next_step="Confrontare ogni nucleo con il proprio genitore e con il PAC nei sei scenari."))
    return rows


def _core_orders(bars, card, params):
    parent_card = ALLOCATION_PARENTS[card]
    allowed_parents = {f"{parent_card}-01-LF", f"{parent_card}-02-LF"}
    if set(params) != {"parent", "core"} or params["parent"] not in allowed_parents or params["core"] not in CORE_WEIGHTS:
        raise ValueError("Nucleo o genitore fuori dal piano G115–G118")
    parent = next(row for row in configs() if row["id"] == params["parent"])
    core = params["core"]
    return {t: dict(order, target=core + (1. - core) * order["target"])
            for t, order in build_orders(bars, parent).items()}


def _neighbors(close,p):
    target=np.full(len(close),np.nan)
    if len(close)<=265:
        return target
    returns=np.diff(np.log(close))
    windows=np.lib.stride_tricks.sliding_window_view(returns,20)
    total=np.abs(windows).sum(axis=1)
    states=np.zeros((len(close),3))
    states[20:,0]=(windows>0).mean(axis=1)
    states[20:,1]=np.divide(windows.sum(axis=1),total,out=np.zeros_like(total),where=total>0)
    states[20:,2]=np.divide(abs(windows).max(axis=1),total,out=np.zeros_like(total),where=total>0)
    for i in range(265,len(close),5):
        origin=i-245+5*np.arange(48)
        distance=((states[origin]-states[i])**2).sum(axis=1)
        use=origin[np.argsort(distance,kind="stable")[:p["neighbors"]]]
        forecast=np.log(close[use+5]/close[use]).mean()
        target[i]=float(forecast>p["threshold"])
    return target


def _half(day):
    d=EPOCH+timedelta(days=int(day))
    return 2*(d.year*12+d.month-1)+int(d.day>=16)


def _boundary(part):
    year,month=divmod(part//2,12)
    return (date(year,month+1,16 if part%2 else 1)-EPOCH).days*D


def _season(t,days,close,p):
    if len(days)==0:
        return {}
    byhalf={}
    for day,value in zip(days,close,strict=True):
        h=_half(day)
        count,_=byhalf.get(h,(0,0.))
        byhalf[h]=count+1,value
    returns={}
    for k,(count,last) in byhalf.items():
        prev=byhalf.get(k-1)
        if count>=6 and prev is not None and prev[0]>=6:
            returns[k]=np.log(last/prev[1])
    hours=t[(t//D+3)%7<5]
    orders={}
    for part in range(_half(t[0]//D)+2*p["months"],_half(t[-1]//D)+1):
        decision=_boundary(part); expiry=_boundary(part+1)
        idx=int(np.searchsorted(hours,decision))
        if idx==len(hours) or hours[idx]>=expiry:
            continue
        previous=[returns.get(k) for k in range(part-2*p["months"],part,2)]
        long=all(x is not None for x in previous) and sum(x>0 for x in previous)/len(previous)>p["fraction"]
        orders[int(hours[idx])]=dict(target=float(long),style="target",decision_time=decision,valid_until=expiry-.001)
    return orders


def _activity(bars,t,mid,days):
    fresh=(bars["first_tick_utc"]-t<=120)&(t+H-bars["last_tick_utc"]<=120)
    fraction=np.full(len(days),np.nan)
    rv=np.full(len(days),np.nan)
    jumps=np.full(len(days),np.nan)
    for j,d in enumerate(days):
        a,b=np.searchsorted(t,[d*D,(d+1)*D])
        valid=np.flatnonzero(fresh[a:b])+a
        if len(valid)<12:
            continue
        counts=bars["ticks"][valid]
        change=mid[3][valid]-mid[0][valid]
        if counts.sum()>0:
            fraction[j]=np.dot(counts,(change>0)+.5*(change==0))/counts.sum()
        adjacent=np.diff(t[valid])==H
        m=int(adjacent.sum())
        if m<10:
            continue
        r=np.log(mid[3][valid]/mid[0][valid])
        rv[j]=r@r
        bv=np.pi/2*len(r)/m*abs(r[1:]*r[:-1])[adjacent].sum()
        jumps[j]=max(0.,rv[j]-bv) if r.sum()<0 else 0.
    return fraction,rv,jumps


def build_orders(bars,config):
    card=config["card"]
    p=config["params"]
    if card in ALLOCATION_PARENTS:
        return _core_orders(bars, card, p)
    if card not in SPECS or p not in SPECS[card]["grid"]:
        raise ValueError("Configurazione G111–G114 fuori griglia")
    periods,mid,days,_,_,_,close=daily_view(bars)
    if card=="G112":
        return _season(periods,days,close,p)
    if card=="G111":
        targets=_neighbors(close,p)
    else:
        fraction,rv,jumps=_activity(bars,periods,mid,days)
        targets=np.full(len(close),np.nan)
        n=p["window"]
        if card=="G113":
            long=False
            for i in range(n,len(days)):
                past=close[i-n:i]
                if close[i]<np.median(past):
                    long=False
                elif close[i]>np.quantile(past,.9) and fraction[i]>p["tick_fraction"]:
                    long=True
                targets[i]=long
        else:
            for i in range(n-1,len(days)):
                s=slice(i-n+1,i+1)
                total=rv[s].sum()
                if np.isfinite(total):
                    share=jumps[s].sum()/total if total>0 else 0.
                    targets[i]=.5 if share>p["jump_fraction"] else 1.
    return _daily_orders(periods,days,targets)
