"""Tables and estimates for the closed-case sample and the filing cohort."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from . import config
from .data import FEE_LEVELS, RANGE_LEVELS
from .outcomes import CODE_TO_OUTCOME, OUTCOMES

REP = {0: "Represented", 1: "Pro se"}
MATCH_CELLS = ["district", "fee", "joint", "prior_filing", "assets", "liabilities"]


def add_outcomes(closed: pd.DataFrame) -> pd.DataFrame:
    out = closed.copy()
    out["outcome"] = out["disposition"].map(CODE_TO_OUTCOME)
    out["discharged"] = out["outcome"].eq("Discharged").astype(int)
    out["dismissed"] = out["outcome"].str.startswith("Dismissed").astype(int)
    return out


# ------------------------------------------------------------------ descriptive tables
def outcome_shares(df: pd.DataFrame) -> pd.DataFrame:
    tab = pd.crosstab([df["chapter"], df["pro_se"]], df["outcome"], normalize="index").mul(100)
    tab = tab.reindex(columns=OUTCOMES, fill_value=0.0)
    tab["cases"] = df.groupby(["chapter", "pro_se"]).size()
    tab = tab.reset_index()
    tab.insert(1, "representation", tab.pop("pro_se").map(REP))
    return tab


def profile(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (ch, ps), g in df.groupby(["chapter", "pro_se"]):
        row = {"chapter": ch, "representation": REP[ps], "cases": len(g),
               "joint_petition_pct": 100 * g["joint"].mean(),
               "prior_filing_8y_pct": 100 * g["prior_filing"].mean()}
        for lvl in FEE_LEVELS:
            row[f"fee_{lvl.lower().replace(' ', '_')}_pct"] = 100 * g["fee"].eq(lvl).mean()
        row["assets_under_50k_pct"] = 100 * g["assets"].eq("A").mean()
        row["liabilities_under_50k_pct"] = 100 * g["liabilities"].eq("A").mean()
        rows.append(row)
    return pd.DataFrame(rows)


def durations(df: pd.DataFrame) -> pd.DataFrame:
    g = df.groupby(["chapter", "outcome", "pro_se"])["days"]
    tab = pd.DataFrame({"cases": g.size(), "median_days": g.median(),
                        "p25_days": g.quantile(0.25), "p75_days": g.quantile(0.75)}).reset_index()
    tab["representation"] = tab.pop("pro_se").map(REP)
    return tab[["chapter", "outcome", "representation", "cases", "median_days", "p25_days", "p75_days"]]


def representation_changes(df: pd.DataFrame) -> pd.DataFrame:
    tab = pd.crosstab(df["pro_se"].map(REP), df["pro_se_at_close"].map(REP))
    tab.index.name, tab.columns.name = "at_filing", "at_closing"
    return tab


# ------------------------------------------------------------------ regression tools
def design(df: pd.DataFrame, treatment: str = "pro_se", extra: list[str] | None = None) -> pd.DataFrame:
    """Treatment plus petition controls (baseline levels: paid in full, A ranges)."""
    X = pd.DataFrame({treatment: df[treatment].astype(float),
                      "joint": df["joint"].astype(float),
                      "prior_filing": df["prior_filing"].astype(float)}, index=df.index)
    for lvl in FEE_LEVELS[1:]:
        X[f"fee: {lvl}"] = df["fee"].eq(lvl).astype(float)
    for var in ("assets", "liabilities"):
        for lvl in RANGE_LEVELS[1:]:
            X[f"{var}: {lvl}"] = df[var].eq(lvl).astype(float)
    for col in extra or []:
        X[col] = df[col].astype(float)
    return X.loc[:, X.std() > 0]


def fe_groups(df: pd.DataFrame, min_cases: int = 100) -> pd.Series:
    """District fixed-effect groups; districts with fewer than min_cases cases are pooled."""
    size = df.groupby("district")["district"].transform("size")
    return df["district"].where(size >= min_cases, "pooled")


def _demean(a: np.ndarray, codes: np.ndarray, k: int) -> np.ndarray:
    counts = np.bincount(codes, minlength=k).astype(float)
    if a.ndim == 1:
        return a - (np.bincount(codes, a, minlength=k) / counts)[codes]
    sums = np.stack([np.bincount(codes, a[:, j], minlength=k) for j in range(a.shape[1])], axis=1)
    return a - (sums / counts[:, None])[codes]


def fe_lpm(y: pd.Series, X: pd.DataFrame, fe: pd.Series, cluster: pd.Series) -> tuple[pd.Series, pd.Series]:
    """OLS with absorbed fixed effects and CR1 cluster-robust standard errors.

    Equivalent to OLS on X plus one dummy per fixed-effect group with statsmodels'
    cluster covariance (small-sample factor G/(G-1) * (n-1)/(n-K), K counting the dummies).
    """
    fe_codes, fe_uniques = pd.factorize(fe)
    cl_codes, cl_uniques = pd.factorize(cluster)
    Xd = _demean(X.to_numpy(float), fe_codes, len(fe_uniques))
    yd = _demean(y.to_numpy(float), fe_codes, len(fe_uniques))
    XtX_inv = np.linalg.inv(Xd.T @ Xd)
    beta = XtX_inv @ (Xd.T @ yd)
    resid = yd - Xd @ beta
    scores = np.stack([np.bincount(cl_codes, Xd[:, j] * resid, minlength=len(cl_uniques))
                       for j in range(Xd.shape[1])], axis=1)
    n, k, g = len(yd), Xd.shape[1] + len(fe_uniques), len(cl_uniques)
    V = XtX_inv @ (scores.T @ scores) @ XtX_inv * (g / (g - 1)) * ((n - 1) / (n - k))
    return pd.Series(beta, index=X.columns), pd.Series(np.sqrt(np.diag(V)), index=X.columns)


def logit_att(y: pd.Series, X: pd.DataFrame, fe: pd.Series, treatment: str = "pro_se") -> float:
    """Logit with fixed-effect dummies; mean change in predicted probability over treated cases."""
    import statsmodels.api as sm

    D = pd.get_dummies(fe, prefix="fe", drop_first=True, dtype=float)
    Z = sm.add_constant(pd.concat([X, D], axis=1))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        res = sm.Logit(y.astype(float), Z).fit(disp=0, method="newton", maxiter=100)
    if not res.mle_retvals["converged"]:
        raise RuntimeError("logit did not converge (check for districts with no outcome variation)")
    treated = Z[Z[treatment] == 1]
    p1 = res.predict(treated.assign(**{treatment: 1.0}))
    p0 = res.predict(treated.assign(**{treatment: 0.0}))
    return float((p1 - p0).mean())


def exact_match(df: pd.DataFrame, outcome: str, treatment: str = "pro_se",
                cells: list[str] = MATCH_CELLS, reps: int = 1000, seed: int = 2025) -> dict:
    """Average treated-minus-control gap within exact cells (ATT), with a district bootstrap.

    Every cell includes the district, so cells nest in districts and the bootstrap
    resamples districts with their cells.
    """
    g = df.groupby(cells + [treatment], observed=True)[outcome].agg(["sum", "size"]).unstack(treatment)
    g.columns = [f"{a}_{int(b)}" for a, b in g.columns]
    g = g[g["size_1"].notna()]
    covered = g[g["size_0"].notna()]
    gap = covered["sum_1"] / covered["size_1"] - covered["sum_0"] / covered["size_0"]
    num = (gap * covered["size_1"]).groupby(level="district").sum()
    den = covered["size_1"].groupby(level="district").sum()
    att = num.sum() / den.sum()
    rng = np.random.default_rng(seed)
    draws = rng.multinomial(len(num), np.full(len(num), 1 / len(num)), size=reps)
    boot = (draws @ num.to_numpy()) / (draws @ den.to_numpy())
    lo, hi = np.percentile(boot, [2.5, 97.5])
    return {"att": float(att), "ci_low": float(lo), "ci_high": float(hi),
            "treated_matched_share": float(den.sum() / g["size_1"].sum())}


# ------------------------------------------------------------------ main estimates
def gap_estimates(df: pd.DataFrame, with_logit: bool = True) -> pd.DataFrame:
    """Pro se minus represented difference in discharge and dismissal rates, in percentage points."""
    rows = []
    for ch in config.CHAPTERS:
        d = df[df["chapter"] == ch]
        X = design(d)
        fe = fe_groups(d)
        for y in ("discharged", "dismissed"):
            base = dict(chapter=ch, outcome=y, cases=len(d), pro_se_cases=int(d["pro_se"].sum()))
            raw = d.loc[d["pro_se"] == 1, y].mean() - d.loc[d["pro_se"] == 0, y].mean()
            rows.append({**base, "estimator": "Raw difference", "estimate_pp": 100 * raw})
            m = exact_match(d, y)
            rows.append({**base, "estimator": "Exact match: district and petition profile",
                         "estimate_pp": 100 * m["att"], "ci_low_pp": 100 * m["ci_low"],
                         "ci_high_pp": 100 * m["ci_high"], "pro_se_matched_pct": 100 * m["treated_matched_share"]})
            b, se = fe_lpm(d[y], X, fe, d["district"])
            rows.append({**base, "estimator": "Linear probability, district fixed effects",
                         "estimate_pp": 100 * b["pro_se"], "se_pp": 100 * se["pro_se"],
                         "ci_low_pp": 100 * (b["pro_se"] - 1.96 * se["pro_se"]),
                         "ci_high_pp": 100 * (b["pro_se"] + 1.96 * se["pro_se"])})
            if with_logit:
                rows.append({**base, "estimator": "Logit, district fixed effects (effect on pro se filers)",
                             "estimate_pp": 100 * logit_att(d[y], X, fe)})
    return pd.DataFrame(rows)


def oster_sensitivity(df: pd.DataFrame, outcome: str = "discharged", treatment: str = "pro_se",
                      rmax_multiple: float = 1.3) -> pd.DataFrame:
    """How much unobserved selection would explain the gap away: coefficient stability (Oster, 2019).

    Short regression: the outcome on the treatment alone (beta_0, R2_0). Long regression: the treatment, the
    petition controls and district fixed effects (beta_1, R2_1, the R-squared of the model with the district
    dummies). With R_max = min(1, 1.3 * R2_1), Oster's rule of thumb from randomised studies:

    * delta: how strongly the unobservables would have to be related to the treatment, relative to the observed
      controls, for the gap to be zero, delta = beta_1 (R2_1 - R2_0) / ((beta_0 - beta_1)(R_max - R2_1));
      a delta above 1 means more selection on unobservables than on observables would be needed.
    * beta at delta = 1: beta_1 - (beta_0 - beta_1)(R_max - R2_1) / (R2_1 - R2_0), the gap if unobservables were as
      strongly related to the treatment as the observed controls.

    Both use Oster's approximation, which is linear in delta.
    """
    rows = []
    for ch in config.CHAPTERS:
        d = df[df["chapter"] == ch]
        y = d[outcome].to_numpy(float)
        t = d[treatment].to_numpy(float)
        sst = ((y - y.mean()) ** 2).sum()
        b0 = np.cov(y, t, ddof=1)[0, 1] / np.var(t, ddof=1)
        r0 = np.corrcoef(y, t)[0, 1] ** 2
        X = design(d, treatment)
        codes, uniq = pd.factorize(fe_groups(d))
        Xd, yd = _demean(X.to_numpy(float), codes, len(uniq)), _demean(y, codes, len(uniq))
        beta = np.linalg.lstsq(Xd, yd, rcond=None)[0]
        r1 = 1 - ((yd - Xd @ beta) ** 2).sum() / sst
        b1 = beta[list(X.columns).index(treatment)]
        rmax = min(1.0, rmax_multiple * r1)
        rows.append({"chapter": ch, "outcome": outcome, "cases": len(d),
                     "beta_short_pp": 100 * b0, "r2_short": r0, "beta_long_pp": 100 * b1, "r2_long": r1, "r2_max": rmax,
                     "delta_for_zero": b1 * (r1 - r0) / ((b0 - b1) * (rmax - r1)),
                     "beta_at_delta_1_pp": 100 * (b1 - (b0 - b1) * (rmax - r1) / (r1 - r0))})
    return pd.DataFrame(rows)


def robustness(df: pd.DataFrame) -> pd.DataFrame:
    """Linear-probability estimate of the discharge gap under alternative definitions and samples."""
    rows = []
    for ch in config.CHAPTERS:
        d = df[df["chapter"] == ch]

        def fit(sample, label, treatment="pro_se", extra=None):
            X = design(sample, treatment, extra)
            b, se = fe_lpm(sample["discharged"], X, fe_groups(sample), sample["district"])
            rows.append({"chapter": ch, "specification": label, "cases": len(sample),
                         "pro_se_cases": int(sample[treatment].sum()),
                         "estimate_pp": 100 * b[treatment], "se_pp": 100 * se[treatment]})

        fit(d, "Baseline: pro se at filing")
        fit(d.assign(pro_se_close=d["pro_se_at_close"].astype(float)).dropna(subset=["pro_se_close"]),
            "Pro se at closing instead of at filing", treatment="pro_se_close")
        sched = d.dropna(subset=["monthly_income", "total_liabilities", "real_property"]).copy()
        sched["homeowner"] = (sched["real_property"] > 0).astype(int)
        extra = ["homeowner"]
        for var, name in (("monthly_income", "income"), ("total_liabilities", "debt")):
            q = pd.qcut(sched[var].rank(method="first"), 4, labels=False)
            for k in (1, 2, 3):
                sched[f"{name} quartile {k + 1}"] = (q == k).astype(int)
                extra.append(f"{name} quartile {k + 1}")
        fit(sched, "Cases with schedules filed, plus income, debt and homeownership", extra=extra)
        fit(d[d["joint"] == 0], "Single (non-joint) petitions only")
    return pd.DataFrame(rows)


def district_table(df: pd.DataFrame, names: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for dist, g in df.groupby("district"):
        c7 = g[g["chapter"] == 7]
        row = {"district": dist, "cases": len(g), "pro_se_pct": 100 * g["pro_se"].mean(),
               "ch7_pro_se_cases": int(c7["pro_se"].sum()),
               "ch7_discharge_pct_pro_se": 100 * c7.loc[c7["pro_se"] == 1, "discharged"].mean(),
               "ch7_discharge_pct_represented": 100 * c7.loc[c7["pro_se"] == 0, "discharged"].mean()}
        c13 = g[g["chapter"] == 13]
        row["ch13_pro_se_cases"] = int(c13["pro_se"].sum())
        row["ch13_discharge_pct_pro_se"] = 100 * c13.loc[c13["pro_se"] == 1, "discharged"].mean()
        row["ch13_discharge_pct_represented"] = 100 * c13.loc[c13["pro_se"] == 0, "discharged"].mean()
        rows.append(row)
    out = pd.DataFrame(rows)
    out["ch7_gap_pp"] = out["ch7_discharge_pct_pro_se"] - out["ch7_discharge_pct_represented"]
    out = names.rename(columns={"code": "district", "name": "district_name"}).merge(out, on="district", how="right")
    return out.sort_values("cases", ascending=False).reset_index(drop=True)


# ------------------------------------------------------------------ filing cohort
def cohort_summary(cohort: pd.DataFrame, window: int = config.COHORT_WINDOW_DAYS) -> pd.DataFrame:
    c = cohort.copy()
    outcome = c["disposition"].map(CODE_TO_OUTCOME)
    within = c["days"].le(window).fillna(False).astype(bool)
    c["dismissed_in_window"] = (outcome.str.startswith("Dismissed").fillna(False) & within).astype(int)
    c["discharged_in_window"] = (outcome.eq("Discharged").fillna(False) & within).astype(int)
    c["fee_docs_in_window"] = (outcome.eq("Dismissed: fee or documents").fillna(False) & within).astype(int)
    tab = c.groupby(["chapter", "pro_se"]).agg(
        cases=("pro_se", "size"),
        dismissed_pct=("dismissed_in_window", "mean"),
        dismissed_fee_or_documents_pct=("fee_docs_in_window", "mean"),
        discharged_pct=("discharged_in_window", "mean")).reset_index()
    for col in ("dismissed_pct", "dismissed_fee_or_documents_pct", "discharged_pct"):
        tab[col] *= 100
    tab.insert(1, "representation", tab.pop("pro_se").map(REP))
    return tab


def dismissals_by_day(cohort: pd.DataFrame, first: int = 40, last: int = 52) -> pd.DataFrame:
    """Dismissals per day since filing around day 46, when 11 U.S.C. 521(i)(1) dismisses a case
    whose required schedules and statements were not filed within 45 days."""
    outcome = cohort["disposition"].map(CODE_TO_OUTCOME)
    dism = cohort[outcome.str.startswith("Dismissed").fillna(False).astype(bool)].copy()
    dism["group"] = np.where(dism["disposition"].isin(["H", "I", "U"]), "fee or documents (H, I, U)",
                             np.where(dism["disposition"].eq("K"), "other reason (K)", "plan payments or abuse (T, J)"))
    dism = dism[dism["days"].between(first, last)]
    tab = dism.groupby(["chapter", "pro_se", "days", "group"]).size().unstack("group", fill_value=0)
    tab["all dismissals"] = tab.sum(axis=1)
    tab = tab.reset_index()
    tab.insert(1, "representation", tab.pop("pro_se").map(REP))
    return tab


def cohort_curves(cohort: pd.DataFrame, window: int = config.COHORT_WINDOW_DAYS) -> pd.DataFrame:
    """Cumulative share of the cohort dismissed by each day since filing."""
    outcome = cohort["disposition"].map(CODE_TO_OUTCOME)
    dism = outcome.str.startswith("Dismissed").fillna(False).astype(bool)
    rows = []
    for (ch, ps), g in cohort.groupby(["chapter", "pro_se"]):
        days = g.loc[dism.loc[g.index], "days"].astype(int).to_numpy()
        counts = np.bincount(days[days <= window], minlength=window + 1)
        cum = 100 * np.cumsum(counts) / len(g)
        rows.append(pd.DataFrame({"chapter": ch, "representation": REP[ps],
                                  "day": np.arange(window + 1), "dismissed_pct": cum}))
    return pd.concat(rows, ignore_index=True)
