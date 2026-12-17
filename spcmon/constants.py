"""Control-chart constants (A2, D3, D4, d2, c4, A3, B3, B4) for subgroup sizes 2..25.

d2 and d3 are the mean and standard deviation of the relative range W = R / sigma of a
normal sample. Every other factor is derived from them (or from c4, which has a closed
form), so the table cannot drift out of sync with itself.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

# Mean of the relative range (d2) and its standard deviation (d3), from ASTM E2587 / Montgomery.
_D2 = {
    2: 1.128, 3: 1.693, 4: 2.059, 5: 2.326, 6: 2.534, 7: 2.704, 8: 2.847, 9: 2.970,
    10: 3.078, 11: 3.173, 12: 3.258, 13: 3.336, 14: 3.407, 15: 3.472, 16: 3.532,
    17: 3.588, 18: 3.640, 19: 3.689, 20: 3.735, 21: 3.778, 22: 3.819, 23: 3.858,
    24: 3.895, 25: 3.931,
}
_D3_SMALL = {
    2: 0.853, 3: 0.888, 4: 0.880, 5: 0.864, 6: 0.848, 7: 0.833, 8: 0.820, 9: 0.808,
    10: 0.797, 11: 0.787, 12: 0.778, 13: 0.770, 14: 0.763, 15: 0.756, 16: 0.750,
    17: 0.744, 18: 0.739, 19: 0.734, 20: 0.729, 21: 0.724, 22: 0.720, 23: 0.716,
    24: 0.712, 25: 0.708,
}

MIN_N, MAX_N = 2, 25


@dataclass(frozen=True)
class Factors:
    n: int
    d2: float
    d3: float
    c4: float
    A2: float
    D3: float
    D4: float
    A3: float
    B3: float
    B4: float


def c4(n: int) -> float:
    """Bias-correction constant for the sample standard deviation: E[s] = c4 * sigma."""
    if n < 2:
        raise ValueError("c4 needs n >= 2")
    return math.sqrt(2.0 / (n - 1)) * math.exp(math.lgamma(n / 2.0) - math.lgamma((n - 1) / 2.0))


@lru_cache(maxsize=None)
def factors(n: int) -> Factors:
    """Return the control-chart factors for subgroup size ``n`` (2..25)."""
    if not MIN_N <= n <= MAX_N:
        raise ValueError(f"subgroup size must be between {MIN_N} and {MAX_N}, got {n}")
    d2, d3, cc4 = _D2[n], _D3_SMALL[n], c4(n)
    sq = math.sqrt(n)
    b = 3.0 * math.sqrt(1.0 - cc4 * cc4) / cc4
    return Factors(
        n=n,
        d2=d2,
        d3=d3,
        c4=cc4,
        A2=3.0 / (d2 * sq),
        D3=max(0.0, 1.0 - 3.0 * d3 / d2),
        D4=1.0 + 3.0 * d3 / d2,
        A3=3.0 / (cc4 * sq),
        B3=max(0.0, 1.0 - b),
        B4=1.0 + b,
    )
