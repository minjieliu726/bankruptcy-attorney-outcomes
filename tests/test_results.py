"""The published numbers (results/metrics.json, README, research note) against the data."""
import gzip
import json

import pandas as pd
import pytest

from bkoutcomes import analysis as A
from bkoutcomes import config as C
from bkoutcomes import data as D

M = json.loads(C.METRICS.read_text())


@pytest.fixture(scope="module")
def closed():
    return A.add_outcomes(D.read_closed())


@pytest.fixture(scope="module")
def cohort():
    return D.read_cohort()


def test_sample_sizes_match_the_construction_logs(closed, cohort):
    assert len(closed) == M["closed_cases"]["cases"] == 505_430
    assert len(cohort) == M["filing_cohort"]["cases"] == 158_963
    assert pd.read_csv(C.TABLES / "sample_closed_cases.csv")["cases"].iloc[-1] == len(closed)
    assert pd.read_csv(C.TABLES / "sample_filing_cohort.csv")["cases"].iloc[-1] == len(cohort)
    assert pd.read_csv(C.TABLES / "sample_closed_cases.csv")["cases"].iloc[0] == 1_224_862


def test_discharge_and_dismissal_rates(closed):
    for ch in C.CHAPTERS:
        sub = closed[closed["chapter"] == ch]
        for flag, key in ((0, "represented"), (1, "pro_se")):
            g = sub[sub["pro_se"] == flag]
            assert round(100 * g["discharged"].mean(), 1) == M[f"chapter_{ch}"][f"discharged_pct_{key}"]
            fee_docs = g["outcome"].eq("Dismissed: fee or documents").mean()
            assert round(100 * fee_docs, 1) == M[f"chapter_{ch}"][f"dismissed_fee_or_documents_pct_{key}"]


def test_numbers_quoted_in_the_readme_and_note():
    c7, c13, coh = M["chapter_7"], M["chapter_13"], M["filing_cohort"]
    assert (c7["discharged_pct_represented"], c7["discharged_pct_pro_se"]) == (97.5, 68.2)
    assert (c13["discharged_pct_represented"], c13["discharged_pct_pro_se"]) == (50.3, 2.1)
    assert (c7["dismissed_fee_or_documents_pct_pro_se"], c13["dismissed_fee_or_documents_pct_pro_se"]) == (17.0, 60.0)
    assert (c7["discharge_gap_pp_raw"], c13["discharge_gap_pp_raw"]) == (-29.3, -48.2)
    assert (c7["discharge_gap_pp_lpm_fe"], c13["discharge_gap_pp_lpm_fe"]) == (-25.9, -36.7)
    assert (c7["discharge_gap_pp_exact_match"], c13["discharge_gap_pp_exact_match"]) == (-23.5, -32.3)
    assert (c7["oster_delta_for_zero_gap_rmax_1_3"], c13["oster_delta_for_zero_gap_rmax_1_3"]) == (4.77, 5.87)
    assert (c7["oster_delta_for_zero_gap_rmax_2"], c13["oster_delta_for_zero_gap_rmax_2"]) == (1.43, 1.76)
    assert (c7["oster_discharge_gap_pp_at_delta_1_rmax_1_3"], c13["oster_discharge_gap_pp_at_delta_1_rmax_1_3"]) == (-20.5, -30.4)
    assert (c7["oster_discharge_gap_pp_at_delta_1_rmax_2"], c13["oster_discharge_gap_pp_at_delta_1_rmax_2"]) == (-7.8, -15.9)
    assert (coh["ch13_pro_se_dismissed_pct"], coh["ch13_represented_dismissed_pct"]) == (90.9, 13.0)
    assert (coh["ch7_pro_se_dismissed_pct"], coh["ch7_represented_dismissed_pct"]) == (26.1, 1.1)
    assert M["closed_cases"]["pro_se_pct"] == 7.65


def test_adjusted_gaps_recompute_from_the_extract(closed):
    for ch in C.CHAPTERS:
        d = closed[closed["chapter"] == ch]
        b, se = A.fe_lpm(d["discharged"], A.design(d), A.fe_groups(d), d["district"])
        assert round(100 * b["pro_se"], 1) == M[f"chapter_{ch}"]["discharge_gap_pp_lpm_fe"]
        assert round(100 * se["pro_se"], 2) == M[f"chapter_{ch}"]["discharge_gap_pp_lpm_fe_se"]
        m = A.exact_match(d, "discharged")
        assert round(100 * m["att"], 1) == M[f"chapter_{ch}"]["discharge_gap_pp_exact_match"]
        assert [round(100 * m["ci_low"], 1), round(100 * m["ci_high"], 1)] == M[f"chapter_{ch}"]["discharge_gap_pp_exact_match_ci"]


def test_filing_cohort_shares(cohort):
    tab = A.cohort_summary(cohort)
    for ch in C.CHAPTERS:
        for rep, key in (("Represented", "represented"), ("Pro se", "pro_se")):
            row = tab[(tab["chapter"] == ch) & (tab["representation"] == rep)].iloc[0]
            assert round(row["dismissed_pct"], 1) == M["filing_cohort"][f"ch{ch}_{key}_dismissed_pct"]
            assert int(row["cases"]) == M["filing_cohort"][f"ch{ch}_{key}_cases"]


def test_figures_exist():
    for name in ("fig1_outcomes", "fig2_cohort", "fig3_gaps", "fig4_districts"):
        assert (C.FIGURES / f"{name}.png").stat().st_size > 10_000


@pytest.mark.skipif(not (C.RAW / C.RAW_ZIP_NAME).exists(), reason="FJC file not downloaded (make data)")
def test_extracts_rebuild_byte_for_byte_from_the_fjc_file():
    raw = D.read_raw()
    for build, path in ((D.build_closed, C.CLOSED_EXTRACT), (D.build_cohort, C.COHORT_EXTRACT)):
        df, _ = build(raw)
        with gzip.open(path, "rt") as f:
            assert df.to_csv(index=False, lineterminator="\n") == f.read()
