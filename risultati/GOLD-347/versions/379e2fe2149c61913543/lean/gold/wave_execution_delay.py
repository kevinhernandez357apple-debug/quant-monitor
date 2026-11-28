"""Controlli appaiati dei lotti 21–22. La latenza riguarda solo gli ordini della strategia."""

from . import wave_after_astra
from .signals import H


PARENT_CARDS = {"G119": "G111", "G120": "G112", "G121": "G113", "G122": "G114"}
DELAYS_HOURS = (1, 2)


def configs():
    parents = {row["id"]: row for row in wave_after_astra.configs() if row["research_batch"] == 17}
    rows = []
    for offset, hours in enumerate(DELAYS_HOURS):
        batch = 21 + offset
        for rank, (card, parent_card) in enumerate(PARENT_CARDS.items()):
            for number in (1, 2):
                parent_id = f"{parent_card}-{number:02}-LF"
                parent = parents[parent_id]
                index = 2 * offset + number
                entry = (f"Calcolare tutte le decisioni di {parent_id} nel suo calendario originario. "
                         f"Spostare di {hours} h di orologio la prima apertura ammissibile di ciascuna "
                         "richiesta, inclusi ribilanciamenti e target ripetuti. Conservare il target, "
                         "l'istante della decisione e la scadenza originali.")
                exit_rule = ("Applicare il medesimo ritardo alle richieste di riduzione e uscita. "
                             "Eseguire al primo prezzo H1 osservato ammissibile. Saltare la richiesta "
                             "se il primo tick eseguibile supera la sua scadenza. In caso di più "
                             "richieste sulla stessa apertura vale l'ultima ancora valida.")
                calendar = (parent["calendar"] + " Il calendario del segnale resta quello del genitore. "
                            f"Il ritardo di {hours} h decorre dalla sua apertura richiesta e si applica una "
                            "volta sola. I versamenti, il PAC, i rollover e i controlli di margine seguono "
                            "il calendario GOLD originale.")
                rows.append(dict(parent,
                    id=f"{card}-{index:02}-LF", card=card, research_group=card,
                    research_batch=batch, research_kind="execution_control", paired_control=parent_id,
                    controls=[parent_id], params=dict(parent=parent_id, delay_hours=hours),
                    priority=8000 + 8 * batch + 2 * rank + number - 1,
                    title=f"Ritardo esecutivo di {hours} h per {parent_id}",
                    hypothesis="Misurare la sensibilità alla fase d'esecuzione e ai costi di detenzione "
                               "sui segnali già congelati del lotto 17.",
                    difference="Controllo diagnostico di esecuzione con gli stessi segnali del genitore. "
                               "Zero nuove ipotesi economiche. Sei confronti strategia/PAC per controllo.",
                    entry=entry, exit=exit_rule, calendar=calendar, rule=" ".join((entry, exit_rule, calendar)),
                    next_step="Attribuire al ritardo le differenze di anni vinti, saldo, esposizione, "
                              "turnover, funding e ordini eseguiti nei sei scenari rispetto al genitore."))
    return rows


def delayed_requests(orders, hours):
    """Sposta la richiesta, senza cercare in anticipo un tick di esecuzione.

    Il motore mappa già ogni chiave all'apertura osservata e scarta scadenze superate
    e richieste sostituite. La chiave può quindi cadere in un'ora senza quotazioni.
    """
    return {when + hours * H: dict(order, decision_time=order.get("decision_time", when))
            for when, order in orders.items()}


def build_orders(bars, config):
    card = config["card"]
    params = config["params"]
    if card not in PARENT_CARDS or set(params) != {"parent", "delay_hours"}:
        raise ValueError("Controllo di ritardo fuori dal piano G119–G122")
    parent_card = PARENT_CARDS[card]
    parents = {f"{parent_card}-01-LF", f"{parent_card}-02-LF"}
    hours = params["delay_hours"]
    if params["parent"] not in parents or type(hours) is not int or hours not in DELAYS_HOURS:
        raise ValueError("Genitore o ritardo fuori dalla griglia congelata")
    parent = next(row for row in wave_after_astra.configs() if row["id"] == params["parent"])
    return delayed_requests(wave_after_astra.build_orders(bars, parent), hours)
