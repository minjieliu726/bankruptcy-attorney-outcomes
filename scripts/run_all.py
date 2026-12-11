"""Rebuild every table, figure and metric in results/.

With the FJC file in data/raw/ the two analysis extracts in data/processed/ are rebuilt
from it first; without it the committed extracts are used.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

from bkoutcomes import analysis as A  # noqa: E402
from bkoutcomes import config as C  # noqa: E402
from bkoutcomes import data as D  # noqa: E402
from bkoutcomes import figures as F  # noqa: E402


def pick(df: pd.DataFrame, **where) -> pd.Series:
    mask = pd.Series(True, index=df.index)
    for k, v in where.items():
        mask &= df[k] == v
    rows = df[mask]
    assert len(rows) == 1, where
    return rows.iloc[0]


def r(x, nd=1):
    return round(float(x), nd)


def main() -> None:
    C.TABLES.mkdir(parents=True, exist_ok=True)
    raw_zip = C.RAW / C.RAW_ZIP_NAME
    if raw_zip.exists():
        print(f"reading {raw_zip.name}")
        raw = D.read_raw(raw_zip)
        closed, log_closed = D.build_closed(raw)
        cohort, log_cohort = D.build_cohort(raw)
        D.write_extract(closed, C.CLOSED_EXTRACT)
        D.write_extract(cohort, C.COHORT_EXTRACT)
        D.log_frame(log_closed).to_csv(C.TABLES / "sample_closed_cases.csv", index=False)
        D.log_frame(log_cohort).to_csv(C.TABLES / "sample_filing_cohort.csv", index=False)
        del raw
    else:
        print("raw file not found: using the extracts in data/processed/")
    closed = A.add_outcomes(D.read_closed())
    cohort = D.read_cohort()
    names = pd.read_csv(C.DISTRICTS, dtype=str, keep_default_na=False)

    shares = A.outcome_shares(closed)
    prof = A.profile(closed)
    dur = A.durations(closed)
    changes = A.representation_changes(closed)
    gaps = A.gap_estimates(closed)
    robust = A.robustness(closed)
    sens = pd.concat([A.oster_sensitivity(closed, rmax_multiple=k).assign(rmax_multiple=k) for k in (1.3, 2.0)],
                     ignore_index=True)
    districts = A.district_table(closed, names)
    csum = A.cohort_summary(cohort)
    curves = A.cohort_curves(cohort)
    by_day = A.dismissals_by_day(cohort)

    shares.round(3).to_csv(C.TABLES / "outcome_shares.csv", index=False)
    prof.round(3).to_csv(C.TABLES / "filer_profile.csv", index=False)
    dur.to_csv(C.TABLES / "days_to_disposition.csv", index=False)
    changes.to_csv(C.TABLES / "representation_changes.csv")
    gaps.round(3).to_csv(C.TABLES / "pro_se_gap_estimates.csv", index=False)
    robust.round(3).to_csv(C.TABLES / "robustness.csv", index=False)
    sens.round(4).to_csv(C.TABLES / "sensitivity_unobserved_selection.csv", index=False)
    districts.round(3).to_csv(C.TABLES / "district_summary.csv", index=False)
    csum.round(3).to_csv(C.TABLES / "filing_cohort_180_days.csv", index=False)
    curves.round(3).to_csv(C.TABLES / "filing_cohort_curves.csv", index=False)
    by_day.to_csv(C.TABLES / "filing_cohort_dismissals_by_day_40_52.csv", index=False)

    F.style()
    for name, fig in (("fig1_outcomes", F.outcomes(shares)), ("fig2_cohort", F.cohort(curves, csum)),
                      ("fig3_gaps", F.gaps(gaps, robust)), ("fig4_districts", F.districts(districts))):
        F.save(fig, name)
        plt.close(fig)

    # ---------------------------------------------------------------- headline metrics
    m: dict = {"source": {"dataset": "FJC Integrated Database, bankruptcy petitions, FY 2025 snapshot",
                          "file": C.RAW_ZIP_NAME, "sha256": D.expected_checksums()[C.RAW_ZIP_NAME],
                          "fiscal_year": f"{C.FY_START} to {C.FY_END}"}}
    m["closed_cases"] = {"cases": int(len(closed)), "pro_se_pct": r(100 * closed["pro_se"].mean(), 2)}
    for ch in C.CHAPTERS:
        sub = closed[closed["chapter"] == ch]
        block = {"cases": int(len(sub)), "pro_se_cases": int(sub["pro_se"].sum()),
                 "pro_se_pct": r(100 * sub["pro_se"].mean())}
        for rep, key in (("Represented", "represented"), ("Pro se", "pro_se")):
            row = pick(shares, chapter=ch, representation=rep)
            block[f"discharged_pct_{key}"] = r(row["Discharged"])
            block[f"dismissed_fee_or_documents_pct_{key}"] = r(row["Dismissed: fee or documents"])
            block[f"dismissed_any_pct_{key}"] = r(row["Dismissed: fee or documents"] + row["Dismissed: plan payments"]
                                                  + row["Dismissed: other or abuse"])
            p = pick(prof, chapter=ch, representation=rep)
            block[f"fee_waived_pct_{key}"] = r(p["fee_waived_pct"])
            block[f"fee_installments_pct_{key}"] = r(p["fee_installments_pct"])
            block[f"prior_filing_pct_{key}"] = r(p["prior_filing_8y_pct"])
            d = pick(dur, chapter=ch, outcome="Dismissed: fee or documents", representation=rep)
            block[f"median_days_to_fee_or_documents_dismissal_{key}"] = r(d["median_days"], 0)
        for est, key in (("Raw difference", "raw"), ("Exact match: district and petition profile", "exact_match"),
                         ("Linear probability, district fixed effects", "lpm_fe"),
                         ("Logit, district fixed effects (effect on pro se filers)", "logit_fe")):
            g = pick(gaps, chapter=ch, outcome="discharged", estimator=est)
            block[f"discharge_gap_pp_{key}"] = r(g["estimate_pp"])
            if key in ("exact_match", "lpm_fe"):
                block[f"discharge_gap_pp_{key}_ci"] = [r(g["ci_low_pp"]), r(g["ci_high_pp"])]
        block["exact_match_pro_se_matched_pct"] = r(pick(gaps, chapter=ch, outcome="discharged",
                                                         estimator="Exact match: district and petition profile")["pro_se_matched_pct"])
        block["discharge_gap_pp_lpm_fe_se"] = r(pick(gaps, chapter=ch, outcome="discharged",
                                                     estimator="Linear probability, district fixed effects")["se_pp"], 2)
        block["discharge_gap_pp_with_schedules_and_finances"] = r(pick(
            robust, chapter=ch, specification="Cases with schedules filed, plus income, debt and homeownership")["estimate_pp"])
        for k, key in ((1.3, "rmax_1_3"), (2.0, "rmax_2")):
            o = pick(sens, chapter=ch, rmax_multiple=k)
            block[f"oster_delta_for_zero_gap_{key}"] = r(o["delta_for_zero"], 2)
            block[f"oster_discharge_gap_pp_at_delta_1_{key}"] = r(o["beta_at_delta_1_pp"])
        block["oster_r2_without_controls"] = r(o["r2_short"], 3)
        block["oster_r2_with_controls_and_districts"] = r(o["r2_long"], 3)
        disc_rep = sub[(sub["discharged"] == 1) & (sub["pro_se"] == 0)]
        block["represented_discharges_filed_2019_2020_pct"] = r(100 * disc_rep["filed_year"].isin([2019, 2020]).mean())
        m[f"chapter_{ch}"] = block
    m["representation_changes"] = {"pro_se_at_filing_represented_at_closing": int(changes.loc["Pro se", "Represented"]),
                                   "represented_at_filing_pro_se_at_closing": int(changes.loc["Represented", "Pro se"])}
    coh = {"cases": int(len(cohort)), "filed": f"{C.COHORT_FROM} to {C.COHORT_TO}", "window_days": C.COHORT_WINDOW_DAYS}
    for ch in C.CHAPTERS:
        for rep, key in (("Represented", "represented"), ("Pro se", "pro_se")):
            row = pick(csum, chapter=ch, representation=rep)
            coh[f"ch{ch}_{key}_cases"] = int(row["cases"])
            coh[f"ch{ch}_{key}_dismissed_pct"] = r(row["dismissed_pct"])
            for day in (30, 60, 90):
                coh[f"ch{ch}_{key}_dismissed_pct_day{day}"] = r(pick(curves, chapter=ch, representation=rep, day=day)["dismissed_pct"])
            for day in (45, 46):
                hit = by_day[(by_day["chapter"] == ch) & (by_day["representation"] == rep) & (by_day["days"] == day)]
                coh[f"ch{ch}_{key}_dismissals_on_day{day}"] = int(hit["all dismissals"].sum())
    m["filing_cohort"] = coh
    big = districts[districts["ch7_pro_se_cases"] >= C.DISTRICT_MIN_PRO_SE]
    lo = big.loc[big["ch7_discharge_pct_pro_se"].idxmin()]
    hi = big.loc[big["ch7_discharge_pct_pro_se"].idxmax()]
    m["districts"] = {"districts_with_100_pro_se_ch7_cases": int(len(big)),
                      "ch7_pro_se_discharge_pct_min": [lo["district_name"], r(lo["ch7_discharge_pct_pro_se"])],
                      "ch7_pro_se_discharge_pct_max": [hi["district_name"], r(hi["ch7_discharge_pct_pro_se"])],
                      "ch7_pro_se_discharge_pct_median": r(big["ch7_discharge_pct_pro_se"].median()),
                      "ch7_represented_discharge_pct_min": r(big["ch7_discharge_pct_represented"].min()),
                      "ch7_represented_discharge_pct_max": r(big["ch7_discharge_pct_represented"].max())}
    C.METRICS.write_text(json.dumps(m, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(m, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
