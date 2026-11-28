"""Controllo indipendente FX-01. Usa soltanto i prezzi di sviluppo di gennaio 2010."""
from AlgorithmImports import *
from collections import deque
from datetime import date
from math import fsum
import json


class ForexFee(FeeModel):
    def __init__(self, quotes):
        super().__init__()
        self.quotes = quotes

    def get_order_fee(self, parameters):
        asset = parameters.security
        mid = self.quotes.get(asset.symbol.value, float(asset.price))
        base_usd = 1 if asset.symbol.value == "USDJPY" else mid
        fee = float(parameters.order.absolute_quantity) * base_usd * 30 / 1_000_000
        return OrderFee(CashAmount(fee, "USD"))


class PipSlippage:
    def get_slippage_approximation(self, asset, order):
        return 0.15 * (0.01 if asset.symbol.value == "USDJPY" else 0.0001)


class ForexTrendUnitCheck(QCAlgorithm):
    def initialize(self):
        if self.live_mode:
            raise ValueError("Questo algoritmo richiede la simulazione storica.")
        self.set_time_zone("UTC")
        self.set_start_date(2010, 1, 3)
        self.set_end_date(2010, 1, 29)
        self.set_cash(10000)
        self.set_brokerage_model(BrokerageName.OANDA_BROKERAGE, AccountType.MARGIN)
        self.assets = {}
        self.opening_mid = {}
        self.closes = {}
        self.signal = {}
        self.positions = {}
        self.budget_date = None
        self.budget_equity = 0
        self.orders_log = []
        self.observations = {}
        self.bars_read = {}
        self.ticks_read = {}
        for pair in ("EURUSD", "GBPUSD", "USDJPY"):
            self.add_forex(pair, Resolution.HOUR, Market.OANDA, fill_forward=False, leverage=1)
            security = self.add_forex(pair, Resolution.TICK, Market.OANDA, fill_forward=False, leverage=1)
            security.set_fee_model(ForexFee(self.opening_mid))
            security.set_slippage_model(PipSlippage())
            self.assets[pair] = security.symbol
            self.closes[pair] = deque(maxlen=48)
            self.bars_read[pair] = self.ticks_read[pair] = 0
        self.set_benchmark(lambda time: 1.0)

    def on_data(self, data):
        now = self.time
        for pair, symbol in self.assets.items():
            bar = data.quote_bars.get(symbol)
            if bar is None:
                continue
            self.bars_read[pair] += 1
            self.closes[pair].append((float(bar.ask.close)+float(bar.bid.close))/2)
            if (now.hour, now.minute) == (8,0) and len(self.closes[pair]) == 48:
                window = list(self.closes[pair])
                diff = fsum(window[-12:])/12 - fsum(window)/48
                self.signal[pair] = (now.date(),(diff > 0) - (diff < 0))
        for pair, symbol in self.assets.items():
            if symbol not in data.ticks:
                continue
            tick = data.ticks[symbol][-1]
            self.ticks_read[pair] += len(data.ticks[symbol])
            if now.date() <= date(2010,1,11) or now.weekday() > 4:
                continue
            bid, ask = float(tick.bid_price), float(tick.ask_price)
            if pair in self.positions and (now.date() > self.positions[pair][1] or now.hour >= 16):
                quantity, _ = self.positions.pop(pair)
                self._place(pair, -quantity, "close", bid, ask)
            if now.hour != 8 or pair in self.positions or self.signal.get(pair,(None,0))[0] != now.date():
                continue
            if self.budget_date != now.date():
                self.budget_date = now.date()
                self.budget_equity = float(self.portfolio.total_portfolio_value)
            base_value = 1.0 if pair == "USDJPY" else (bid+ask)/2
            quantity = int(0.30*self.budget_equity/(1000*base_value))*1000*self.signal[pair][1]
            if quantity:
                self.positions[pair] = (quantity, now.date())
                self._place(pair, quantity, "open", bid, ask)

    def _place(self, pair, quantity, action, bid, ask):
        self.opening_mid[pair] = (bid + ask) / 2
        ticket = self.market_order(self.assets[pair], quantity, tag=action)
        if ticket.status != OrderStatus.FILLED:
            raise ValueError(f"Ordine {ticket.order_id} di {pair}: {ticket.status}")
        self.observations[ticket.order_id] = (bid, ask)

    def on_order_event(self, event):
        if event.status != OrderStatus.FILLED:
            return
        order = self.transactions.get_order_by_id(event.order_id)
        self.orders_log.append(dict(id=event.order_id, pair=event.symbol.value, time=event.utc_time.isoformat(),
                                    action=order.tag, base_units=float(event.fill_quantity),
                                    fill=float(event.fill_price), fee_usd=float(event.order_fee.value.amount)))

    def on_end_of_algorithm(self):
        for order in self.orders_log:
            order["bid"], order["ask"] = self.observations[order["id"]]
        cash = {c: {"amount":float(self.portfolio.cash_book[c].amount),
                    "usd_rate":float(self.portfolio.cash_book[c].conversion_rate)} for c in ("USD","EUR","GBP","JPY")}
        report = dict(orders=self.orders_log, cash=cash, end_value_usd=float(self.portfolio.total_portfolio_value),
                      hour_counts=self.bars_read, tick_counts=self.ticks_read, open_positions=self.positions)
        self.object_store.save("check.json", json.dumps(report, indent=2))
