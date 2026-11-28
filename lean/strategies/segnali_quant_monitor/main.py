"""Replay locale XAU/USD dei livelli Quant Monitor, su quote OANDA-format a un minuto."""
from AlgorithmImports import *
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path


class PerOunceFee(FeeModel):
    def get_order_fee(self, parameters):
        fee = abs(parameters.order.quantity) * 0.05
        return OrderFee(CashAmount(fee, "USD"))


class QuantMonitorSignalReplay(QCAlgorithm):
    def initialize(self):
        if self.live_mode:
            raise RuntimeError("Il replay funziona solo nel backtest.")
        first = date.fromisoformat(self.get_parameter("start") or "2026-10-27")
        last = date.fromisoformat(self.get_parameter("end") or "2026-11-13")
        if first > last:
            raise ValueError("Intervallo invertito")
        room = (self.get_parameter("room") or "NINJA").upper()
        if room not in {"NINJA", "TITAN", "AURUM", "APEX", "SNIPER"}:
            raise ValueError("Sala sconosciuta")
        self.set_start_date(first.year, first.month, first.day)
        self.set_end_date(last.year, last.month, last.day)
        self.set_time_zone(TimeZones.UTC)
        self.set_cash(10000)
        gold = self.add_cfd("XAUUSD", Resolution.MINUTE, Market.OANDA, fill_forward=False)
        gold.set_fee_model(PerOunceFee())
        gold.set_leverage(1)
        self.gold = gold.symbol
        self.set_benchmark(self.gold)
        source = self.get_parameter("signal-set") or "archive"
        if source not in {"archive", "observed"}:
            raise ValueError("Archivio segnali sconosciuto")
        filename = "signals.json" if source == "archive" else "observed.json"
        name = Path(Globals.data_folder) / "custom" / "quant-monitor" / filename
        book = json.loads(name.read_text(encoding="utf-8"))
        if book["schema"] != 1:
            raise ValueError("Versione archivio segnali sconosciuta")
        self.events = []
        for row in book["signals"]:
            known = datetime.fromisoformat(row["known_at"]).astimezone(timezone.utc).replace(tzinfo=None)
            if row["room"] == room and first <= known.date() <= last:
                self.events.append((known, row))
        self.events.sort(key=lambda event: (event[0], event[1]["id"]))
        self.index = self.filled = self.busy = self.expired = 0
        self.pending = []
        self.active = None

    def on_data(self, data):
        quote = data.quote_bars.get(self.gold)
        if quote is None or quote.bid is None or quote.ask is None or quote.is_fill_forward:
            return
        now = self.utc_time.replace(tzinfo=None)
        bid, ask = float(quote.bid.close), float(quote.ask.close)
        if bid <= 0 or ask < bid:
            return
        # Until strictly after the version timestamp, an event cannot affect orders.
        while self.index < len(self.events) and self.events[self.index][0] < now:
            self.pending.append(self.events[self.index])
            self.index += 1
        if self.active is not None:
            self.busy += len(self.pending)
            self.pending.clear()
            known, row = self.active
            long = row["side"] == "BUY"
            price = bid if long else ask
            if (price <= row["sl"] if long else price >= row["sl"]):
                reason = "SL"
            elif (price >= row["tp1"] if long else price <= row["tp1"]):
                reason = "TP1"
            elif now >= known + timedelta(hours=4):
                reason = "Scadenza"
            else:
                return
            qty = self.portfolio[self.gold].quantity
            if qty and self.market_order(self.gold, -qty, tag=reason).status == OrderStatus.FILLED:
                self.active = None
            return

        remaining = []
        for event in self.pending:
            known, row = event
            if now >= known + timedelta(hours=4):
                self.expired += 1
                continue
            if self.active is not None:
                self.busy += 1
                continue
            long = row["side"] == "BUY"
            price = ask if long else bid
            if row["entry_low"] <= price <= row["entry_high"]:
                ticket = self.market_order(self.gold, 1 if long else -1, tag=row["side"])
                if ticket.status == OrderStatus.FILLED:
                    self.filled += 1
                    self.active = event
                    self.busy += len(remaining)
                    remaining.clear()
                    continue
            remaining.append(event)
        self.pending = remaining

    def on_end_of_algorithm(self):
        for name, value in (("Segnali archivio nel periodo", len(self.events)),
                            ("Segnali visti su quotazioni", self.index),
                            ("Ingressi", self.filled), ("Occupata", self.busy),
                            ("Scaduti", self.expired), ("Pendenti", len(self.pending)),
                            ("Posizione aperta", int(self.active is not None))):
            self.set_summary_statistic(name, str(value))
