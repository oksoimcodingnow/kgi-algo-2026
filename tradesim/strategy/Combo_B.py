"""PRACTICE ONLY. Combo: 2 fast stocks (cheapest tick), 3 slow, no fast cap."""
from strategy.Combo import Combo


class Combo_B(Combo):
    FAST_STOCKS, FAST_CAP = 2, 10_000
    plans = {}
