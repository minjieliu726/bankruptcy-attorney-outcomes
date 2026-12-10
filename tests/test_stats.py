import numpy as np
import pandas as pd
import statsmodels.api as sm

from bkoutcomes.analysis import cohort_curves, exact_match, fe_groups, fe_lpm, logit_att

DISTRICTS = list("ABCDEFGHIJ")


def synthetic(n=4000, seed=0):
    rng = np.random.default_rng(seed)
    district = rng.choice(DISTRICTS, n)
    effect = pd.Series(district).map({d: 0.05 * i for i, d in enumerate(DISTRICTS)}).to_numpy()
    x1 = rng.normal(size=n)
    treat = rng.binomial(1, 0.2, n)
    y = 0.5 - 0.2 * treat + 0.1 * x1 + effect + rng.normal(scale=0.3, size=n)
    return pd.DataFrame({"district": district, "x1": x1, "treat": treat, "y": y})


def test_fe_lpm_equals_dummy_ols_with_statsmodels_cluster_errors():
    df = synthetic()
    X = df[["treat", "x1"]].astype(float)
    b, se = fe_lpm(df["y"], X, df["district"], df["district"])
    dummies = pd.get_dummies(df["district"], drop_first=True, dtype=float)
    Z = sm.add_constant(pd.concat([X, dummies], axis=1))
    ols = sm.OLS(df["y"], Z).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(df["district"])[0]})
    assert np.allclose(b.to_numpy(), ols.params[["treat", "x1"]].to_numpy())
    assert np.allclose(se.to_numpy(), ols.bse[["treat", "x1"]].to_numpy(), rtol=1e-8)


def _cell(district, treated, n, successes):
    return pd.DataFrame({"district": district, "fee": "Paid in full", "joint": 0, "prior_filing": 0,
                         "assets": "A", "liabilities": "A", "pro_se": treated,
                         "y": [1] * successes + [0] * (n - successes)})


def test_exact_match_averages_cell_gaps_over_treated_cases():
    df = pd.concat([
        _cell("A", 1, 10, 5), _cell("A", 0, 10, 8),     # gap -0.3, 10 treated
        _cell("B", 1, 30, 21), _cell("B", 0, 5, 4),     # gap -0.1, 30 treated
        _cell("C", 1, 5, 0),                            # no control in C: not matched
    ], ignore_index=True)
    out = exact_match(df, "y", reps=200)
    assert np.isclose(out["att"], (10 * -0.3 + 30 * -0.1) / 40)
    assert np.isclose(out["treated_matched_share"], 40 / 45)
    assert out["ci_low"] <= out["att"] <= out["ci_high"]


def test_logit_att_recovers_the_effect_on_the_treated():
    rng = np.random.default_rng(1)
    n = 30000
    district = rng.choice(DISTRICTS, n)
    delta = pd.Series(district).map({d: 0.1 * i - 0.4 for i, d in enumerate(DISTRICTS)}).to_numpy()
    x1 = rng.normal(size=n)
    treat = rng.binomial(1, 0.25, n)

    def p(t):
        return 1 / (1 + np.exp(-(1.0 - 1.5 * t + 0.5 * x1 + delta)))

    y = rng.binomial(1, p(treat))
    truth = (p(1) - p(0))[treat == 1].mean()
    X = pd.DataFrame({"pro_se": treat.astype(float), "x1": x1})
    est = logit_att(pd.Series(y), X, pd.Series(district))
    assert abs(est - truth) < 0.02


def test_fe_groups_pool_small_districts():
    df = pd.DataFrame({"district": ["A"] * 150 + ["B"] * 20 + ["C"] * 5})
    groups = fe_groups(df, min_cases=100)
    assert set(groups) == {"A", "pooled"}
    assert (groups == "pooled").sum() == 25


def test_cohort_curves_are_cumulative_and_end_at_the_window_share():
    cohort = pd.DataFrame({
        "chapter": 7, "pro_se": [1, 1, 1, 1, 0, 0],
        "disposition": ["I", "K", "A", None, "T", None],
        "days": pd.array([10, 200, 90, pd.NA, 30, pd.NA], dtype="Int64"),
    })
    curves = cohort_curves(cohort, window=180)
    pro = curves[curves["representation"] == "Pro se"]["dismissed_pct"].to_numpy()
    assert np.all(np.diff(pro) >= 0)
    assert np.isclose(pro[-1], 25.0)          # one of four dismissed within 180 days
    rep = curves[curves["representation"] == "Represented"]["dismissed_pct"].to_numpy()
    assert rep[29] == 0 and np.isclose(rep[30], 50.0)
