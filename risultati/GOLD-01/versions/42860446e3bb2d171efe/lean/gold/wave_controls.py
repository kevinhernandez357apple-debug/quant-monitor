"""Controlli appaiati G089/G090/G094/G096, post-selezione. Nessuna nuova scheda."""
from collections import deque
from datetime import datetime

import numpy as np

from . import after_wave, wave_alloc
from .signals import D, H, calendar_fields

# G097 privato della conferma di quattro chiusure H1 presenta le medesime 128
# transizioni effettive di G009-01-LF. Differiscono solo alcuni ribilanciamenti
# invariati. Il confronto usa G009 già disponibile e G089 occupa la quarta voce.
REGISTER = {
    "G096-CTRL-FULL-LF": (
        "G096-01-LF", "target_full", "Isolare l'effetto del solo taglio del rischio weekend.",
        "Stessi istanti, scadenze e frequenza di G096, target sempre 100%.",
        "Ogni target G096 viene eseguito all'identica opportunità del padre; la quota richiesta è sempre uno.",
        "Nessuna uscita discrezionale. Mantenere gli stessi ordini di ribilanciamento domenicali e settimanali."),
    "G090-CTRL-NOSPREAD-LF": (
        "G090-01-LF", "no_spread", "Stimare il contributo dei due filtri di spread a parità di storia e orari.",
        "Rimuovere i due confronti con le mediane dello spread. Restano 20 osservazioni precedenti fresche in 45 giorni.",
        "Ore 10 NY feriali. La H1 precedente delle 09 deve avere primo e ultimo tick entro due minuti dai bordi e un close midpoint sotto il suo open. Devono esistere 20 precedenti barre 09 fresche in 45 giorni. Long entro le 11.",
        "Target zero dalle 12 NY alla prima quotazione disponibile, come G090."),
    "G094-CTRL-WEEKDAY14-LF": (
        "G094-01-LF", "all_weekdays", "Stimare il contributo del filtro degli ultimi due feriali del mese.",
        "Stessi orari e durata di G094-01-LF, tutti i giorni da lunedì a venerdì di Londra.",
        "Alle 14 Londra nei giorni lun–ven, target long, ingresso valido un'ora.",
        "Flat dalle 16 Londra alla prima quotazione disponibile."),
    "G089-CTRL-FIRST-LF": (
        "G089-01-LF", "first_break", "Isolare l'informazione aggiunta dalla seconda chiusura USA di conferma.",
        "Restano le tre chiusure di Londra, la prima rottura di New York e la presenza/freschezza della seconda barra USA. Il segno della seconda barra non condiziona l'ingresso.",
        "Come G089-01-LF alle 11 NY dopo la disponibilità di Londra 08,09,10 e NY 09,10 con close H1 fresco entro due minuti. Se la prima H1 NY chiude sopra il massimo delle tre chiusure di Londra, compra entro le 12.",
        "Flat dalle 14 NY alla prima quotazione disponibile."),
}


def controls_configs():
    parents={p["id"]:p for p in wave_alloc.configs()+after_wave.configs()}
    result=[]
    for i,(alias,(parent,control,hypothesis,difference,entry,exit_rule)) in enumerate(REGISTER.items()):
        params={"control":control,"parent_params":parents[parent]["params"].copy()}
        result.append(dict(parents[parent],id=alias,parent_config=parent,research_role="ablation",
                           control_kind=control,params=params,priority=440+i,controls=[parent],
                           hypothesis=hypothesis,difference=difference,entry=entry,exit=exit_rule,rule=entry+" "+exit_rule,
                           next_step="Attribuzione del filtro rispetto al padre e confronto sul medesimo PAC."))
    return result


def _new_york_or_london(bars, kind):
    hours=np.asarray(bars["time"])
    if not len(hours):
        return {}
    zone="Europe/London" if kind=="all_weekdays" else "America/New_York"
    fields=calendar_fields(int(hours[0]),int(hours[-1]),zone)[(hours-hours[0])//H]
    rows={}
    index={int(t):i for i,t in enumerate(hours)}

    def schedule(entry,decision,end):
        if entry not in index:
            return
        rows[entry]=wave_alloc._event(1,decision,entry+H)
        closing=int(np.searchsorted(hours,end))
        if closing<len(hours):
            rows[int(hours[closing])]=wave_alloc._event(0,decision)

    if kind=="all_weekdays":
        for i in np.flatnonzero((fields[:,1]<5)&(fields[:,2]==14)):
            entry=int(hours[i])
            schedule(entry,entry-1,entry+2*H)
        return rows
    fresh=bars["last_tick_utc"]>=hours+H-120
    close=(bars["bid_close"]+bars["ask_close"])/2
    if kind=="first_break":
        for i in np.flatnonzero((fields[:,1]<5)&(fields[:,2]==10)):
            ny10=int(hours[i])
            ldn8=datetime.fromtimestamp(ny10,wave_alloc.NY).astimezone(wave_alloc.LONDON).replace(hour=8,minute=0,second=0,microsecond=0)
            start=int(ldn8.timestamp())
            keys=(start,start+H,start+2*H,ny10-H,ny10)
            if start+3*H>ny10-H or any(t not in index for t in keys):
                continue
            n=[index[t] for t in keys]
            if all(fresh[n]) and close[n[3]]>max(close[n[:3]]):
                schedule(ny10+H,ny10+H,ny10+4*H)
        return rows
    if kind!="no_spread":
        raise ValueError(kind)
    history=deque(maxlen=20)
    opening=(bars["bid_open"]+bars["ask_open"])/2
    for i in np.flatnonzero((fields[:,1]<5)&(fields[:,2]==9)):
        t=int(hours[i])
        if not fresh[i] or bars["first_tick_utc"][i]>t+120:
            continue
        if len(history)==20 and t-history[0]<=45*D and close[i]<opening[i]:
            schedule(t+H,t+H,t+3*H)
        history.append(t)
    return rows


def build_orders(bars,config):
    parent,kind,*_=REGISTER[config["id"]]
    if config["control_kind"]!=kind or config["parent_config"]!=parent:
        raise ValueError("Controllo non registrato")
    if kind=="target_full":
        prior=dict(card="G096",params=config["params"]["parent_params"])
        return {t:dict(order,target=1.) for t,order in after_wave.build_orders(bars,prior).items()}
    return _new_york_or_london(bars,kind)
