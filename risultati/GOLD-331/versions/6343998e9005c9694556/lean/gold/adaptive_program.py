"""Prossima domanda dopo il lotto misto: persistenza di ingresso/uscita su quattro famiglie."""
import json
from . import astra_followup


def proposals(db,root):
    """Selezione esplorativa dichiarata: applicata solo ai risultati già disponibili."""
    base={c['id']:c for c in astra_followup.configs()}
    result=[]; selection={}
    for card in astra_followup.RULES:
        aliases=[card+'-01-LF',card+'-03-LF']
        ranks=[]
        for alias in aliases:
            r=db.execute('SELECT id,artifact FROM jobs WHERE alias=? AND artifact IS NOT NULL ORDER BY rowid LIMIT 1',(alias,)).fetchone()
            if r is None:
                return [],{}
            sc=json.loads((root/'jobs'/r['id']/'result.json').read_text())['scenarios']['neutral-500']
            c=sc['comparison']
            ranks.append((len(c['years_won']),c['worst_excess_pp'],-sc['strategy']['summary']['turnover'],alias))
        # Ties resolved by the published lexicographic alias.
        chosen=max(ranks)[-1]
        selection[card]=dict(scores=ranks,selected=chosen)
        for slow in (0,1):
            ordinal=int(chosen.split('-')[1])+slow
            parent=base[f"{card}-{ordinal:02}-LF"]
            for enter in (2,3):
                for leave in (1,2):
                    batch=13+2*slow+leave-1
                    row=dict(parent,id=f"{card}-CONF-{ordinal:02}-{enter}-{leave}-LF",
                             research_batch=batch,priority=5000+10*batch+enter,
                             research_kind='adaptive_variant',confirmation_reviews=[enter,leave],
                             paired_control=parent['id'],controls=[parent['id']],parent_config=parent,
                             params=dict(parent['params'],entry_confirmations=enter,exit_confirmations=leave),
                             title=parent['title']+' con conferme consecutive',
                             rule=parent['rule']+f" Entrare dopo {enter} revisioni long consecutive; uscire dopo {leave} revisioni flat consecutive; partire flat.",
                             entry=f"Occorrono {enter} target long consecutivi del genitore, con calendario identico.",
                             exit=f"Occorrono {leave} target flat consecutivi del genitore.",
                             difference="Confronto appaiato con il target immediato del medesimo genitore; la conferma riduce le alternanze ma può perdere inizio e fine dei movimenti.",
                             hypothesis="Una direzione confermata più volte può ridurre turnover e ridurre le perdite annuali relative rispetto al target immediato.",
                             next_step="Confrontare anni ed esposizione con il genitore; giudizio esplorativo su periodo già osservato.")
                    result.append(row)
    return result,selection


def build_orders(bars,cfg):
    orig=astra_followup.build_orders(bars,cfg['parent_config'])
    enter,leave=cfg['confirmation_reviews']
    position=last=0
    length=0
    orders={}
    for when,sig in sorted(orig.items()):
        side=int(sig['target'])
        length=length+1 if side==last else 1
        last=side
        if length>=(enter if side else leave):
            position=side
        orders[when]=dict(sig,target=float(position))
    return orders
