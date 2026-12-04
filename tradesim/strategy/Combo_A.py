"""PRACTICE ONLY. Combo: all 5 fast until 250 fast trades, then plan D."""
from strategy.Combo import Combo


class Combo_A(Combo):
    FAST_STOCKS, FAST_CAP = 5, 250
    plans = {}
