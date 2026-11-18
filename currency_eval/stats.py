"""Confidence intervals for a rate. Given code, not an exercise (exercise 09 uses it).

docs/criterio_replicacion.md asks for every rate with its 95% Clopper-Pearson interval. The usual
implementation needs scipy (scipy.stats.beta.ppf); this one only uses the standard library: it finds
each bound by bisection on the binomial distribution, which is how Clopper-Pearson defines them.
"""

import math


def _binomial_pmf(k: int, n: int, p: float) -> float:
    """P(X = k) for X ~ Binomial(n, p), computed with logarithms so that large n does not overflow."""
    if p == 0.0:
        return 1.0 if k == 0 else 0.0
    if p == 1.0:
        return 1.0 if k == n else 0.0
    log_choose = math.lgamma(n + 1) - math.lgamma(k + 1) - math.lgamma(n - k + 1)
    return math.exp(log_choose + k * math.log(p) + (n - k) * math.log1p(-p))


def _at_most(k: int, n: int, p: float) -> float:
    """P(X <= k)."""
    return min(1.0, sum(_binomial_pmf(i, n, p) for i in range(k + 1)))


def _bisect(f, low: float = 0.0, high: float = 1.0, steps: int = 100) -> float:
    """The p in [low, high] where the increasing function f crosses zero."""
    for _ in range(steps):
        middle = (low + high) / 2
        if f(middle) < 0:
            low = middle
        else:
            high = middle
    return (low + high) / 2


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
    alpha = 1 - confidence

    if successes == 0:
        lower = 0.0
    else:
        # P(X >= successes) = 1 - P(X <= successes - 1) grows with p.
        lower = _bisect(lambda p: (1 - _at_most(successes - 1, trials, p)) - alpha / 2)

    if successes == trials:
        upper = 1.0
    else:
        # P(X <= successes) shrinks with p, so its negative grows.
        upper = _bisect(lambda p: alpha / 2 - _at_most(successes, trials, p))

    return (lower, upper)
