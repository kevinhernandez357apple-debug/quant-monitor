"""Spazio successivo preregistrato: quattro meccanismi e griglie finite; otto prove per lotto."""
import numpy as np

from .catalog import FAMILIES
from .signals import daily_view

# Two predeclared windows and thresholds per family. Every tranche contains
# two variants of each rule, including the calendar perturbation.
RULES = {
    "G107": ("A","Rendimento tra chiusura e apertura rispetto al corpo",
             "Gli acquisti fuori dalla seduta possono sostenere il trend successivo.",
             "Media dei gap log(open/close precedente) meno la media dei corpi log(close/open).",
             "G077-01-LF",(21,63),(0.0,0.0002)),
    "G108": ("B","Quota di chiusure nella parte alta del range",
             "Una sequenza di chiusure vicine ai massimi può precedere la continuazione.",
             "Media di (close-low)/(high-low), assegnando 0,5 alle sedute a range nullo.",
             "G009-01-LF",(10,30),(0.52,0.58)),
    "G109": ("F","Premio storico del prossimo giorno della settimana",
             "La pressione di calendario può persistere per più settimane.",
             "Media degli ultimi N rendimenti giornalieri del giorno della settimana della prossima revisione operativa (prossimo feriale).",
             "G094-CTRL-WEEKDAY14-LF",(8,16),(0.0,0.0005)),
    "G110": ("E","Asimmetria delle escursioni intorno all’apertura",
             "La prevalenza delle escursioni rialziste sul rischio intraday può sopravvivere alla chiusura.",
             "Mediana su N sedute di log(high/open) meno log(open/low).",
             "G074-01-LF",(20,60),(0.0,0.0006)),
}


def configs():
    result=[]
    for k,(card,(family,title,idea,stat,control,windows,thresholds)) in enumerate(RULES.items()):
        for w,window in enumerate(windows):
            for z,threshold in enumerate(thresholds):
                for freq,cal in enumerate(('daily','friday')):
                    number=1+4*w+2*z+freq
                    # Tranches 9..12 follow main A-H and the paired controls (8).
                    batch=9+2*w+z
                    result.append(dict(card=card,id=f"{card}-{number:02}-LF",family=family,family_title=FAMILIES[family],
                        title=title,hypothesis=idea,rule=stat+" Long se lo score supera la soglia, altrimenti flat.",
                        entry="Dopo la chiusura D1 UTC, target 1 se lo score supera la soglia.",exit="Target zero alla revisione contraria.",
                        calendar="Revisione giornaliera o venerdì come da parametro, D1 UTC feriale con almeno 12 H1. Decisione a mezzanotte UTC; scadenza fine del prossimo feriale.",
                        sizing="Long/flat, peso 0 o 100% del NAV, once intere; rischio e capitale GOLD-01.",
                        data="H1 bid/ask HistData GOLD-01 congelato.",dependencies=["H1 XAUUSD"],
                        difference="Controllo appaiato "+control+"; isola "+stat,
                        criterion="Protocollo GOLD-01, 15 annualità e sei scenari.",direction="LF",timeframe="D1",
                        controls=[control],extension=True,status="pending",reason="",next_step="Isolare effetto di finestra, soglia e calendario prima di una nuova famiglia.",
                        research_batch=batch,research_group=card,research_kind="followup_variant",paired_control=control,
                        params=dict(window=window,threshold=threshold,frequency=cal),priority=4000+8*batch+2*k+freq))
    return result


def build_orders(bars,config):
    hours,_,days,opening,high,low,close=daily_view(bars)
    p=config['params']; n=p['window']; card=config['card']
    r=np.zeros(len(close))
    if len(close)>1:
        r[1:]=np.diff(np.log(close))
    if card=='G107':
        stat=np.zeros(len(days))
        stat[1:]=np.log(opening[1:]/close[:-1])-np.log(close[1:]/opening[1:])
    elif card=='G108':
        stat=np.divide(close-low,high-low,out=np.full(len(close),.5),where=high>low)
    elif card=='G110':
        stat=np.log(high/opening)-np.log(opening/low)
    else:
        stat=r
    orders={}
    weekday=(days+3)%7
    for i in range(n,len(days)):
        wd=int(weekday[i])
        if p['frequency']=='friday' and wd!=4:
            continue
        nxt=int(days[i])+(3 if wd==4 else 1)
        if card=='G109':
            hist=np.flatnonzero(weekday[1:i+1]==(nxt+3)%7)+1
            if len(hist)<n:
                continue
            score=np.mean(stat[hist[-n:]])
        elif card=='G110':
            score=np.median(stat[i-n+1:i+1])
        else:
            score=np.mean(stat[i-n+1:i+1])
        when=nxt*86400
        orders[when]=dict(target=float(score>p['threshold']),style='target',
                          decision_time=(int(days[i])+1)*86400,valid_until=when+86400-.001)
    return orders
