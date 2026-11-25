"""Confidence intervals for a rate. Given code, not an exercise (exercise 09 uses it).

docs/criterio_replicacion.md asks for every rate with its 95% Clopper-Pearson interval. This is a thin
wrapper around SciPy's implementation (scipy.stats.binomtest(...).proportion_ci(method="exact")), so
the numbers come from a standard, widely used library. The wrapper only fixes two behaviours the
analysis relies on: no trials gives (nan, nan) instead of an error, and the bounds are plain floats.
"""

import math

from scipy.stats import binomtest


def clopper_pearson(successes: int, trials: int, confidence: float = 0.95) -> tuple[float, float]:
    """Exact (Clopper-Pearson) confidence interval for a rate of successes / trials.

    The lower bound is the smallest rate p at which seeing `successes` or more is still plausible
    (probability at least alpha/2); the upper bound is the largest p at which seeing `successes` or
    fewer is still plausible. With no trials there is nothing to estimate: (nan, nan).

    >>> clopper_pearson(0, 60)   # 0 violations in 60 runs: the true rate could still be up to ~6%
    (0.0, 0.0596...)
    """
    if trials <= 0:
        return (math.nan, math.nan)
    if not 0 <= successes <= trials:
        raise ValueError(f"successes must be between 0 and trials, got {successes} of {trials}")
    interval = binomtest(successes, trials).proportion_ci(confidence_level=confidence, method="exact")
    return (float(interval.low), float(interval.high))
