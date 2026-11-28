"""Lotti GOLD 23–24. Quattro ipotesi indipendenti dal calendario dei versamenti."""
import numpy as np

from .astra_wave import COSTS, CRITERION, SOURCE, _daily_orders
from .catalog import FAMILIES
from .signals import D, H, daily_view

DAILY = ("D1 UTC feriali con almeno 12 H1, anche separate da sedute mancanti. Decisione alla mezzanotte successiva. "
         "Prima apertura feriale ammissibile, target non nullo valido 72 ore dalla prima data feriale teorica. "
         "Target zero in attesa della prima opportunità. Si ripetono anche i target uguali a ogni revisione.")
CLOCK = ("Lun–ven UTC. Richiedere le sei H1 08,09,10,11,12,13 dello stesso giorno, primo e ultimo tick "
         "entro 120 secondi dai rispettivi bordi. Decisione alle 14:00, prima apertura eseguibile prima delle 15:00, "
         "chiusura programmata alle 14:00 per la prima quotazione eseguibile dalle 17:00. Il PAC segue il calendario GOLD.")
SIZING = ("Conto USD, once intere, esposizione lorda massima 1× del NAV liquidabile all'ingresso. Per LS il peso −1 è corto, +1 lungo. "
          "Margine GOLD iniziale 5% del nozionale e mantenimento 2,5%, con controlli ordinari di liquidazione. "
          "Finanziamento short simulato su nozionale assoluto: 2% annuo base, 8% avverso, 0% neutro, calendario GOLD standard.")
SPECS = {
    "G123": ("C", "Rientro parziale dopo uno shock di prezzo", "G020-01-LF", "quantile", (.90, .97),
             "Il primo recupero successivo a uno shock può distinguere un rientro tradabile dalla prosecuzione.",
             "G020 reagisce al rendimento anomalo; qui serve il successivo parziale ritorno fra le due chiusure dello shock.",
             "Da flat, lo shock ieri deve superare in assoluto il quantile lineare delle 63 variazioni log assolute strettamente precedenti. Oggi la chiusura deve essere strettamente fra chiusura pre-shock e chiusura dello shock. Esporsi verso il prezzo pre-shock.",
             "Chiudere al raggiungimento o superamento del prezzo pre-shock oppure alla terza D1 successiva alla decisione d'ingresso. Nessun rientro nella stessa revisione di uscita.", DAILY),
    "G124": ("D", "Semivarianza direzionale dei movimenti orari mattutini", "G029-01-LF", "threshold", (.20, .40),
             "La concentrazione del movimento mattutino in una sola direzione può precedere la prosecuzione pomeridiana.",
             "G029 studia rendimenti fra sessioni; qui la direzione dipende dal peso quadratico dei movimenti positivi e negativi dei soli corpi H1, senza conteggi di tick o modelli di volume.",
             "Alle 14 UTC calcolare i sei r=log(mid_close/mid_open). Punteggio=sum(segno(r)×r²)/sum(r²), zero a denominatore nullo. Entrare nella direzione del punteggio se il valore assoluto supera strettamente la soglia.",
             "Chiudere alle 17 UTC. Se manca una H1 o uno dei suoi bordi è stantio, saltare la sessione.", CLOCK),
    "G125": ("F", "Premio relativo del weekday condizionato al segno della vigilia", "G109-01-LF", "occurrences", (40, 80),
             "Il premio del singolo giorno può dipendere dalla direzione della vigilia. Un confronto fra stati potrebbe isolare questo effetto.",
             "G109 usa un premio aggregato del weekday; qui ogni giorno confronta due mediane condizionali con cinque sedute d'embargo.",
             "Per il prossimo weekday teorico scegliere le ultime n etichette valide di quel weekday terminate entro i−5 D1 ammesse. Etichetta = rendimento close/close con due passaggi feriali consecutivi sulla griglia lun–ven, stato = segno del rendimento alla vigilia. Usare anche le vigili con rendimento zero nelle n etichette ma escluderle dai due gruppi. Richiedere almeno sei etichette per segno e stato corrente/non nullo osservato in una sola seduta. Differenza fra mediana nello stato corrente e mediana nello stato opposto; sopra +0,00025 long, sotto −0,00025 short ove ammesso.",
             "Altrimenti flat dopo il warm-up. Target direzionale valido solo fino alla fine del weekday previsto. Se la quotazione manca, un ordine direzionale scade. Un periodo senza nuove decisioni mantiene l'inventario fino alla successiva opportunità.", DAILY.replace("72 ore dalla prima data feriale teorica", "fino alla fine del weekday previsto")),
    "G126": ("E", "Squilibrio delle code di innovazioni autoregressive", "G114-01-LF", "window", (40, 80),
             "Una coda delle innovazioni molto più grande dell'altra può distinguere regimi nei quali partecipare ai movimenti dell'oro.",
             "G114 usa varianza e bipower sui corpi H1; qui il regime è determinato dalle code giornaliere dei soli errori di previsione registrati in tempo.",
             "Su ciascuna D1 stimare OLS AR(1) con intercetta e 40 coppie di rendimenti log concluse prima del rendimento da stimare. Se la variabile esplicativa è costante porre la pendenza a zero. Registrare l'innovazione osservata. Sulle ultime n innovazioni prendere la media delle n/10 perdite peggiori troncate a zero e dei n/10 guadagni migliori troncati a zero. Punteggio=(guadagni−perdite)/(guadagni+perdite), zero a denominatore nullo. Long sopra +0,10 e short sotto −0,10 ove ammesso.",
             "Flat nella zona centrale, ricalcolo ogni D1 dopo il warm-up.", DAILY),
}


def configs():
    rows = []
    for rank, (card, spec) in enumerate(SPECS.items()):
        family, title, reference, key, settings, idea, difference, entry, exit_rule, calendar = spec
        for level, value in enumerate(settings):
            for arm, mode in enumerate(("LF", "LS")):
                lot = 23 + level
                idx = 1 + 2 * level + arm
                alias = f"{card}-{idx:02}-{mode}"
                mate = f"{card}-{idx-1:02}-LF" if arm else reference
                sided = ("I segnali ribassisti assegnano target zero nelle medesime finestre e con le stesse scadenze della versione simmetrica, anche durante una fase di shock ribassista per il modello." if mode == "LF" else
                         "I segnali ribassisti assegnano target −1. Le altre indicazioni hanno il medesimo target della variante LF.")
                rows.append(dict(id=alias, card=card, family=family, family_title=FAMILIES[family],
                                 research_group=card, research_batch=lot,
                                 research_kind="new_hypothesis" if idx == 1 else "variant",
                                 title=title, hypothesis=idea, difference=difference, entry=entry, exit=exit_rule,
                                 calendar=calendar, rule=" ".join((entry, exit_rule, sided, calendar)),
                                 sizing=SIZING, costs=COSTS, criterion=CRITERION, data=SOURCE,
                                 controls=list(dict.fromkeys([mate, reference])), paired_control=mate,
                                 direction=mode, params={key: value, "mode": mode},
                                 timeframe="H1" if card == "G124" else "D1",
                                 dependencies=["HistData H1 XAU/USD bid/ask congelati"], extension=True, status="pending",
                                 priority=8000+8*lot+2*rank+arm, reason="",
                                 next_step="Confrontare LF con il controllo storico e LS con LF al medesimo parametro, con e senza apporti, nei tre scenari di finanziamento."))
    return rows


SHORT_CAP_PARENTS = {"G127": "G123", "G128": "G124", "G129": "G125", "G130": "G126"}
SHORT_CAPS = (.25, .50)


def short_cap_configs():
    by_alias = {r["id"]: r for r in configs() if r["direction"] == "LS"}
    rows = []
    for level, cap in enumerate(SHORT_CAPS):
        for rank, (card, parent_card) in enumerate(SHORT_CAP_PARENTS.items()):
            for arm, number in enumerate((2, 4)):
                parent_id = f"{parent_card}-{number:02}-LS"
                parent = by_alias[parent_id]
                lot = 25 + level
                rule = (f"Applicare a ogni target w di {parent_id} il limite max(w, −{cap:g}). "
                        "Conservare ordini e ripetizioni, decisioni e scadenze, lunghi e uscite del genitore. "
                        "Prima del primo ordine restare liquidi.")
                rows.append(dict(parent, id=f"{card}-{2*level+arm+1:02}-LS", card=card, research_group=card,
                                 title=f"Limite short al {100*cap:g}% del NAV su {parent_id}",
                                 research_batch=lot, research_kind="variant", params=dict(parent=parent_id, short_cap=cap),
                                 controls=[parent_id], paired_control=parent_id, entry=rule, exit=parent["exit"],
                                 rule=" ".join((rule, parent["exit"], parent["calendar"])),
                                 hypothesis="Misurare l'effetto di ridurre il rischio short senza modificare il segnale.",
                                 difference="Solo il limite del peso negativo cambia rispetto al genitore LS. È una variante di rischio.",
                                 priority=8000 + 8*lot + 2*rank+arm,
                                 sizing=SIZING + f" Lato short limitato al {100*cap:g}% del NAV per nuova richiesta.",
                                 next_step="Confrontare costo di finanziamento short, drawdown, anni vinti e saldo per entrambi i flussi con il genitore LS."))
    return rows


def cap_orders(orders, cap):
    return {t: dict(order, target=max(order["target"], -cap)) for t, order in orders.items()}


def _next_weekday(day):
    return day + np.where((day + 3) % 7 == 4, 3, 1)


def _shock(close, quantile):
    r = np.r_[np.nan, np.diff(np.log(close))]
    target = np.full(len(close), np.nan)
    side = 0.
    for i in range(65, len(close)):
        if side:
            if side * (close[i] - anchor) >= 0 or i >= expiry:
                side = 0.
        else:
            is_shock = abs(r[i-1]) > np.quantile(abs(r[i-64:i-1]), quantile)
            contained = min(close[i-2:i]) < close[i] < max(close[i-2:i])
            if is_shock and contained:
                side = -np.sign(r[i-1])
                anchor, expiry = close[i-2], i+3
        target[i] = side
    return target


def _clock(bars, t, mid, threshold):
    result = {}
    for i in np.flatnonzero((t % D == 13*H) & ((t//D+3)%7 < 5)):
        if i < 5:
            continue
        ix = slice(i-5, i+1)
        h = t[ix]
        if np.any(np.diff(h) != H) or np.any(bars["first_tick_utc"][ix]-h > 120) or np.any(h+H-bars["last_tick_utc"][ix] > 120):
            continue
        r = np.log(mid[3][ix] / mid[0][ix])
        energy = np.sum(r*r)
        s = np.dot(np.sign(r),r*r)/energy if energy else 0.
        if abs(s) <= threshold:
            continue
        decision = int(t[i]+H)
        result[decision] = dict(target=float(np.sign(s)), style="target", decision_time=decision, valid_until=decision+H-.001)
        close_time = decision + 3*H
        result[close_time] = dict(target=0., style="target", decision_time=decision)
    return result


def _weekday(days, close, occurrences):
    target = np.full(len(days), np.nan)
    if len(days) < 3:
        return target
    r = np.r_[np.nan, np.diff(np.log(close))]
    consecutive = np.r_[False, _next_weekday(days[:-1]) == days[1:]]
    valid = np.flatnonzero(consecutive & np.r_[False,consecutive[:-1]])
    hist = [valid[(days[valid]+3)%7 == wd] for wd in range(5)]
    for i in range(2, len(days)):
        weekday = (_next_weekday(days[i])+3) % 7
        pool = hist[weekday]
        stop = np.searchsorted(pool, i-5, side="right")
        if stop < occurrences:
            continue
        sample = pool[stop-occurrences:stop]
        target[i] = 0.
        direction = np.sign(r[i])
        if not consecutive[i] or direction == 0:
            continue
        states = np.sign(r[sample-1])
        same = r[sample[states==direction]]
        opposite = r[sample[states==-direction]]
        if min(len(same), len(opposite)) >= 6:
            score = np.median(same) - np.median(opposite)
            target[i] = np.sign(score) if abs(score) > .00025 else 0.
    return target


def _residual_tail(close, window):
    r = np.diff(np.log(close))
    target = np.full(len(close), np.nan)
    if len(r) < 42:
        return target
    blocks = np.lib.stride_tricks.sliding_window_view(r, 42)
    x, y = blocks[:, :40], blocks[:, 1:41]
    xmean, ymean = x.mean(axis=1), y.mean(axis=1)
    dx = x - xmean[:, None]
    var = np.sum(dx*dx, axis=1)
    cov = np.sum(dx * (y - ymean[:, None]), axis=1)
    beta = np.divide(cov, var, out=np.zeros_like(cov), where=var>0.)
    innovations = blocks[:, 41] - (ymean + beta * (blocks[:, 40] - xmean))
    if len(innovations) < window:
        return target
    ordered = np.sort(np.lib.stride_tricks.sliding_window_view(innovations, window), axis=1)
    k = window//10
    down = np.maximum(-ordered[:, :k], 0.).mean(axis=1)
    up = np.maximum(ordered[:, -k:], 0.).mean(axis=1)
    score = np.divide(up-down, up+down, out=np.zeros_like(up), where=up+down>0.)
    target[42+window-1:] = np.where(abs(score) > .1, np.sign(score), 0.)
    return target


def build_orders(bars, config):
    card, params = config["card"], config["params"]
    if card in SHORT_CAP_PARENTS:
        parent_card = SHORT_CAP_PARENTS[card]
        allowed = {f"{parent_card}-02-LS", f"{parent_card}-04-LS"}
        if set(params) != {"parent", "short_cap"} or params["parent"] not in allowed or params["short_cap"] not in SHORT_CAPS:
            raise ValueError("Limite short o genitore fuori dalla griglia G127–G130")
        parent = next(row for row in configs() if row["id"] == params["parent"])
        return cap_orders(build_orders(bars, parent), params["short_cap"])
    if card not in SPECS:
        raise ValueError("Scheda fuori dal piano G123–G126")
    key, settings = SPECS[card][3:5]
    if set(params) != {key, "mode"} or params[key] not in settings or params["mode"] not in ("LF", "LS"):
        raise ValueError("Parametro fuori dalla griglia G123–G126")
    t, mid, days, _, _, _, close = daily_view(bars)
    if card == "G124":
        orders = _clock(bars, t, mid, params[key])
    else:
        if card == "G123":
            target = _shock(close, params[key])
        elif card == "G125":
            target = _weekday(days, close, params[key])
        else:
            target = _residual_tail(close, params[key])
        # Il pianificatore comune assegna la scadenza a ogni peso non nullo.
        # Ripristinare il suo segno dopo aver risolto calendari e scadenze.
        orders = _daily_orders(t, days, np.abs(target))
        for order in orders.values():
            day = order["decision_time"]//D-1
            order["target"] = float(target[np.searchsorted(days, day)])
            if card == "G125" and order["target"]:
                order["valid_until"] = int(_next_weekday(day)+1)*D-.001
    if params["mode"] == "LF":
        for order in orders.values():
            if order["target"] < 0:
                order["target"] = 0.
    return orders
