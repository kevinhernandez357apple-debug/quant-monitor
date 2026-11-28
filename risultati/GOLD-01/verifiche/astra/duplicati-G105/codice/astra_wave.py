"""GOLD-01, ciclo Astra. Spazio prespecificato di 40 prove, controlli appaiati e riserve."""
from datetime import date, timedelta

import numpy as np

from . import next_batch, signals, wave_trend
from .signals import D, H, daily_view, lag, roll

TICK = .001
EPOCH = date(1970, 1, 1)
SOURCE = "Griglia H1 XAU/USD HistData congelata; midpoint per i segnali, bid/ask osservati per gli eseguiti."
SIZING = "Conto unico USD, once intere, target sul NAV liquidabile e limite di ingresso 1×."
COSTS = "Sei scenari GOLD-01, medesimi flussi e prezzi eseguibili dei due conti."
CRITERION = "TWR in ciascun anno completo 2011–2025, saldo con versamenti, DD giornaliero massimo 35%, copertura e rischio come da protocollo."
DAILY = ("D1 UTC feriale con almeno 12 H1 osservate. Decisione alla mezzanotte successiva, "
         "esecuzione GOLD sulla prima apertura feriale ammissibile. Target positivi validi 72 ore dalla prima data feriale; "
         "flat in attesa della prima opportunità. Si ripetono anche i target uguali a ogni revisione.")
FAMILIES = {"A":"Trend e persistenza","B":"Breakout e continuazione","C":"Ritorno alla media",
            "D":"Intraday e sessioni","H":"Modelli predittivi","I":"PAC e allocazione"}
# Ogni riga registra un confronto economico, non una nuova ipotesi per ogni punto della griglia.
RULES = {
    "G099": ("A","H","Sensibilità della media G088 a finestra, soglia e fase",
             "Verificare se la previsione media su blocchi disgiunti sopravvive a piccole variazioni della specifica.",
             "G088-01 è il controllo identico salvo una sola perturbazione. La stessa previsione è momentum a medio termine.",
             "Long se la media degli ultimi n log-rendimenti a cinque sedute disgiunti supera la soglia. L’ultimo blocco termina cinque sedute prima dell’indice i. Prima revisione i=20+5n+5+phase, poi ogni cinque D1.",
             "Flat nelle revisioni con media uguale o inferiore alla soglia.", DAILY, ("G088-01-LF",)),
    "G100": ("B","I","Tetto di volatilità sui target G074 e G077",
             "Ridimensionare l’esposizione quando aumenta la variabilità potrebbe migliorare la distribuzione degli eccessi annuali.",
             "Il segnale e le sue opportunità rimangono quelli di G074 o G077. G068 dimensiona direttamente sull’inverso della volatilità.",
             "Moltiplicare il peso originario per min(1, vol_obiettivo / (std_pop degli ultimi n rendimenti log D1 disponibili × radice di 252)). Con volatilità zero mantenere il peso originale. In assenza di n rendimenti non emettere un target.",
             "Aggiornare il peso soltanto alle revisioni originarie. Un segnale flat impone zero.",
             "G074 a ciascuna D1 originaria; G077 alla prima H1 feriale osservata del mese, usando l’ultima D1 conclusa. Si conservano decision_time e scadenze del padre.",
             ("G074-01-LF","G077-01-LF","G068-01-LF")),
    "G101": ("C","A","Mediana dei rendimenti su revisioni periodiche",
             "La direzione tipica delle variazioni può avere un contenuto diverso dal rendimento medio dominato da poche sedute.",
             "G006 usa un conteggio di segni e un filtro di momentum. Su 63 osservazioni senza zeri il segno della mediana coincide con la maggioranza dei segni. Il controllo appaiato usa la media con identica finestra e calendario.",
             "Long se la mediana degli ultimi n rendimenti logaritmici D1 disponibili è strettamente positiva. Mediana standard, media dei due centrali per n pari.",
             "Flat se la statistica è nulla o negativa; mantenere il target fino alla revisione successiva.",
             "Revisione il lunedì 00:00 UTC o il primo giorno lun–ven del mese alle 00:00 UTC. Ultima D1 disponibile prima del confine. Se mancano quotazioni attendere la prima H1 feriale osservata nel periodo; alla nuova settimana/mese ricalcolare dalla nuova informazione.",
             ("G006-01-LF","G003-01-LF")),
    "G102": ("D","B","Rottura del quantile delle chiusure",
             "Superare un quantile delle chiusure può filtrare meglio di massimi determinati da un singolo estremo.",
             "G009 osserva massimi/minimi OHLC, G085 aggiunge contrazione. Qui le soglie comprendono soltanto chiusure antecedenti.",
             "Dopo n chiusure precedenti, long per close > quantile q della finestra [i-n,i); usare interpolazione lineare.",
             "Flat per close < mediana della stessa finestra; conservare lo stato sulle uguaglianze e nella fascia.", DAILY,
             ("G009-01-LF","G085-01-LF")),
    "G103": ("E","C","Sconfinamento sotto mediana e MAD",
             "La deviazione assoluta mediana può identificare scostamenti temporanei anche con precedenti valori estremi.",
             "G017 usa media e deviazione standard con sizing e stop ATR. Il controllo STD appaiato isola lo stimatore con identica finestra, soglia e calendario e uguale sizing senza stop.",
             "Long se il close è strettamente sotto la mediana delle n chiusure precedenti di z volte 1,4826 × MAD. Con scala nulla nessun ingresso.",
             "Flat al primo close almeno pari alla mediana mobile delle n chiusure precedenti oppure alla quinta D1 dopo il segnale. Non riaprire sulla stessa decisione di uscita.", DAILY,
             ("G017-01-LF","G017-02-LF")),
    "G104": ("F","D","Rifiuto dei minimi nella H1 londinese delle 13",
             "Una chiusura vicino al massimo dopo il rifiuto di nuovi minimi e una mattina in calo può anticipare un rimbalzo entro poche ore.",
             "G022 opera sullo scostamento dal prezzo di sessione, G031 sul tratto londinese iniziale. Qui contano la geometria della H1 13–14 e la direzione 08–13.",
             "Lun–ven, 08–13 rendimento negativo fra open delle 08 e open delle 13. Richieste tutte le sei H1 08…13 Londra, entrambe le estremità di ognuna entro 120 secondi. Ombra bassa=min(open,close)-low ≥ multiplo × max(tick 0,001, |close-open|), range positivo, close ≥ low+0,75×range. Ingresso dopo le 14 locali alla successiva apertura effettiva strettamente successiva.",
             "Contare dall’H1 di esecuzione n barre osservate con ultimo tick negli ultimi due minuti. Alla chiusura della n-esima decidere flat e attendere la prima apertura eseguibile strettamente successiva; le ore mancanti non contano.",
             "H1 Europe/London con DST IANA; nessun ordine intrabar.", ("G022-01-LF","G031-01-LF")),
    "G105": ("G","I","Durata della fase sotto il massimo mobile",
             "La durata di un arretramento può giustificare una riduzione di esposizione diversa da quella basata sulla sua profondità.",
             "G069 riduce a soglie di profondità e recupera a una distanza percentuale. Qui si isolano durata consecutiva e recupero di un riferimento congelato.",
             "Stato iniziale 100% dall’inizio del segnale. Ogni D1 dopo n chiusure osservate usa il massimo delle precedenti n esclusa la corrente. Conta chiusure consecutive strettamente inferiori al rispettivo massimo mobile; una chiusura uguale o superiore azzera il contatore. Alla soglia riduci al 50% e memorizza il massimo di riferimento di quel giorno.",
             "Mantieni 50% fino alla prima chiusura almeno pari al massimo memorizzato anche se successivamente esce dalla finestra. Al recupero ripristina 100%, azzera il contatore e riprendi i confronti mobili dal giorno seguente.", DAILY,
             ("G069-01-LF",)),
    "G106": ("H","I","Bande di non intervento sulla tattica G070",
             "Una fascia attorno al peso richiesto può contenere gli attriti da piccole variazioni di peso effettivo.",
             "Stesso segnale ed esatto calendario G070, cambio della sola politica di esecuzione rispetto al padre con identico nucleo.",
             "Peso originale nucleo+(1−nucleo)×I(SMA20>SMA100). A ciascuna opportunità del padre il motore verifica la distanza assoluta tra peso effettivo e richiesto. Riporta al target solo oltre la banda assoluta in punti di peso.",
             "G070 ritorna al nucleo quando cessa il trend. Si applica la stessa banda. I vincoli di rischio e le liquidazioni rimangono prioritari.",
             "Calendario e warm-up di G070. Valutazione al momento dell’ordine nel motore sulla posizione del singolo scenario.",
             ("G070-01-LF","G070-02-LF")),
}
BATCH_GROUPS = ("AABCDEFG","ABBCDEFH","AABCDEGH","ABBCDFGH","AABBEFGH")
GROUP_CARDS = {v[0]:k for k,v in RULES.items()}


def cards():
    return [dict(id=card,card=card,research_group=group,family=family,family_title=FAMILIES[family],
                 title=title,hypothesis=hypothesis,difference=difference,entry=entry,exit=exit_rule,
                 calendar=calendar,rule=" ".join((entry,exit_rule,calendar)),controls=list(controls),
                 data=SOURCE,sizing=SIZING,costs=COSTS,criterion=CRITERION,dependencies=["H1 XAUUSD sorgente congelata"],
                 timeframe="H1" if group=="F" else "D1",direction="LF",extension=True,status="pending",reason="",
                 next_step="Misurare eccesso annuale, anni sfavorevoli, costi e drawdown contro il controllo appaiato nei sei scenari.")
            for card,(group,family,title,hypothesis,difference,entry,exit_rule,calendar,controls) in RULES.items()]


def _settings():
    mean=dict(model="mean",observations=32,horizon=5,embargo=5,ridge=8.,threshold=.001,phase=0)
    return {
        "A":[dict(mean,**change) for change in (dict(observations=24),dict(observations=48),dict(threshold=.0005),
                                               dict(threshold=.0015),*(dict(phase=n) for n in (1,2,3,4)))],
        "B":[dict(parent=parent,vol_target=target,vol_window=n) for n in (20,60) for target in (.10,.15) for parent in ("G074","G077")],
        "C":[dict(window=n,frequency=freq,statistic="median") for n in (63,126) for freq in ("weekly","monthly")],
        "D":[dict(window=n,quantile=q) for n in (60,120) for q in (.90,.95)],
        "E":[dict(window=n,z=z,statistic="mad",holding=5) for n in (20,60) for z in (2,3)],
        "F":[dict(wick=k,holding=h) for k in (2,3) for h in (2,4)],
        "G":[dict(window=n,duration=d) for n in (63,126) for d in (20,40)],
        "H":[dict(core=c,band=b) for c in (.50,.75) for b in (.05,.10)],
    }


def _paired(group, params, number):
    if group=="B":
        return params["parent"]+"-01-LF"
    if group=="C":
        return f"G101-CTRL-MEAN-{number:02}-LF"
    if group=="E":
        return f"G103-CTRL-STD-{number:02}-LF"
    if group=="H":
        return "G070-01-LF" if params["core"]==.75 else "G070-02-LF"
    return RULES[GROUP_CARDS[group]][-1][0]


def configs():
    grid=_settings()
    registry={c["research_group"]:c for c in cards()}
    used={g:0 for g in grid}
    rows=[]
    for batch,sequence in enumerate(BATCH_GROUPS,1):
        for group in sequence:
            i=used[group]
            used[group]+=1
            cfg=registry[group]
            p=grid[group][i]
            alias=f"{cfg['card']}-{i+1:02}-LF"
            kind=("execution_variant" if group=="H" else "new_hypothesis" if group in "FG" and i==0 else "variant")
            row=dict(cfg,id=alias,params=p,research_kind=kind,research_batch=batch,
                     paired_control=_paired(group,p,i+1),priority=500+len(rows))
            if group=="H":
                row["rebalance_band"]=p["band"]
            rows.append(row)
    return rows


def paired_controls():
    """Controlli aggiuntivi separati dal ciclo 40, disponibili prima della simulazione."""
    rows=[]
    for c in configs():
        group=c["research_group"]
        if group not in ("C","E"):
            continue
        statistic="mean" if group=="C" else "std"
        description=("Alla stessa revisione usa la media aritmetica degli stessi rendimenti log, long se positiva."
                     if group=="C" else
                     "Ingresso sotto media delle precedenti n chiusure meno z deviazioni standard di popolazione. Nessun ingresso a scala nulla. Uscita al recupero della media mobile precedente o alla quinta D1.")
        p=dict(c["params"],statistic=statistic)
        rows.append(dict(c,id=c["paired_control"],title="Controllo "+statistic+" di "+c["id"],params=p,
                         entry=description,exit=c["exit"] if group=="C" else description,
                         rule=description+" "+c["calendar"],research_kind="diagnostic",controls=[c["id"]],
                         paired_control=c["id"],priority=600+len(rows)))
    return rows


def reserve_configs():
    """Proposte sostitutive già definite, ammesse dopo una duplicazione economica verificata."""
    tweaks={"A":dict(threshold=.002),"B":dict(vol_target=.125),"C":dict(window=84),
            "D":dict(quantile=.85),"E":dict(z=2.5),"F":dict(wick=2.5),
            "G":dict(duration=30),"H":dict(band=.075)}
    first={c["research_group"]:c for c in configs() if c["id"].endswith("-01-LF")}
    out=[]
    for group,extra in tweaks.items():
        c=first[group]
        p=dict(c["params"],**extra)
        if group=="A":
            p["observations"]=32
        row=dict(c,id=c["card"]+"-RES-01-LF",params=p,research_kind="reserve_variant",priority=650+len(out),
                 paired_control=c["id"],next_step="Sostituzione soltanto in caso di duplicato economico verificato nel gruppo.")
        if group=="H":
            row["rebalance_band"]=p["band"]
        out.append(row)
    reference=first["G"]
    # Due calendari del ciclo G coincidono con altrettanti calendari G nel
    # periodo finanziato. Queste specifiche sono congelate prima dei loro P&L.
    out.append(dict(reference,id="G105-RES-02-LF",params=dict(window=63,duration=10),priority=658,
                    research_kind="reserve_variant",paired_control=reference["id"],
                    next_step="Confrontare durata 10 vs 20 sullo stesso riferimento mobile."))
    entry=("Memorizzare il massimo delle precedenti 126 D1 al primo close sotto quel livello. "
           "Da allora il riferimento resta fisso. Contare ogni D1 consecutiva sotto lo stesso riferimento; "
           "al ventesimo close ridurre dal 100% al 50%.")
    exit_rule=("Al primo close che raggiunge il massimo memorizzato, anche prima della riduzione, "
               "azzerare il contatore, dimenticare il riferimento e mantenere o ripristinare il 100%.")
    out.append(dict(reference,id="G105-RES-03-LF",params=dict(window=126,duration=20,anchor_at_start=True),priority=659,
                    entry=entry,exit=exit_rule,rule=" ".join((entry,exit_rule,DAILY)),
                    difference="G105 blocca il massimo alla riduzione; questa riserva lo blocca al primo arretramento.",
                    research_kind="reserve_variant",paired_control="G105-03-LF",
                    next_step="Misurare l’effetto del congelamento anticipato del massimo."))
    return out


def _daily_orders(hours,days,targets):
    weekday_hours=hours[(hours//D+3)%7<5]
    orders={}
    for i in np.flatnonzero(np.isfinite(targets)):
        decision=int(days[i]+1)*D
        eligible=decision
        while (eligible//D+3)%7>=5:
            eligible+=D
        j=np.searchsorted(weekday_hours,eligible)
        if j==len(weekday_hours):
            break
        opening=int(weekday_hours[j])
        target=float(targets[i])
        order=dict(target=target,style="target",decision_time=decision)
        if target>0:
            if opening>=eligible+72*H:
                continue
            order["valid_until"]=eligible+72*H-.001
        orders[opening]=order
    return orders


def _parent_orders(bars,card,p):
    return signals.build_orders(bars,dict(card=card,params=p,direction="LF",timeframe="D1"))


def _risk_overlay(bars,p):
    parent=p["parent"]
    params=next_batch.REGISTRY[parent][5] if parent=="G077" else {}
    orders=_parent_orders(bars,parent,params)
    _,_,days,_,_,_,close=daily_view(bars)
    returns=np.diff(np.log(close),prepend=np.nan)
    vol=roll(returns,p["vol_window"],np.std)*np.sqrt(252.)
    result={}
    for hour,order in orders.items():
        i=np.searchsorted(days+1,order["decision_time"]//D,side="right")-1
        if i<0 or not np.isfinite(vol[i]):
            continue
        factor=min(1.,p["vol_target"]/vol[i]) if vol[i]>0 else 1.
        result[hour]=dict(order,target=order["target"]*factor)
    return result


def _period_orders(hours,days,targets,frequency):
    rows={}
    previous=None
    _,first=np.unique(hours//D,return_index=True)
    for k in first:
        hour=int(hours[k])
        current=EPOCH+timedelta(days=hour//D)
        if current.weekday()>=5:
            continue
        if frequency=="weekly":
            beginning=current-timedelta(days=current.weekday())
        else:
            beginning=current.replace(day=1)
            if beginning.weekday()>=5:
                beginning+=timedelta(days=7-beginning.weekday())
        if beginning==previous:
            continue
        previous=beginning
        boundary=(beginning-EPOCH).days
        i=np.searchsorted(days,boundary)-1
        if i>=0 and np.isfinite(targets[i]):
            # The review is known at the scheduled boundary. An unfilled older
            # decision must not spill into a later review period.
            end=(beginning+timedelta(days=7) if frequency=="weekly"
                 else (beginning.replace(day=28)+timedelta(days=4)).replace(day=1))
            rows[hour]=dict(target=float(targets[i]),style="target",decision_time=boundary*D,
                            valid_until=(end-EPOCH).days*D-.001)
    return rows


def _targets(card,close,p):
    if card=="G099":
        target=np.full(len(close),np.nan)
        first=20+p["observations"]*p["horizon"]+p["embargo"]+p["phase"]
        for i in range(first,len(close),p["horizon"]):
            target[i]=float(wave_trend._fit_five_day(close,None,i,p)>p["threshold"])
        return target
    n=p["window"]
    if card=="G101":
        returns=np.diff(np.log(close),prepend=np.nan)
        stat=np.mean if p["statistic"]=="mean" else np.median
        score=roll(returns,n,stat)
        return np.where(np.isfinite(score),(score>0).astype(float),np.nan)
    if card=="G102":
        high=lag(roll(close,n,lambda x,axis: np.quantile(x,p["quantile"],axis=axis,method="linear")))
        lower=lag(roll(close,n,np.median))
        targets=signals.change_positions(close>high,close<lower)
    elif card=="G103":
        if p["statistic"]=="mad":
            center=lag(roll(close,n,np.median))
            scale=lag(roll(close,n,lambda x,axis: 1.4826*np.median(abs(x-np.median(x,axis=axis,keepdims=True)),axis=axis)))
        else:
            center=lag(roll(close,n,np.mean))
            scale=lag(roll(close,n,np.std))
        targets=signals.timed((scale>0)&(close<center-p["z"]*scale),close>=center,p["holding"])
    elif card=="G105":
        upper=lag(roll(close,n,np.max))
        targets=np.ones(len(close))
        count=0
        locked=None
        if p.get("anchor_at_start"):
            for i in range(n,len(close)):
                if locked is None and close[i]<upper[i]:
                    locked=upper[i]
                if locked is not None:
                    if close[i]>=locked:
                        locked=None
                        count=0
                    else:
                        count+=1
                targets[i]=.5 if count>=p["duration"] else 1.
            return targets
        for i in range(n,len(close)):
            if locked is not None:
                if close[i]>=locked:
                    locked=None
                    count=0
            elif close[i]<upper[i]:
                count+=1
                if count>=p["duration"]:
                    locked=upper[i]
            else:
                count=0
            targets[i]=1. if locked is None else .5
        return targets
    else:
        raise ValueError(f"Scheda D1 sconosciuta: {card}")
    targets[:n]=np.nan
    return targets


def _rejection(bars,p):
    hours=np.asarray(bars["time"])
    if not len(hours):
        return {}
    first=bars["first_tick_utc"]
    last=bars["last_tick_utc"]
    opens,highs,lows,closes=[(bars["bid_"+key]+bars["ask_"+key])/2 for key in ("open","high","low","close")]
    fields=signals.calendar_fields(int(hours[0]),int(hours[-1]),"Europe/London")[(hours-hours[0])//H]
    fresh_open=(first-hours<=120)
    fresh_close=(hours+H-last<=120)
    complete=np.flatnonzero(fresh_close)
    orders={}
    for i in np.flatnonzero((fields[:,1]<5)&(fields[:,2]==13)):
        start=i-5
        if start<0 or hours[i]-hours[start]!=5*H or not (fresh_open[start:i+1]&fresh_close[start:i+1]).all():
            continue
        body=abs(closes[i]-opens[i])
        wick=min(opens[i],closes[i])-lows[i]
        span=highs[i]-lows[i]
        if (opens[i]>=opens[start] or span<=0 or wick<p["wick"]*max(TICK,body)
            or closes[i]<lows[i]+.75*span):
            continue
        decision=int(hours[i]+H)
        entry_index=int(np.searchsorted(first,decision,side="right"))
        if entry_index==len(hours):
            continue
        orders[int(hours[entry_index])]=dict(target=1.,style="target",decision_time=decision)
        last_required=np.searchsorted(complete,entry_index)+p["holding"]-1
        if last_required>=len(complete):
            continue
        flat_at=int(hours[complete[last_required]]+H)
        exit_index=int(np.searchsorted(first,flat_at,side="right"))
        if exit_index<len(hours):
            orders[int(hours[exit_index])]=dict(target=0.,style="target",decision_time=flat_at)
    return orders


def build_orders(bars,config):
    card=config["card"]
    p=config["params"]
    if card=="G100":
        return _risk_overlay(bars,p)
    if card=="G104":
        return _rejection(bars,p)
    if card=="G106":
        return _parent_orders(bars,"G070",{"core":p["core"]})
    hours,_,days,_,_,_,close=daily_view(bars)
    if not len(days):
        return {}
    target=_targets(card,close,p)
    if card=="G101":
        return _period_orders(hours,days,target,p["frequency"])
    return _daily_orders(hours,days,target)
