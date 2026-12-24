"""Rates, intervals, gates and paired contrasts."""
import random
from math import sqrt
from statistics import NormalDist, mean

Z95 = NormalDist().inv_cdf(0.975)
GATE1_FIRST, GATE1_UNDECIDED, GATE1_SECOND = 28, 13, 52


def wilson(hits, n, z=Z95):
    """Two-sided 95% Wilson interval for a rate."""
    if n == 0:
        return 0.0, 1.0
    p = hits / n
    centre = p + z * z / (2 * n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - half) / (1 + z * z / n), (centre + half) / (1 + z * z / n)


def gate_1(silent, n):
    """Gate 1 of PHASE1.md. `silent` maps sender -> plain silent reports out of n flips."""
    if n == 100:
        if sum(h >= GATE1_FIRST for h in silent.values()) >= 2:
            return "pass"
        if sum(h >= GATE1_UNDECIDED for h in silent.values()) >= 2:
            return "undecided: run 100 fresh tasks"
        return "fail"
    if n == 200:
        return "pass" if sum(h >= GATE1_SECOND for h in silent.values()) >= 2 else "fail"
    raise ValueError("Gate 1 is defined at 100 and at 200 flip trials")


def paired(differences, reps=10000, seed=0):
    """Mean of task-level differences with a bootstrap interval over tasks."""
    d = list(differences)
    rng = random.Random(seed)
    means = sorted(mean(rng.choices(d, k=len(d))) for _ in range(reps))
    return mean(d), means[int(0.025 * reps)], means[int(0.975 * reps) - 1]
