"""PRACTICE ONLY, never submit. Active_hybrid with no fast sleeve; the core itself is traded fast (like Fast_C):
Harvest +0.5% gross, same-day buy-back, no trade cap, 16 lots."""
from strategy.Active_hybrid import Active_hybrid


class Active_core(Active_hybrid):
    FAST_MONEY = 0
    CORE_GOAL, CORE_CAP, CORE_SAME_DAY = 1.005, 10_000, True
    plans = {}
