"""Impulse + Oracle Ricerca. Simulazione XAU/USD OANDA su candele M15."""
from AlgorithmImports import *
from collections import deque
from datetime import date, timedelta
from math import floor, fsum


class ResearchFee(FeeModel):
    def get_order_fee(self, parameters):
        return OrderFee(CashAmount(0.25 * float(parameters.order.absolute_quantity), "USD"))


def weighted_mean(window):
    divisor = len(window) * (len(window) + 1) / 2
    return fsum(i * price for i, price in enumerate(window, 1)) / divisor


class ResearchSignal:
    """Zero-lag EMA, bande ATR Wilder, HMA del momentum e canale escluso il bar corrente."""
    def __init__(self, channel):
        self.closes = deque(maxlen=960)
        self.highs = deque(maxlen=channel)
        self.lows = deque(maxlen=channel)
        self.ranges = deque(maxlen=70)
        self.atrs = deque(maxlen=210)
        self.change25 = deque(maxlen=25)
        self.change50 = deque(maxlen=50)
        self.hull = deque(maxlen=7)
        self.momentum = deque(maxlen=4)
        self.ema = self.atr = self.bands = None
        self.trend = 0

    def step(self, high, low, close):
        prev = self.closes[-1] if self.closes else close
        tr = max(high - low, abs(high - prev), abs(low - prev))
        self.ranges.append(tr)
        if len(self.ranges) == 70:
            self.atr = (fsum(self.ranges) / 70 if self.atr is None
                        else self.atr + (tr - self.atr) / 70)
            self.atrs.append(self.atr)
        if len(self.closes) >= 34:
            price = 2 * close - self.closes[-34]
            self.ema = price if self.ema is None else self.ema + 2 / 71 * (price - self.ema)
        if self.atr is not None:
            width = 1.2 * max(self.atrs)
            upper, lower = self.ema + width, self.ema - width
            if self.bands is not None:
                if prev <= self.bands[0] and close > upper:
                    self.trend = 1
                elif prev >= self.bands[1] and close < lower:
                    self.trend = -1
            self.bands = upper, lower
        if len(self.closes) >= 50:
            change = close - self.closes[-50]
            self.change25.append(change)
            self.change50.append(change)
            if len(self.change50) == 50:
                self.hull.append(2 * weighted_mean(self.change25) - weighted_mean(self.change50))
                if len(self.hull) == 7:
                    self.momentum.append(weighted_mean(self.hull))
        self.closes.append(close)
        result = None
        if len(self.closes) == 960 and len(self.highs) == self.highs.maxlen:
            a, b, c, d = self.momentum
            ma = fsum(self.closes) / 960
            long_signal = self.trend == 1 and c <= a and d > b and d < 0 and close > ma
            short_signal = self.trend == -1 and c >= a and d < b and d > 0 and close < ma
            side = int(long_signal) - int(short_signal)
            result = (side, close < min(self.lows), close > max(self.highs), self.atr)
        self.highs.append(high)
        self.lows.append(low)
        return result


class ImpulseOracleResearch(QCAlgorithm):
    def initialize(self):
        if self.live_mode:
            raise ValueError("Progetto solo backtest.")
        start = date.fromisoformat(self.get_parameter("start") or "2022-01-01")
        end = date.fromisoformat(self.get_parameter("end") or "2023-12-31")
        channel = int(self.get_parameter("exit-bars") or 240)
        self.stop_atr = float(self.get_parameter("stop-atr") or 3)
        if end < start or not 1 <= channel <= 960 or self.stop_atr <= 0:
            raise ValueError("Intervallo, exit-bars o stop-atr non validi.")
        self.set_start_date(start.year, start.month, start.day)
        self.set_end_date(end.year, end.month, end.day)
        self.set_time_zone("Europe/London")
        self.set_cash(10000)
        security = self.add_cfd("XAUUSD", Resolution.MINUTE, Market.OANDA,
                                fill_forward=False, leverage=1)
        self.gold = security.symbol
        if security.symbol_properties.contract_multiplier != 1:
            raise ValueError("Questo modello richiede un contratto pari a un'oncia.")
        security.set_fee_model(ResearchFee())
        self.tick = float(security.symbol_properties.minimum_price_variation)
        self.lot = float(security.symbol_properties.lot_size)
        self.set_benchmark(self.gold)
        self.indicators = ResearchSignal(channel)
        self.pending = self.stop_ticket = None
        self.valid_bars = self.signals = 0
        self.consolidate(self.gold, timedelta(minutes=15), self._on_bar)
        self.set_warm_up(timedelta(days=35))

    def _on_bar(self, bar):
        if bar.bid is None or bar.ask is None:
            return
        high, low, close = float(bar.high), float(bar.low), float(bar.close)
        signal = self.indicators.step(high, low, close)
        if self.is_warming_up or signal is None:
            return
        self.valid_bars += 1
        side, exit_long, exit_short, atr = signal
        held = float(self.portfolio[self.gold].quantity)
        equity = float(self.portfolio.total_portfolio_value) - 0.25 * abs(held)
        distance = max(1, floor(self.stop_atr * atr / self.tick + 0.5)) * self.tick
        ounces = floor(min(0.85 * equity / close, 0.0075 * equity / distance))
        quantity = floor(ounces / self.lot) * self.lot
        if side and held * side <= 0 and quantity > 0:
            tag = "BUY" if side == 1 else "SELL"
            self.pending = (self.utc_time, side * quantity, distance, tag)
            self.signals += 1
            self.log(f"{tag} | {self.time:%Y-%m-%d %H:%M} Europe/London")
        elif (held > 0 and exit_long) or (held < 0 and exit_short):
            self.pending = (self.utc_time, 0, 0, "Uscita canale")

    def on_data(self, data):
        if self.pending is None or self.utc_time <= self.pending[0]:
            return
        bar = data.quote_bars.get(self.gold)
        if bar is None or bar.bid is None or bar.ask is None:
            return
        _, target, distance, tag = self.pending
        self.pending = None
        delta = target - float(self.portfolio[self.gold].quantity)
        if not delta:
            return
        # Il market order sincrono si riempie sulla quote successiva alla decisione.
        order = self.market_order(self.gold, delta, tag=tag)
        if order.status != OrderStatus.FILLED:
            self.error(f"Ordine {tag} non eseguito: {order.status}")
            return
        if self.stop_ticket is not None:
            if self.stop_ticket.status not in (OrderStatus.FILLED, OrderStatus.CANCELED, OrderStatus.INVALID):
                self.stop_ticket.cancel("Sostituzione dopo cambio posizione")
            self.stop_ticket = None
        if target:
            sign = 1 if target > 0 else -1
            stop = round((float(order.average_fill_price) - sign * distance) / self.tick) * self.tick
            self.stop_ticket = self.stop_market_order(self.gold, -target, stop, tag="STOP")

    def on_end_of_algorithm(self):
        self.set_runtime_statistic("Segnali di ingresso", str(self.signals))
        self.set_runtime_statistic("Barre M15 valutate", str(self.valid_bars))
        if not self.valid_bars:
            self.log("Storico insufficiente per valutare 960 barre M15.")
