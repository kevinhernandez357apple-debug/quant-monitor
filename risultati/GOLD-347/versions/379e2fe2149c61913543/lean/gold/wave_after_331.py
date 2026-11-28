"""Griglie finite successive al checkpoint 331, tutte appaiate a un genitore."""
import numpy as np

from . import wave_after_astra, wave_next_research
from .signals import D, H, daily_view

# Ogni gruppo congela anche l'asse economico su cui deve migliorare il genitore.
GROUPS = {
    'G131': ('Rischio del segnale di discontinuità', 'Il drawdown del 50,01% di G114-04 giustifica un test di esposizione a segnale invariato.',
             'Moltiplicare tutti i target, compresi quelli ridotti, per il fattore indicato.', 'sizing_variant',
             [('G114-04-LF',.50),('G114-04-LF',.75)]),
    'G132': ('Filtro di trend per le vendite stagionali', 'Entrambe le versioni G125 con short perdono rispetto a LF. Gli short contro il trend possono spiegare parte del deficit.',
             'Autorizzare i target negativi solo se la chiusura D1 disponibile alla decisione è inferiore alla chiusura di n D1 prima. Una storia insufficiente blocca solo lo short.', 'variant',
             [(p,n) for n in (63,126) for p in ('G125-02-LS','G125-04-LS')]),
    'G133': ('Durata del rischio dopo il segnale orario', 'G124 soffre in entrambe le direzioni. Verificare se le ultime ore programmate aumentano il deficit e il costo delle uscite tardive.',
             'Mantenere ingresso e scadenza. Programmare già alle 14 UTC la chiusura dopo n ore al posto delle tre ore del genitore.', 'execution_control',
             [(p,n) for n in (1,2) for p in ('G124-02-LS','G124-04-LS')]),
    'G134': ('Entità del recupero dopo uno shock', 'I due G123 long hanno drawdown contenuto ma perdono gran parte del rialzo. Un recupero iniziale minimo può distinguere i falsi rientri.',
             'Accettare il primo target long del genitore solo se la frazione di recupero fra chiusura dello shock e prezzo precedente raggiunge n. Se manca il requisito, mantenere flat per tutto quel trade del genitore.', 'variant',
             [(p,n) for n in (.25,.50) for p in ('G123-01-LF','G123-03-LF')]),
    'G135': ('Persistenza dei target corti sui residui', 'Gli short G126 perdono in entrambe le finestre, anche con esposizione ridotta. Isolare le inversioni brevi prima di estendere il modello.',
             'Richiedere tre target short consecutivi del genitore per attivare la posizione corta. Uscite, lunghi e data di revisione invariati.', 'variant',
             [('G126-02-LS',3),('G126-04-LS',3)])
}
GATE = ('Prima di un solo approfondimento fuori griglia richiedere DD EOD ≤35% nel base con e senza apporti, '
        'anni vinti non inferiori al genitore in entrambi, almeno +1 pp nel peggior eccesso annuale base-500, '
        'peggior eccesso con apporti non inferiore al genitore di oltre 1 pp in avverso e neutro, '
        'attriti di esecuzione base-500 ≤110% del genitore (tolleranza 0,01 USD). '
        'Se nessuno soddisfa le condizioni chiudere questa griglia; continuare solo con una domanda differente. '
        'Eventuali superstiti richiedono replica indipendente e il protocollo annuale originale.')


def configs():
    parents={p['id']:p for p in wave_next_research.configs()+wave_after_astra.configs()}
    rows=[]
    for card,(title,question,rule,kind,space) in GROUPS.items():
        for index,(alias,value) in enumerate(space):
            parent=parents[alias]
            batch=27+int(index>=len(space)//2)
            mode=parent['direction']
            rows.append(dict(parent,id=f'{card}-{index+1:02}-{mode}',card=card,title=title,
                research_kind=kind,research_group=card,research_batch=batch,priority=9000+8*batch+index,
                params=dict(parent=alias,value=value),paired_control=alias,controls=[alias],
                hypothesis=question,difference=rule,entry=rule,exit=rule if card=='G133' else parent['exit'],
                rule=parent['rule']+' Modifica sperimentale. '+rule,sizing=parent['sizing']+' '+rule if card=='G131' else parent['sizing'],
                next_step=GATE))
    return rows


def build_orders(bars,config):
    card=config['card']
    alias,value=config['params']['parent'],config['params']['value']
    if (alias,value) not in GROUPS[card][-1]:
        raise ValueError('Parametro fuori dallo spazio congelato')
    module=wave_after_astra if card=='G131' else wave_next_research
    parent=next(x for x in module.configs() if x['id']==alias)
    original=module.build_orders(bars,parent)
    if card=='G131':
        return {t:dict(o,target=value*o['target']) for t,o in original.items()}
    if card=='G133':
        return {(o['decision_time']+value*H if t>o['decision_time'] else t):dict(o) for t,o in original.items()}
    if card in ('G132','G134'):
        _,_,days,_,_,_,close=daily_view(bars)
    permitted=False
    previous=0.
    streak=0
    orders={}
    for t,o in sorted(original.items()):
        weight=o['target']
        active=weight
        if card=='G135':
            streak=streak+1 if weight<0 else 0
            if weight<0 and streak<value:
                active=0.
        elif card=='G132' and weight<0:
            i=int(np.searchsorted(days,o['decision_time']//D-1))
            if i<value or close[i]>=close[i-value]:
                active=0.
        elif card=='G134' and weight>0:
            if previous<=0:
                i=int(np.searchsorted(days,o['decision_time']//D-1))
                recovery=(close[i]-close[i-1])/(close[i-2]-close[i-1])
                permitted=recovery>=value
            if not permitted:
                active=0.
        previous=weight
        orders[t]=dict(o,target=active)
    return orders
