"""PRACTICE ONLY, never submit. Fast_harvest with: GOAL, CAP, LOTS, ALL_SLEEVE, SAME_DAY = 1.005, 500, 4, True, False"""
from strategy.Fast_harvest import Fast_harvest


class Fast_B(Fast_harvest):
    GOAL, CAP, LOTS, ALL_SLEEVE, SAME_DAY = 1.005, 500, 4, True, False
    plans = {}
