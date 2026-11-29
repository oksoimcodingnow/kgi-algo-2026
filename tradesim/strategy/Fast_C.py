"""PRACTICE ONLY, never submit. Fast_harvest with: GOAL, CAP, LOTS, ALL_SLEEVE, SAME_DAY = 1.005, 500, 8, True, True"""
from strategy.Fast_harvest import Fast_harvest


class Fast_C(Fast_harvest):
    GOAL, CAP, LOTS, ALL_SLEEVE, SAME_DAY = 1.005, 500, 8, True, True
    plans = {}
