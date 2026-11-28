"""Preregistrazione GOLD-01, schede G089–G094. Decisioni su XAU/USD."""
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import numpy as np


HOUR = 3600
DAY = 86400
LONDON = ZoneInfo("Europe/London")
NY = ZoneInfo("America/New_York")
COSTS = ("Prezzi bid/ask HistData; commissioni, slippage e finanziamento sui due conti "
         "come da protocollo GOLD-01. Tre scenari con versamenti 500 e 0 USD.")
CRITERION = ("2011–2025: TWR superiore al PAC in ciascun anno completo, saldo finale superiore "
             "con versamenti, drawdown massimo 35%, esposizione all’ingresso ≤1×. "
             "Verifiche di copertura, attriti, finanziamento e validazione invariati.")
SIZING = "Un conto in USD, once intere al target netto indicato, tetto 1×, nessuno stop intrabar."
SOURCE = "Quotazioni H1 bid/ask XAU/USD congelate, orari UTC dei primi e ultimi tick."
FAMILIES = {"D":"Intraday e sessioni", "F":"Calendario", "I":"PAC e allocazione"}


@dataclass(frozen=True)
class Rule:
    family: str
    title: str
    hypothesis: str
    difference: str
    entry: str
    exit: str
    params: tuple
    controls: tuple


# Candidato scartato prima dei backtest: aumento massimo 25 punti a settimana in
# G091. L'intero archivio produce lo stesso piano del rientro immediato
# (SHA256 dei segnali 08671b70a258…). La variante qui registrata dimezza invece
# la distanza fra pesi. La deduplicazione usa soltanto i segnali, senza NAV.
RULES = {
    "G089": Rule("D", "Conferma a New York dei livelli londinesi",
        "La reazione di New York a un livello già visibile a Londra può avere persistenza intraday.",
        "G080 usa il segno di due aperture. Qui gli estremi delle tre chiusure H1 londinesi fissano i livelli prima dell’apertura USA.",
        "Feriali, estremi delle chiusure midpoint H1 delle 08, 09, 10 Londra. Alle 11 NY compra se le due H1 USA 09 e 10 confermano la variante. Continuazione: prima chiusura oltre il massimo e seconda ancora più alta. Rientro: prima sotto il minimo e seconda di nuovo fra i due livelli inclusi. Tutte e cinque le barre sono obbligatorie con ultimo tick negli ultimi due minuti.",
        "Flat dalle 14 NY alla prima quotazione osservata; ingresso valido soltanto nell’ora delle 11 NY.",
        ({"pattern":"continuation"}, {"pattern":"reclaim"}),
        ("G080-01-LF","G028-01-LF","G026-01-LF")),
    "G090": Rule("D", "Rientro dopo normalizzazione dello spread a New York",
        "Una discesa durante l’apertura inizialmente poco liquida potrebbe riassorbirsi quando lo spread torna tipico.",
        "G022 e G030 utilizzano soltanto livelli o rendimenti. Qui l’informazione aggiuntiva è lo spread effettivo osservato alla medesima ora locale.",
        "H1 delle 09 NY con primo e ultimo tick entro due minuti dai bordi. Usare le mediane della percentuale di spread di apertura e di chiusura delle 20 precedenti barre 09 ammissibili, tutte entro 45 giorni. Se lo spread iniziale supera il multiplo prescritto della sua mediana, quello finale è al massimo la sua mediana e il midpoint chiude sotto l’open, compra dalle 10 NY.",
        "Ingresso valido nell’ora delle 10 NY, flat dalle 12 NY. Le uscite oltre una chiusura attendono la prima quotazione.",
        ({"spread_multiple":1.25}, {"spread_multiple":1.75}),
        ("G022-01-LF","G030-01-LF")),
    "G091": Rule("I", "Rischio di coda con velocità di rientro",
        "La media delle perdite peggiori può guidare la dimensione della posizione e un rientro graduale può limitare il riacquisto immediato dopo uno shock.",
        "G068 e G081 usano deviazioni standard, G069 la distanza dal massimo. Qui il denominatore è una perdita empirica unilaterale e il limite di rientro è isolato fra le due varianti.",
        "Alla prima H1 feriale di ogni settimana ISO, sulle ultime 100 variazioni percentuali semplici D1 concluse, calcolare la media delle cinque perdite peggiori (perdita minima zero). Peso desiderato min(1, 0,01/perdita), con peso 1 se la perdita è nulla. Dopo il primo target, in fase di rientro acquistare la frazione prefissata della differenza positiva fra il peso richiesto e il precedente peso obiettivo.",
        "Una riduzione di peso scatta integralmente al ribilanciamento. Nuovi acquisti al successivo calo del rischio con velocità piena o dimezzata. Nessun reset annuale.",
        ({"reentry_fraction":1.0},{"reentry_fraction":0.5}), ("G068-01-LF","G081-01-LF","G069-01-LF")),
    "G092": Rule("I","Nucleo oro e tattica di rientro nelle bande",
        "Conservare un nucleo fisso può mantenere l’esposizione all’oro mentre la quota restante acquista rientri confermati.",
        "G070 impiega un incrocio di medie. Qui l’intera quota tattica segue il segnale G018 già registrato con il suo periodo di scadenza.",
        "A ciascun target D1 originario di G018-01-LF assegnare peso netto nucleo + (1−nucleo) × target G018, sullo stesso NAV. G018 compra al rientro dal basso nella banda di due deviazioni.",
        "Al segnale di uscita originale di G018 (centro banda o cinque sedute) il conto torna al peso del nucleo.",
        ({"core":0.50},{"core":0.75}), ("G018-01-LF","G067-02-LF","G067-03-LF","G070-01-LF","G070-02-LF")),
    "G093": Rule("I","Combinazione di rottura e rientro",
        "La continuazione del breakout e il rientro di un estremo possono impegnare il capitale in momenti diversi.",
        "G071 aggrega due segnali di tendenza e un controllo di volatilità; qui i due componenti sono di famiglie opposte e ciascuno è già stato misurato sul medesimo strumento.",
        "Alla decisione di G009-01-LF (rottura 20/10) o G018-01-LF (rientro banda 20) aggiornare il peso netto (1−w)×target G009 + w×target G018 con gli ultimi target disponibili. Stato iniziale delle due componenti zero. Nessun sottoconto.",
        "Ridurre l’esposizione per la quota del componente che esce; tornare cash quando entrambi sono flat. I due pesi sono fissi.",
        ({"reversion_weight":0.25},{"reversion_weight":0.50}), ("G009-01-LF","G018-01-LF","G071-01-LF")),
    "G094": Rule("F","Finestra londinese di fine mese",
        "Un eventuale effetto di fine mese può concentrarsi prima o dopo le 16 londinesi anziché su intere sedute.",
        "G042 e G047 coprono intere sedute. G031 richiede il segno di un rendimento e non seleziona il termine del mese.",
        "Negli ultimi due giorni di lunedì–venerdì del mese civile, compra all’apertura locale di Londra indicata. Il calendario è noto prima della decisione; nessun recupero retroattivo delle festività.",
        "Flat dopo due ore di orologio, alla prima quotazione disponibile. Il nuovo acquisto scade dopo un’ora.",
        ({"entry_london_hour":14},{"entry_london_hour":16}), ("G042-01-LF","G047-01-LF","G031-01-LF")),
}


def cards():
    result = []
    for name, rule in RULES.items():
        result.append(dict(id=name, card=name, title=rule.title, hypothesis=rule.hypothesis,
            family=rule.family, family_title=FAMILIES[rule.family],
            rule=" ".join((rule.entry, rule.exit)), difference=rule.difference, entry=rule.entry,
            exit=rule.exit, sizing=SIZING, data=SOURCE, costs=COSTS, criterion=CRITERION,
            controls=list(rule.controls), dependencies=[SOURCE], extension=True, status="pending", reason="",
            next_step="Confrontare anni, rischio, costi ed esposizione con PAC, componenti e altra variante preregistrata."))
    return result


def configs():
    result = []
    for rank, row in enumerate(cards()):
        for i, params in enumerate(RULES[row["id"]].params, 1):
            result.append(dict(row, id=f"{row['card']}-{i:02}-LF", direction="LF", params=dict(params),
                priority=280+rank+(i-1)*30, timeframe="D1" if row["family"]=="I" else "H1"))
    return result


def _event(weight, decision, deadline=None):
    event = {"target":float(weight), "style":"target", "decision_time":int(decision)}
    if deadline is not None:
        event["valid_until"] = float(deadline) - 0.001
    return event


def _intraday_orders(bars, card, params):
    from .signals import calendar_fields
    hours = np.asarray(bars["time"])
    if not len(hours):
        return {}
    fields = calendar_fields(int(hours[0]), int(hours[-1]), "Europe/London" if card=="G094" else "America/New_York")
    local = fields[(hours-hours[0])//HOUR]
    by_hour = {int(t):i for i,t in enumerate(hours)}
    result = {}

    def schedule(entry, decision, end):
        # Two target orders at pre-defined hours. With no valid tick in the
        # entry window, the buy expires. The flat remains live across gaps.
        if entry not in by_hour:
            return
        result[entry] = _event(1, decision, entry+HOUR)
        k = np.searchsorted(hours, end)
        if k < len(hours):
            result[int(hours[k])] = _event(0, decision)

    if card == "G094":
        for i in np.flatnonzero((local[:,1]<5) & (local[:,2]==params["entry_london_hour"])):
            opening=int(hours[i])
            today=datetime.fromtimestamp(opening,LONDON).date()
            second=today
            for _ in range(2):
                second+=timedelta(days=1)
                while second.weekday()>4:
                    second+=timedelta(days=1)
            if second.month != today.month:
                schedule(opening,opening-1,opening+2*HOUR)
        return result

    mid_close = (np.asarray(bars["ask_close"])+bars["bid_close"])/2
    last = np.asarray(bars["last_tick_utc"])
    fresh_close = last >= hours+HOUR-120
    if card == "G089":
        for i in np.flatnonzero((local[:,1]<5) & (local[:,2]==10)):
            ny10=int(hours[i])
            london8=datetime.fromtimestamp(ny10,NY).astimezone(LONDON).replace(hour=8,minute=0,second=0,microsecond=0)
            start=int(london8.timestamp())
            prior=[by_hour.get(t) for t in (start,start+HOUR,start+2*HOUR,ny10-HOUR,ny10)]
            if start+3*HOUR>ny10-HOUR or any(j is None for j in prior):
                continue
            if not all(fresh_close[j] for j in prior):
                continue
            london=mid_close[prior[:3]]
            c1,c2=mid_close[prior[3:]]
            if params["pattern"]=="continuation":
                buy=c1>max(london) and c2>c1
            else:
                buy=c1<min(london) and min(london)<=c2<=max(london)
            if buy:
                schedule(ny10+HOUR,ny10+HOUR,ny10+4*HOUR)
        return result

    mid_open = (np.asarray(bars["ask_open"])+bars["bid_open"])/2
    rel_open = (bars["ask_open"]-bars["bid_open"])/mid_open
    rel_close = (bars["ask_close"]-bars["bid_close"])/mid_close
    history = deque(maxlen=20)
    for i in np.flatnonzero((local[:,1]<5) & (local[:,2]==9)):
        t=int(hours[i])
        if not fresh_close[i] or bars["first_tick_utc"][i]>t+120:
            continue
        if len(history)==20 and t-history[0][0]<=45*DAY:
            old=np.asarray(history)
            buy=(rel_open[i]>params["spread_multiple"]*np.median(old[:,1])
                 and rel_close[i]<=np.median(old[:,2]) and mid_close[i]<mid_open[i])
            if buy:
                schedule(t+HOUR,t+HOUR,t+3*HOUR)
        history.append((t,rel_open[i],rel_close[i]))
    return result


def _tail_weights(bars, reentry_fraction):
    from .signals import daily_view
    hours,_,days,_,_,_,close=daily_view(bars)
    ret=close[1:]/close[:-1]-1
    group=None
    weight=None
    result={}
    _,starts=np.unique(hours//DAY,return_index=True)
    for idx in starts:
        t=int(hours[idx])
        current=datetime.fromtimestamp(t,timezone.utc).date()
        week=current.isocalendar()[:2]
        if current.weekday()>4 or week==group:
            continue
        j=int(np.searchsorted(days,t//DAY))-1
        if j<100:
            continue
        losses=np.maximum(0.,-ret[j-100:j])
        es=np.sort(losses)[-5:].mean()
        desired=1. if es<=0.01 else 0.01/es
        if weight is None or desired <= weight:
            weight=desired
        else:
            weight+=reentry_fraction*(desired-weight)
        result[t]=_event(weight,(int(days[j])+1)*DAY)
        group=week
    return result


def _components(bars, card, params):
    from .signals import build_orders as baseline
    reversion=baseline(bars,dict(id="G018-01-LF",card="G018",direction="LF",params={},timeframe="D1"))
    if card=="G092":
        core=params["core"]
        return {t:dict(r,target=core+(1-core)*r["target"]) for t,r in reversion.items()}
    breakout=baseline(bars,dict(id="G009-01-LF",card="G009",direction="LF",params={"n":20,"exit":10},timeframe="D1"))
    w=params["reversion_weight"]
    target_trend=target_reversion=0.
    out={}
    for t in sorted(breakout.keys()|reversion.keys()):
        sources=[]
        if t in breakout:
            target_trend=breakout[t]["target"]
            sources.append(breakout[t]["decision_time"])
        if t in reversion:
            target_reversion=reversion[t]["target"]
            sources.append(reversion[t]["decision_time"])
        out[t]=_event((1-w)*target_trend+w*target_reversion,max(sources))
    return out


def build_orders(bars, config):
    card=config["card"]
    params=config["params"]
    if card not in RULES or params not in RULES[card].params:
        raise ValueError("Configurazione G089–G094 non registrata")
    if card in ("G089","G090","G094"):
        return _intraday_orders(bars,card,params)
    if card=="G091":
        return _tail_weights(bars,params["reentry_fraction"])
    return _components(bars,card,params)
