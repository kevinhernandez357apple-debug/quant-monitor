"""Varianti diagnostiche registrate prima dei risultati, 28 novembre 2026."""
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np


LONDON = ZoneInfo("Europe/London")
REGISTER = (
    ("G002-04-LS", "G002-20x100-SO", "short_leg",
     "Isolare la gamba ribassista dell'incrocio 20/100 e misurarne il contributo sul conto oro.",
     "Stesse decisioni D1 di G002 20/100 long/short. Mantenere i target negativi e portare gli altri a zero. Stessi costi, funding short e limite iniziale 1×."),
    ("G025-03-LS", "G025-60M-SO", "short_leg",
     "Isolare la gamba ribassista del breakout della prima ora di Londra a parità di sessioni.",
     "Stessa prima rottura della strategia long/short G025 a 60 minuti. Conservare gli ingressi short e le relative uscite. Una prima rottura rialzista esaurisce il setup della seduta. Gli ingressi scadono alle 16 di Londra anche in presenza di un buco di dati; le uscite restano in attesa del primo prezzo eseguibile."),
    ("G017-01-LF", "G017-20Z2-TR-LF", "close_trail",
     "Verificare se proteggere un rialzo già osservato nelle posizioni contrarian compensa il costo delle uscite anticipate.",
     "Identici ingressi G017 con z<-2 su 20 sedute e uscita alla media o entro 5 sedute. Stesso stop iniziale di 2 ATR14 dal prezzo eseguito con rischio teorico massimo dello 0,5% del NAV. Uscita aggiuntiva se una chiusura bid H1 arretra dalla massima chiusura bid H1 osservata dopo l'apertura di almeno la stessa distanza iniziale. Fill al primo bid di apertura H1 strettamente dopo conferma. Attendere il prossimo setup completo prima di rientrare."),
)


def variant_configs(existing):
    """Deriva i parametri dalle configurazioni congelate, preservandone i record."""
    parents = {cfg["id"]: cfg for cfg in existing}
    result = []
    for rank, (parent, alias, mode, idea, rule) in enumerate(REGISTER):
        source = parents[parent]
        cfg = dict(source, id=alias, parent_config=parent,
                   parent_direction=source["direction"], variant=mode,
                   direction="SO" if mode == "short_leg" else "LF",
                   hypothesis=idea, rule=rule, priority=140 + rank,
                   next_step="Confrontare la variante con il controllo congelato e con il PAC oro negli stessi anni e scenari.")
        result.append(cfg)
    return result


def short_leg(orders, london_session=False):
    """Proiezione della sequenza LS, con scadenza dell'ingresso intraday."""
    result = {}
    for hour, original in orders.items():
        order = dict(original, target=min(0., original["target"]))
        if london_session and order["target"] < 0:
            local = datetime.fromtimestamp(hour, LONDON)
            end = local.replace(hour=16, minute=0, second=0, microsecond=0)
            order["valid_until"] = end.timestamp() - .001
        result[hour] = order
    return result


def add_close_trail(bars, orders):
    """Aggiunge al massimo una uscita su close bid per ciascun episodio G017.

    Il motore conserva lo stop di protezione fissato al fill e calcola quantità e
    costi sul conto di ogni scenario. L'overlay richiede soltanto il target flat.
    """
    hours = np.asarray(bars["time"])
    first = np.asarray(bars["first_tick_utc"])
    closes = np.asarray(bars["bid_close"])
    scheduled = {}
    for hour, order in sorted(orders.items()):
        decision = order.get("decision_time", hour)
        index = max(np.searchsorted(hours, hour), np.searchsorted(first, decision, side="right"))
        if index < len(hours) and first[index] <= order.get("valid_until", np.inf):
            scheduled[index] = order

    out = orders.copy()
    distance = None
    pending = None
    watermark = None
    for i, hour in enumerate(hours):
        if i in scheduled:
            observed = scheduled[i]
            pending = None
            distance = observed["stop_distance"] if observed["target"] > 0 else None
            watermark = None
        elif pending is not None and first[i] > pending:
            # Un ordine originario allo stesso bordo può essere ancora in attesa
            # se quel primo tick coincide esattamente con la sua conferma.
            out.setdefault(int(hour), dict(target=0., style="target", decision_time=pending))
            pending = None
        if distance is None:
            continue
        bid = float(closes[i])
        if watermark is not None and bid <= watermark - distance:
            pending = int(hour) + 3600
            distance = None
        else:
            watermark = bid if watermark is None else max(watermark, bid)
    return out


def build_variant(bars, config):
    """Genera i segnali di origine usando il normale entry point della ricerca."""
    from .signals import build_orders
    source = config.copy()
    mode = source.pop("variant")
    source["id"] = source.pop("parent_config")
    source["direction"] = source.pop("parent_direction")
    ordinary = build_orders(bars, source)
    if mode == "short_leg":
        return short_leg(ordinary, london_session=source["card"] == "G025")
    if mode == "close_trail":
        return add_close_trail(bars, ordinary)
    raise ValueError(f"Variante sconosciuta: {mode}")
