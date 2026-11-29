"""PRACTICE ONLY, never submit. Our bot with only the Harvest cap raised from 20 to 30."""
from strategy.Fast_harvest import Fast_harvest


class Fast_D(Fast_harvest):
    GOAL, CAP, LOTS, ALL_SLEEVE, SAME_DAY = 1.01, 30, 4, False, False
    plans = {}
