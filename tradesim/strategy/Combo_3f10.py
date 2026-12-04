"""PRACTICE ONLY. Combo: 3 fast stock(s) at +1.0%, the rest plan D; no fast cap."""
from strategy.Combo import Combo


class Combo_3f10(Combo):
    FAST_STOCKS, FAST_CAP, FAST_GOAL = 3, 10_000, 1.01
    plans = {}
