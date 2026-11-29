"""PRACTICE ONLY, never submit. Low beta 5 at 80% with Harvest in 8 lots, goal 1.02."""
from strategy.Candidate import Candidate


class Candidate_lb8g2(Candidate):
    FORCE_LOW_BETA = True
    LOTS, GOAL = 8, 1.02
    plans = {}
