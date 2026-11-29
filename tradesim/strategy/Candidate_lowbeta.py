"""PRACTICE ONLY, never submit. Candidate that always uses Low beta 5 at 80%."""
from strategy.Candidate import Candidate


class Candidate_lowbeta(Candidate):
    FORCE_LOW_BETA = True
    plans = {}
