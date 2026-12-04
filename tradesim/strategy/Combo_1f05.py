"""PRACTICE ONLY. Combo: 1 fast stock(s) at +0.5%, the rest plan D; no fast cap."""
from strategy.Combo import Combo


class Combo_1f05(Combo):
    FAST_STOCKS, FAST_CAP, FAST_GOAL = 1, 10_000, 1.005
    plans = {}
