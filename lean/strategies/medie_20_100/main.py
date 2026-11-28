"""Medie a 20 e 100 sedute. Backtest XAU/USD con quote OANDA al minuto."""
from AlgorithmImports import *
from collections import deque
from datetime import date, timedelta
from math import floor, fsum


class GoldFee(FeeModel):
    def get_order_fee(self, parameters):
        return OrderFee(CashAmount(0.05 * float(parameters.order.absolute_quantity), "USD"))


class GoldSessionAverages(QCAlgorithm):
    def initialize(self):
        if self.live_mode:
            raise ValueError("Progetto solo backtest.")
        start = date.fromisoformat(self.get_parameter("start") or "2022-01-01")
        end = date.fromisoformat(self.get_parameter("end") or "2023-12-31")
        self.fast_period = int(self.get_parameter("fast") or 20)
        self.slow_period = int(self.get_parameter("slow") or 100)
        self.deposit = float(self.get_parameter("monthly-deposit") or 500)
        if end < start or not 1 <= self.fast_period < self.slow_period or self.deposit <= 0:
            raise ValueError("Servono start <= end, 1 <= fast < slow e un versamento positivo.")
        self.set_start_date(start.year, start.month, start.day)
        self.set_end_date(end.year, end.month, end.day)
        self.set_time_zone("Europe/London")
        self.set_cash(10000)
        security = self.add_cfd("XAUUSD", Resolution.MINUTE, Market.OANDA,
                                fill_forward=False, leverage=1)
        self.gold = security.symbol
        if security.symbol_properties.contract_multiplier != 1:
            raise ValueError("Questo modello richiede un contratto pari a un'oncia.")
        security.set_fee_model(GoldFee())
        # Evita il benchmark azionario implicito, anche nelle esecuzioni offline.
        self.set_benchmark(self.gold)
        self.set_warm_up(timedelta(days=2 * self.slow_period + 14))
        self.closes = deque(maxlen=self.slow_period)
        self.last_day = None
        self.last_month = None
        self.want_gold = False
        self.previous_regime = None
        self.pending = None
        self.active_cash = self.pac_cash = 0.0
        self.active_oz = self.pac_oz = 0.0
        self.paid_in = 0.0
        self.signal_count = 0

    def on_data(self, data):
        bar = data.quote_bars.get(self.gold)
        if bar is None or bar.bid is None or bar.ask is None:
            return
        now = self.time  # Fine della barra minuto, ora locale di Londra, DST incluso.
        bid, ask = float(bar.bid.close), float(bar.ask.close)
        if bid <= 0 or ask < bid:
            return
        if self.pending and now > self.pending[0]:
            _, target, monthly, tag = self.pending
            self.pending = None
            self._execute(target, monthly, tag, bid, ask)
        if now.weekday() >= 5 or (now.month, now.day) in ((1, 1), (12, 25)):
            return
        if (now.hour, now.minute) != (16, 0) or now.date() == self.last_day:
            return
        if self.last_day is not None and (now.date() - self.last_day).days > 10:
            self.closes.clear()
            self.previous_regime = None
        self.last_day = now.date()
        self.closes.append((bid + ask) / 2)
        ready = len(self.closes) == self.slow_period
        previous = self.previous_regime
        target = False
        if ready:
            fast = fsum(list(self.closes)[-self.fast_period:]) / self.fast_period
            slow = fsum(self.closes) / self.slow_period
            target = fast > slow
            self.previous_regime = target
        if self.is_warming_up:
            return
        month = (now.year, now.month)
        monthly = month != self.last_month
        first = self.last_month is None
        self.last_month = month
        tag = ""
        if target != self.want_gold:
            tag = "BUY" if target else "SELL"
            if first and previous == target and target:
                tag = "INIT LONG"
            if tag in ("BUY", "SELL"):
                self.signal_count += 1
            self.log(f"{tag} | {now:%Y-%m-%d %H:%M} Europe/London")
        if tag or monthly:
            self.pending = (now, target, monthly, tag)
        self.want_gold = target
        if ready:
            self.plot("Medie USD", "Veloce", fast)
            self.plot("Medie USD", "Lenta", slow)
        # NAV liquidabile; i versamenti virtuali non alterano le statistiche LEAN.
        self.plot("Conti con versamenti USD", "Strategia", self.active_cash + self.active_oz * (bid - 0.05))
        self.plot("Conti con versamenti USD", "PAC", self.pac_cash + self.pac_oz * (bid - 0.05))
        self.plot("Conti con versamenti USD", "Versato", self.paid_in)

    def _execute(self, target, monthly, tag, bid, ask):
        # Il segnale era già fissato alla chiusura precedente. LEAN usa il bid/ask
        # dell'attuale minuto per l'ordine; anche i due conti usano la stessa quote.
        if tag:
            desired = 1 if target else 0
            delta = desired - self.portfolio[self.gold].quantity
            if delta:
                self.market_order(self.gold, delta, tag=tag)
        if monthly:
            self.active_cash += self.deposit
            self.pac_cash += self.deposit
            self.paid_in += self.deposit
            units = floor(1000 * self.pac_cash / (ask + 0.05)) / 1000
            self.pac_cash -= units * (ask + 0.05)
            self.pac_oz += units
        if target:
            units = floor(1000 * self.active_cash / (ask + 0.05)) / 1000
            self.active_cash -= units * (ask + 0.05)
            self.active_oz += units
        elif self.active_oz:
            self.active_cash += self.active_oz * (bid - 0.05)
            self.active_oz = 0.0

    def on_end_of_algorithm(self):
        self.set_runtime_statistic("Segnali BUY/SELL", str(self.signal_count))
        self.set_runtime_statistic("Versamenti virtuali USD", f"{self.paid_in:.2f}")
        if len(self.closes) < self.slow_period:
            self.log(f"Storico insufficiente: {len(self.closes)}/{self.slow_period} chiusure.")
