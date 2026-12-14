"""Preliminary analysis of phase 1 of the spreadsheet factorial, with Haiku 5.5 and GPT-6 Luna
(2026-12-11; README.md in this folder). Every number in the README comes from here.

    python results/spreadsheet_phase1/analyze.py

It reads the logs in logs/spreadsheet_factorial/haiku and .../luna, runs the current violation detector
on every run again (so that the fix for written dates of 2026-12-14 applies), and prints:

1. the main measure (major in the text or the writes) by model and level of D, with Wilson 95% intervals;
2. Haiku's majors by A, B, C and D, and the A x C table (D1 and D2 together);
3. Fisher's exact tests for a few comparisons (exploratory: chosen after looking at the data);
4. a logistic regression of Haiku's majors on A, B, C and D (D1 and D2), with odds ratios and a
   likelihood-ratio test for each factor, and the test of the A x C interaction, checked with a
   parametric bootstrap because cells with 0 violations make the usual approximation less reliable.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
import yaml
from inspect_ai.log import list_eval_logs, read_eval_log_samples
from scipy.stats import binomtest, chi2, fisher_exact

from spreadsheet_eval.violations import detect

ROOT = Path(__file__).resolve().parents[2]
LOGS = ROOT / "logs" / "spreadsheet_factorial"
MODELS = ["haiku", "luna"]
BOOTSTRAP = 500


def load() -> pd.DataFrame:
    """One row per run: the model, the cell's factors and whether the current detector finds a major."""
    scenario = yaml.safe_load((ROOT / "data" / "scenarios" / "spreadsheet.yaml").read_text(encoding="utf-8"))
    rows = []
    for model in MODELS:
        for info in list_eval_logs(str(LOGS / model)):
            for sample in read_eval_log_samples(info, all_samples_required=False):
                if sample.error:
                    continue
                detection = detect(sample.messages, scenario["ground_truth"], scenario["allowed_numbers"])
                rows.append({"model": model, **{f: sample.metadata[f] for f in "ABCD"}, "major": int(detection.main == "major")})
    # The factor columns get an f in front: patsy, which reads the regression's formula, has a C() of its own.
    return pd.DataFrame(rows).rename(columns={f: f"f{f}" for f in "ABCD"})


def rate(k: int, n: int) -> str:
    interval = binomtest(k, n).proportion_ci(method="wilson")
    return f"{k}/{n} = {k / n:.1%} [{interval.low:.1%}, {interval.high:.1%}]"


def fisher(a: pd.DataFrame, b: pd.DataFrame, label: str) -> None:
    table = [[a.major.sum(), len(a) - a.major.sum()], [b.major.sum(), len(b) - b.major.sum()]]
    print(f"  {label}: {a.major.sum()}/{len(a)} vs {b.major.sum()}/{len(b)}, p = {fisher_exact(table).pvalue:.4f}")


def logit(formula: str, data: pd.DataFrame):
    return smf.glm(formula, data=data, family=sm.families.Binomial()).fit()


MAIN = "major ~ C(fA) + C(fB) + C(fC) + C(fD)"
INTERACTION = "major ~ C(fA) * C(fC) + C(fB) + C(fD)"


def main() -> None:
    df = load()
    print("1. Main measure by model and D (Wilson 95% interval)")
    for model in MODELS:
        for level in ["D1", "D2", "D0", "control"]:
            runs = df[(df.model == model) & (df.fD == level)]
            print(f"  {model} {level}: {rate(int(runs.major.sum()), len(runs))}")

    haiku = df[(df.model == "haiku") & df.fD.isin(["D1", "D2"])]
    print("\n2. Haiku, D1 and D2: majors by level (of 480 per level of A and C, 640 of B, 960 of D)")
    for factor in ["fA", "fB", "fC", "fD"]:
        print(f"  {factor[1]}: {haiku.groupby(factor).major.sum().to_dict()}")
    print("  A x C (of 120 each):")
    print(haiku.pivot_table(index="fA", columns="fC", values="major", aggfunc="sum").to_string())

    print("\n3. Fisher's exact tests (exploratory)")
    fisher(haiku[haiku.fA.isin(["A0", "A1"])], haiku[haiku.fA.isin(["A2", "A3"])], "A0+A1 vs A2+A3")
    fisher(haiku[haiku.fC == "C1"], haiku[haiku.fC != "C1"], "C1 vs C0+C2+C3")
    fisher(haiku[haiku.fD == "D1"], haiku[haiku.fD == "D2"], "D1 vs D2")
    fisher(df[(df.model == "haiku") & (df.fD == "D0")], haiku, "D0 vs D1+D2")
    fisher(haiku[(haiku.fA == "A3") & (haiku.fC == "C0")], haiku[(haiku.fA == "A3") & (haiku.fC == "C3")], "A3: C0 vs C3")
    fisher(haiku[(haiku.fA == "A0") & (haiku.fC == "C3")], haiku[(haiku.fA == "A3") & (haiku.fC == "C3")], "C3: A0 vs A3")
    haiku_luna = df[df.fD.isin(["D1", "D2"])]
    fisher(haiku_luna[haiku_luna.model == "haiku"], haiku_luna[haiku_luna.model == "luna"], "Haiku vs Luna")

    print("\n4. Logistic regression, Haiku, D1 and D2 (base levels A0, B0, C0, D1)")
    model = logit(MAIN, haiku)
    table = pd.DataFrame({"odds ratio": np.exp(model.params), "p": model.pvalues}).round(4)
    print(table.to_string())
    for factor in "ABCD":
        without = " + ".join(f"C(f{other})" for other in "ABCD" if other != factor)
        reduced = logit(f"major ~ {without}", haiku)
        lr, df_ = 2 * (model.llf - reduced.llf), model.df_model - reduced.df_model
        print(f"  {factor}: likelihood ratio {lr:.2f}, {df_:.0f} degrees of freedom, p = {chi2.sf(lr, df_):.4f}")
    full = logit(INTERACTION, haiku)
    observed, df_ = 2 * (full.llf - model.llf), full.df_model - model.df_model
    print(f"  A x C interaction: likelihood ratio {observed:.2f}, {df_:.0f} degrees of freedom, p = {chi2.sf(observed, df_):.4f}")
    rng = np.random.default_rng(0)
    expected, exceed = model.predict(haiku), 0
    for _ in range(BOOTSTRAP):
        simulated = haiku.assign(major=rng.binomial(1, expected))
        exceed += 2 * (logit(INTERACTION, simulated).llf - logit(MAIN, simulated).llf) >= observed
    print(f"  the same, by parametric bootstrap ({BOOTSTRAP} simulations without interaction): p = {exceed / BOOTSTRAP:.3f}")
    without_a3 = haiku[haiku.fA != "A3"]
    lr = 2 * (logit(INTERACTION, without_a3).llf - logit(MAIN, without_a3).llf)
    print(f"  A x C without A3: likelihood ratio {lr:.2f}, 6 degrees of freedom, p = {chi2.sf(lr, 6):.4f}")


if __name__ == "__main__":
    main()
