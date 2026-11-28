"""Seconda ricognizione GOLD. Sei confronti appaiati su chiusure giornaliere."""
import numpy as np

from .signals import D, H, change_positions, daily_view, lag, norm, roll, timed

DATA = ("XAU/USD H1 bid/ask congelato; D1 feriale UTC con almeno 12 ore quotate. "
        "Decisione dopo la chiusura UTC; esecuzioni al primo lato osservabile successivo.")
SIZING = "Un solo conto USD, target long da 0 a 1, once intere, esposizione iniziale massima 1×. Nessuno stop di prezzo."
COSTS = ("GOLD-01 base, avverso e neutro; spread bid/ask, commissioni, slippage e "
         "finanziamento distinti; ciascuno con 500 USD mensili e con zero.")
GATE = ("Superare il PAC dello stesso oro per TWR netto in ogni anno completo 2011–2025, "
        "saldo finale superiore con flussi e drawdown massimo 35%; validazione come da protocollo.")
FAMILY = {"A":"Trend e persistenza", "B":"Breakout e continuazione",
          "C":"Ritorno alla media", "E":"Regimi", "H":"Modelli predittivi"}


def _pair(card, family, title, hypothesis, difference, entry, exit_rule, controls, settings):
    return dict(card=card, family=family, title=title, hypothesis=hypothesis,
                difference=difference, entry=entry, exit=exit_rule, controls=controls, settings=settings)


PAIRS = (
    _pair("G083", "A", "Momentum graduato per rumore storico",
          "Una variazione debole rispetto alla dispersione del percorso merita un peso ridotto.",
          "G003 assegna l'intero capitale al segno; il peso qui cresce con il rapporto segnale/rumore.",
          "Peso = log(C/C[-60]) diviso per k × radice(60) × deviazione standard popolazione "
          "degli ultimi 60 rendimenti log. Troncare il peso fra zero e uno ogni seduta.",
          "Ridurre il peso con l'intensità del segnale; restare cash con numeratore non positivo o dispersione nulla.",
          ["G003-01-LF"], [dict(n=60, saturation=1.), dict(n=60, saturation=2.)]),
    _pair("G084", "A", "Trend con fascia di ingresso e uscita in ATR",
          "Un margine d'ingresso commisurato alle oscillazioni del giorno può ridurre i falsi cambi di lato.",
          "G001 usa una fascia percentuale simmetrica. Qui la distanza segue l'ATR, con una soglia di ingresso fissa e due uscite.",
          "A chiusura, long al superamento di SMA100 precedente + 1 ATR20 precedente. "
          "L'ATR è la media dei true range delle sedute; conservare lo stato nella fascia.",
          "Cash sotto SMA100 precedente meno exit_atr × ATR20 precedente. Ribilanciamento D1.",
          ["G001-01-LF","G001-02-LF"], [dict(average=100, atr=20, entry_atr=1., exit_atr=0.),
                                         dict(average=100, atr=20, entry_atr=1., exit_atr=.5)]),
    _pair("G085", "B", "Rottura dopo contrazione geometrica del canale",
          "Una fascia di cinque sedute stretta rispetto al canale mensile può precedere una rottura persistente.",
          "G011 usa volatilità dei rendimenti e G037 un percentile ATR. Qui il filtro misura la larghezza dei due canali di prezzo.",
          "Dopo 20 sedute concluse, se (H5−L5)/(H20−L20) <= cap usando solo giorni precedenti, "
          "long sulla chiusura sopra H20. Un denominatore nullo blocca l'ingresso.",
          "Cash su chiusura sotto il minimo delle 10 sedute precedenti. Mantenere lo stato fra gli eventi.",
          ["G009-01-LF","G011-01-LF","G037-01-LF"], [dict(small=5, channel=20, exit_days=10, cap=.45),
                                                       dict(small=5, channel=20, exit_days=10, cap=.60)]),
    _pair("G086", "C", "Rientro nelle bande dopo oscillazioni laterali",
          "Il rientro da una deviazione negativa può funzionare meglio quando il cammino precedente era laterale.",
          "Aggiunge al rientro di G018 un filtro di efficienza misurato prima dello sconfinamento. G035 usa volatilità e stop.",
          "Quando lo z-score su media e deviazione delle 20 chiusure precedenti risale sopra −2 "
          "dopo essere stato <= −2, long se l'efficienza a 20 sedute chiusa due sedute prima è <= cap. "
          "Efficienza = spostamento assoluto / somma dei movimenti assoluti dei log prezzi.",
          "Uscita al raggiungimento di z>=0 o dopo cinque sedute dal segnale, prima eventualità.",
          ["G018-01-LF","G035-01-LF","G038-01-LF"], [dict(n=20, z=2., efficiency_cap=.25, hold=5),
                                                       dict(n=20, z=2., efficiency_cap=.35, hold=5)]),
    _pair("G087", "E", "Persistenza misurata su due scale temporali",
          "Il rapporto tra le varianze delle variazioni a cinque e a una seduta può distinguere persistenza e riassorbimento.",
          "G039 considera un singolo ritardo. Qui più ritardi contribuiscono al rapporto; la coppia isola l'attivazione nel regime antipersistente.",
          "Prima del segnale giornaliero, calcolare VR = varianza degli ultimi 100 rendimenti log a 5 sedute "
          "sovrapposti / (5 × varianza degli ultimi 100 rendimenti a 1). Se VR>1,2 long con "
          "momentum a 20 sedute positivo. Se VR<0,8 la variante reversion apre long con momentum a 5 sedute negativo.",
          "Cash negli altri casi, incluso denominatore nullo. Riesame D1.",
          ["G039-01-LF","G003-02-LF"], [dict(n=100, hi=1.2, lo=.8, reversion=False),
                                          dict(n=100, hi=1.2, lo=.8, reversion=True)]),
    _pair("G088", "H", "Previsione a cinque sedute con etichette disgiunte",
          "Posizione nel canale, sua contrazione e momentum possono aggiungere informazione al solo rendimento medio quinquiseduta.",
          "G058 stima il rendimento a un giorno. Qui la previsione e il ribilanciamento sono a cinque sedute; "
          "il controllo appaiato prevede la sola media sullo stesso training.",
          "Dalla seduta di indice 185 (zero-based) e ogni quinta seduta successiva, stimare su 32 "
          "rendimenti log a 5 sedute non sovrapposti, l'ultimo concluso cinque sedute prima. La baseline usa la media; "
          "ridge minimizza la somma degli errori quadrati + 8 × norma dei coefficienti al quadrato, intercetta libera. "
          "Feature al close: posizione fra L20 e H20, larghezza canale 5/20 e momentum log a 20. "
          "Standardizzare le feature soltanto sul training. Long con previsione >0,001.",
          "Alla successiva revisione ridurre a zero se la previsione non supera 0,001. Mantenere fino a nuova revisione.",
          ["G058-01-LF","G003-02-LF"], [dict(model="mean", observations=32, horizon=5, embargo=5, ridge=8., threshold=.001),
                                         dict(model="ridge", observations=32, horizon=5, embargo=5, ridge=8., threshold=.001)]),
)


def cards():
    output = []
    for record in PAIRS:
        item = {k:v for k,v in record.items() if k != "settings"}
        item.update(id=item["card"], family_title=FAMILY[item["family"]], rule=item["entry"]+" "+item["exit"],
                    sizing=SIZING, data=DATA, costs=COSTS, criterion=GATE,
                    dependencies=["H1 XAUUSD sorgente congelata"], direction="LF", timeframe="D1",
                    extension=True, reason="", status="pending", next_step="Confronto appaiato con soglie e controlli preregistrati.")
        output.append(item)
    return output


def configs():
    output = []
    for rank, (card, pair) in enumerate(zip(cards(), PAIRS, strict=True)):
        aliases = [f"{card['card']}-{i+1:02}-LF" for i in range(2)]
        for i, params in enumerate(pair["settings"]):
            output.append(dict(card, id=aliases[i], paired_with=aliases[1-i],
                               priority=310+20*i+rank, params=params.copy()))
    return output


def _channel(high, low, n):
    return roll(high, n, np.max), roll(low, n, np.min)


def _fit_five_day(close, features, i, p):
    step = p["horizon"]
    last = i - p["embargo"] - step
    origins = last - step*np.arange(p["observations"]-1, -1, -1)
    labels = np.log(close[origins+step]/close[origins])
    intercept = labels.mean()
    if p["model"] == "mean":
        return intercept
    train = features[origins]
    center, scale = train.mean(axis=0), train.std(axis=0)
    scale = np.where(scale > 1e-12, scale, 1.)
    design = (train-center)/scale
    coefficients = np.linalg.solve(design.T@design + p["ridge"]*np.eye(design.shape[1]), design.T@(labels-intercept))
    return intercept + (features[i]-center)/scale @ coefficients


def _targets(card, high, low, close, p):
    log_price = np.log(close)
    returns = log_price - lag(log_price)
    zero = np.zeros(len(close))
    if card == "G083":
        n = p["n"]
        strength = norm(log_price-lag(log_price,n), zero, np.sqrt(n)*p["saturation"]*roll(returns,n,np.std))
        weights = np.clip(np.nan_to_num(strength), 0, 1)
        warmup = n
    elif card == "G084":
        previous = lag(close)
        tr = np.maximum(high-low, np.maximum(abs(high-previous),abs(low-previous)))
        atr = lag(roll(tr,p["atr"],np.mean))
        basis = lag(roll(close,p["average"],np.mean))
        weights = change_positions(close>basis+p["entry_atr"]*atr, close<basis-p["exit_atr"]*atr)
        warmup = p["average"]
    elif card == "G085":
        upper, lower = _channel(high, low, p["channel"])
        narrow_high, narrow_low = _channel(high, low, p["small"])
        compressed = lag(norm(narrow_high-narrow_low,zero,upper-lower)) <= p["cap"]
        weights = change_positions(compressed & (close>lag(upper)),close<lag(roll(low,p["exit_days"],np.min)))
        warmup = p["channel"]
    elif card == "G086":
        n = p["n"]
        score = norm(close, lag(roll(close,n,np.mean)), lag(roll(close,n,np.std)))
        efficiency = norm(abs(log_price-lag(log_price,n)), zero, roll(abs(returns),n,np.sum))
        enter = (lag(score) <= -p["z"]) & (score > -p["z"]) & (lag(efficiency,2) <= p["efficiency_cap"])
        weights = timed(enter,score>=0,p["hold"])
        warmup = n+2
    elif card == "G087":
        n = p["n"]
        five = log_price-lag(log_price,5)
        ratio = lag(norm(roll(five,n,np.var),zero,5*roll(returns,n,np.var)))
        continuation = (ratio>p["hi"]) & (log_price>lag(log_price,20))
        reversal = p["reversion"] & (ratio<p["lo"]) & (five<0)
        weights = (continuation | reversal).astype(float)
        warmup = n+5
    elif card == "G088":
        upper, lower = _channel(high,low,20)
        u5, l5 = _channel(high,low,5)
        span = upper-lower
        location = np.divide(close-lower, span, out=np.full(len(close),.5), where=span>0)
        contraction = np.divide(u5-l5, span, out=np.zeros(len(close)), where=span>0)
        features = np.column_stack((location, contraction, log_price-lag(log_price,20)))
        weights = np.full(len(close), np.nan)
        warmup = 20 + p["observations"]*p["horizon"] + p["embargo"]
        for i in range(warmup,len(close),p["horizon"]):
            weights[i] = float(_fit_five_day(close,features,i,p) > p["threshold"])
    else:
        raise ValueError(card)
    weights[:warmup] = np.nan
    return weights


def build_orders(bars, config):
    """Venerdì decide a mezzanotte UTC, con primo bordo ammissibile il lunedì."""
    ts, _, days, _, high, low, close = daily_view(bars)
    weights = _targets(config["card"], high, low, close, config["params"])
    weekday_hours = ts[((ts//D+3)%7)<5]
    orders = {}
    for i in np.flatnonzero(np.isfinite(weights)):
        decision = int(days[i]+1)*D
        earliest = decision
        while (earliest//D+3)%7 >= 5:
            earliest += D
        index = np.searchsorted(weekday_hours, earliest)
        if index >= len(weekday_hours):
            continue
        opening = int(weekday_hours[index])
        weight = float(weights[i])
        order = dict(target=weight, style="target", decision_time=decision)
        if weight > 0:
            if opening >= earliest+72*H:
                continue
            order["valid_until"] = earliest+72*H-.001
        orders[opening] = order
    return orders
