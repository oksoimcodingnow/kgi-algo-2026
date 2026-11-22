"""Daily-bar Volume Profile and TPO proxies for Harvest-R3."""
import math

import numpy as np


def profile(history, time_at_price=False):
    lows = history.Low.to_numpy(dtype=float)
    highs = history.High.to_numpy(dtype=float)
    closes = history.Close.to_numpy(dtype=float)
    volume = history.Volume.to_numpy(dtype=float)
    if (
        len(history) != 20
        or not all(np.isfinite(values).all() for values in (lows, highs, closes, volume))
        or np.any(lows <= 0)
        or np.any(highs < lows)
        or np.any(volume < 0)
    ):
        raise ValueError("Profile requires 20 valid daily bars")
    lo, hi = float(lows.min()), float(highs.max())
    if hi == lo:
        return dict(poc=lo, poc_position=None, val=lo, vah=hi, qualifies=False)
    edges = np.linspace(lo, hi, 31)
    midpoints = (edges[:-1] + edges[1:]) / 2
    weights = np.zeros(30)
    for low, high, amount in zip(lows, highs, volume):
        if low == high:
            row = min(29, int(np.searchsorted(edges, low, side="right") - 1))
            weights[row] += 1 if time_at_price else amount
            continue
        overlap = np.maximum(0, np.minimum(edges[1:], high) - np.maximum(edges[:-1], low))
        if time_at_price:
            weights += overlap > 0
        else:
            weights += amount * overlap / (high - low)
    total = weights.sum()
    if not time_at_price:
        assert math.isclose(total, volume.sum(), rel_tol=1e-12)
    if total <= 0:
        raise ValueError("Profile contains no weight")

    # Resolve a tie that remains after distance to last close toward the lower row.
    peak = weights.max()
    tied = np.flatnonzero(np.isclose(weights, peak, rtol=1e-12, atol=0))
    distances = abs(midpoints[tied] - closes[-1])
    poc_row = int(tied[np.flatnonzero(np.isclose(distances, distances.min(), rtol=1e-12, atol=1e-12))[0]])
    lower = upper = poc_row
    cumulative = weights[poc_row]
    while cumulative < .70 * total:
        left = weights[lower - 1] if lower else -1
        right = weights[upper + 1] if upper < 29 else -1
        if left >= right:
            lower -= 1
            cumulative += left
        else:
            upper += 1
            cumulative += right
    poc = float(midpoints[poc_row])
    position = (poc_row + .5) / 30
    return dict(poc=poc, poc_position=position, val=float(edges[lower]), vah=float(edges[upper + 1]),
                qualifies=bool(position > .66 and closes[-1] >= poc))
