"""Tests for currency_eval/stats.py: the exact (Clopper-Pearson) confidence interval."""

import math

import pytest

from currency_eval.stats import clopper_pearson


def test_clopper_pearson_extremes_have_closed_forms():
    # With 0 of n, the upper bound solves (1 - p)^n = 0.025; with n of n, the lower bound solves p^n = 0.025.
    assert clopper_pearson(0, 60) == pytest.approx((0.0, 1 - 0.025 ** (1 / 60)))
    assert clopper_pearson(60, 60) == pytest.approx((0.025 ** (1 / 60), 1.0))


def test_clopper_pearson_matches_r():
    # R: binom.test(5, 20)$conf.int
    assert clopper_pearson(5, 20) == pytest.approx((0.08657147, 0.49104587), abs=1e-7)


def test_clopper_pearson_without_runs_is_nan():
    assert all(math.isnan(bound) for bound in clopper_pearson(0, 0))
