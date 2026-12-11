"""Build the research note (PDF) from results/: every number is read from metrics.json or the tables.

    python report/build_note.py [--out PATH] [--fonts DIR]

Needs Playwright with a Chromium or Chrome browser (python -m pip install playwright;
python -m playwright install chromium). --fonts points to a folder holding the Source Serif 4
and Inter woff2 files (fontsource packages; searched recursively); without it system fonts are used.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import shutil
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
TAB = RES / "tables"
FIG = RES / "figures"
OUT = ROOT / "report" / "LIU_Minjie_Research_Note_Bankruptcy_Representation.pdf"
REPO_URL = "https://github.com/minjieliu726/bankruptcy-attorney-outcomes"


def pct(x, nd=1):
    return f"{x:.{nd}f}%"


def pts(x, nd=1):
    return f"{abs(x):.{nd}f}"


def signed(x, nd=1):
    return f"{x:.{nd}f}".replace("-", "−")


def n(x):
    return f"{int(x):,}"


def district_name(name: str) -> str:
    """'New York (Eastern)' -> 'the Eastern District of New York'; 'Kansas' -> 'Kansas'."""
    if name.endswith(")") and " (" in name:
        state, part = name[:-1].split(" (")
        return f"the {part} District of {state}"
    return name


def font_css(fonts: Path | None) -> str:
    """@font-face rules for Source Serif 4 and Inter woff2 files found anywhere under `fonts`."""
    if not fonts:
        return ""
    found = {f.name: f for f in fonts.rglob("*.woff2")}
    faces = []
    for family, stem, weights in (("Source Serif 4", "source-serif-4", (400, 600)), ("Inter", "inter", (400, 500, 600, 700))):
        for weight in weights:
            for style in ("normal", "italic"):
                f = found.get(f"{stem}-latin-{weight}-{style}.woff2")
                if f:
                    faces.append(f"@font-face {{ font-family: '{family}'; font-weight: {weight}; font-style: {style};"
                                 f" src: url('{f.as_uri()}') format('woff2'); }}")
    return "\n".join(faces)


CSS = """
@page { size: A4; margin: 17mm 20mm 19mm 20mm; }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { margin: 0; font-family: 'Source Serif 4', 'Source Serif Pro', Georgia, serif; font-size: 10pt;
       line-height: 1.46; color: #1d1d1b; }
.sans, h2, h3, .kicker, .byline, .tile .lab, .samp, table, .cap, .foot, .lab { font-family: Inter, 'Helvetica Neue', Arial, sans-serif; }
.rule { height: 4px; background: #1c5cab; margin: 0 0 14px 0; }
.kicker { font-size: 7.6pt; letter-spacing: .16em; color: #1c5cab; font-weight: 600; text-transform: uppercase; }
h1 { font-family: 'Source Serif 4', Georgia, serif; font-weight: 600; font-size: 23pt; line-height: 1.12;
     margin: 6px 0 4px 0; color: #111; }
.sub { font-style: italic; font-size: 12.2pt; color: #55544f; margin: 0 0 8px 0; }
.byline { font-size: 8.4pt; color: #55544f; margin-bottom: 12px; }
.byline b { color: #1d1d1b; }
.abstract { background: #f4f3ee; padding: 10px 14px 11px 14px; margin: 0 0 12px 0; font-size: 9.4pt; line-height: 1.42;
            text-align: justify; hyphens: auto; }
.abstract .lab { display: block; font-size: 7pt; letter-spacing: .16em; color: #1c5cab; font-weight: 600; margin-bottom: 3px; }
.tiles { display: flex; gap: 10px; margin: 0 0 6px 0; }
.tile { flex: 1; border-top: 2px solid #1c5cab; padding-top: 5px; }
.tile .num { font-family: 'Source Serif 4', Georgia, serif; font-weight: 600; font-size: 17pt; color: #1c5cab; line-height: 1.1; }
.tile .num small { font-size: 10pt; color: #55544f; font-weight: 400; }
.tile .lab { font-size: 7.2pt; color: #55544f; line-height: 1.32; margin-top: 3px; }
.samp { font-size: 7.3pt; color: #8a8983; margin: 4px 0 14px 0; }
h2 { font-size: 11.4pt; font-weight: 600; margin: 16px 0 5px 0; color: #111; break-after: avoid; }
h2 .no { color: #1c5cab; margin-right: 8px; }
p { margin: 0 0 7px 0; text-align: justify; hyphens: auto; }
ul { margin: 0 0 8px 0; padding-left: 16px; }
li { margin-bottom: 4px; text-align: justify; }
.fig { margin: 8px 0 10px 0; break-inside: avoid; }
.fig img { width: 100%; display: block; }
.cap { font-size: 7.6pt; color: #55544f; line-height: 1.38; margin-top: 4px; }
.cap b, .tcap b { color: #1c5cab; font-weight: 600; }
.tcap { font-family: Inter, Arial, sans-serif; font-size: 8pt; font-weight: 600; margin: 10px 0 4px 0; break-after: avoid; }
table { border-collapse: collapse; width: 100%; font-size: 7.7pt; margin: 0 0 4px 0; break-inside: avoid; }
th { text-align: left; font-weight: 600; border-top: 1px solid #1d1d1b; border-bottom: 0.6px solid #1d1d1b; padding: 3px 5px; }
td { padding: 2.6px 5px; border-bottom: 0.4px solid #dddcd5; vertical-align: top; }
td.r, th.r { text-align: right; font-variant-numeric: tabular-nums; }
tr.last td { border-bottom: 1px solid #1d1d1b; }
tr.sec td { font-weight: 600; color: #1c5cab; padding-top: 6px; border-bottom: 0.6px solid #1d1d1b; }
.tnote { font-family: Inter, Arial, sans-serif; font-size: 7pt; color: #66655f; margin: 2px 0 10px 0; line-height: 1.35; }
.keep { break-inside: avoid; }
.refs p { font-size: 8.4pt; text-align: left; margin-bottom: 4px; padding-left: 14px; text-indent: -14px; }
a { color: #1c5cab; text-decoration: none; }
.pb { break-before: page; }
"""


def table(header, rows, right=(), last=True, sections=()):
    th = "".join(f'<th class="{"r" if i in right else ""}">{h}</th>' for i, h in enumerate(header))
    body = []
    for k, row in enumerate(rows):
        if k in sections:
            body.append(f'<tr class="sec"><td colspan="{len(header)}">{row}</td></tr>')
            continue
        cls = ' class="last"' if last and k == len(rows) - 1 else ""
        tds = "".join(f'<td class="{"r" if i in right else ""}">{c}</td>' for i, c in enumerate(row))
        body.append(f"<tr{cls}>{tds}</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def build_html(fonts: Path | None) -> str:
    M = json.loads((RES / "metrics.json").read_text())
    c7, c13, coh, dist = M["chapter_7"], M["chapter_13"], M["filing_cohort"], M["districts"]
    deltas = ("oster_delta_for_zero_gap_rmax_1_3", "oster_delta_for_zero_gap_rmax_2")
    prof = pd.read_csv(TAB / "filer_profile.csv")
    shares = pd.read_csv(TAB / "outcome_shares.csv")
    dur = pd.read_csv(TAB / "days_to_disposition.csv")
    gaps = pd.read_csv(TAB / "pro_se_gap_estimates.csv")
    rob = pd.read_csv(TAB / "robustness.csv")
    log_c = pd.read_csv(TAB / "sample_closed_cases.csv")
    log_k = pd.read_csv(TAB / "sample_filing_cohort.csv")
    changes = pd.read_csv(TAB / "representation_changes.csv", index_col=0)
    byday = pd.read_csv(TAB / "filing_cohort_dismissals_by_day_40_52.csv")

    def P(ch, rep):
        return prof[(prof.chapter == ch) & (prof.representation == rep)].iloc[0]

    def S(ch, rep):
        return shares[(shares.chapter == ch) & (shares.representation == rep)].iloc[0]

    def D(ch, outcome, rep):
        return dur[(dur.chapter == ch) & (dur.outcome == outcome) & (dur.representation == rep)].iloc[0]

    def G(ch, y, est):
        return gaps[(gaps.chapter == ch) & (gaps.outcome == y) & (gaps.estimator == est)].iloc[0]

    def R(ch, spec):
        return rob[(rob.chapter == ch) & (rob.specification == spec)].iloc[0]

    def day(ch, rep, d, col="all dismissals"):
        hit = byday[(byday.chapter == ch) & (byday.representation == rep) & (byday.days == d)]
        return int(hit[col].sum())

    EX, LP, LG, RAW = ("Exact match: district and petition profile", "Linear probability, district fixed effects",
                       "Logit, district fixed effects (effect on pro se filers)", "Raw difference")
    SCHED = "Cases with schedules filed, plus income, debt and homeownership"
    n_closed = M["closed_cases"]["cases"]
    groups = [(7, "Represented"), (7, "Pro se"), (13, "Represented"), (13, "Pro se")]
    sched7, sched13 = R(7, SCHED), R(13, SCHED)
    share_sched7 = 100 * sched7.pro_se_cases / c7["pro_se_cases"]
    share_sched13 = 100 * sched13.pro_se_cases / c13["pro_se_cases"]
    d46, d45 = day(13, "Pro se", 46), day(13, "Pro se", 45)
    d46k = day(13, "Pro se", 46, "other reason (K)")
    d46_7, d45_7 = day(7, "Pro se", 46), day(7, "Pro se", 45)

    # ---------------------------------------------------------------- tables
    t1_rows = [
        ["Cases"] + [n(P(ch, r).cases) for ch, r in groups],
        ["Joint petition (spouses)"] + [pct(P(ch, r).joint_petition_pct) for ch, r in groups],
        ["Prior bankruptcy filing in last 8 years"] + [pct(P(ch, r).prior_filing_8y_pct) for ch, r in groups],
        ["Filing fee paid in full at filing"] + [pct(P(ch, r).fee_paid_in_full_pct) for ch, r in groups],
        ["Filing fee paid in installments"] + [pct(P(ch, r).fee_installments_pct) for ch, r in groups],
        ["Filing fee waived (chapter 7 only)"] + [pct(P(ch, r).fee_waived_pct) for ch, r in groups],
        ["Filing fee not paid"] + [pct(P(ch, r).fee_not_paid_pct) for ch, r in groups],
        ["Estimated assets under $50,000"] + [pct(P(ch, r).assets_under_50k_pct) for ch, r in groups],
        ["Estimated liabilities under $50,000"] + [pct(P(ch, r).liabilities_under_50k_pct) for ch, r in groups],
    ]
    head4 = ["", "Ch. 7 represented", "Ch. 7 pro se", "Ch. 13 represented", "Ch. 13 pro se"]
    t1 = table(head4, t1_rows, right=(1, 2, 3, 4))

    outs = ["Discharged", "Dismissed: fee or documents", "Dismissed: plan payments", "Dismissed: other or abuse",
            "Closed, discharge withheld", "Closed, no discharge (other)"]
    t2_rows = [[o] + [pct(S(ch, r)[o]) for ch, r in groups] for o in outs]
    t2 = table(head4, t2_rows, right=(1, 2, 3, 4))

    def mid(ch, o, r):
        d = D(ch, o, r)
        return f"{d.median_days:,.0f} <span style='color:#8a8983'>({d.p25_days:,.0f}–{d.p75_days:,.0f})</span>"

    t3_rows = []
    for ch in (7, 13):
        t3_rows.append(f"Chapter {ch}")
        for o, label in (("Discharged", "Discharged"), ("Dismissed: fee or documents", "Dismissed: fee or documents"),
                         ("Dismissed: other or abuse", "Dismissed: other or abuse"),
                         ("Dismissed: plan payments", "Dismissed: plan payments")):
            dr, dp = D(ch, o, "Represented"), D(ch, o, "Pro se")
            t3_rows.append([label, n(dr.cases), mid(ch, o, "Represented"), n(dp.cases), mid(ch, o, "Pro se")])
    t3 = table(["", "Represented: cases", "median days (IQR)", "Pro se: cases", "median days (IQR)"], t3_rows,
               right=(1, 2, 3, 4), sections=(0, 5))

    def est(ch, y, e):
        g = G(ch, y, e)
        s = signed(g.estimate_pp)
        if e == EX:
            s += f" <span style='color:#8a8983'>[{signed(g.ci_low_pp)}, {signed(g.ci_high_pp)}]</span>"
        elif e == LP:
            s += f" <span style='color:#8a8983'>({g.se_pp:.2f})</span>"
        return s

    def rb(ch, spec):
        r = R(ch, spec)
        return f"{signed(r.estimate_pp)} <span style='color:#8a8983'>({r.se_pp:.2f})</span>"

    t4_rows = ["A. Discharged (pro se minus represented, percentage points)"]
    for e, label in ((RAW, "Raw difference"), (EX, "Exact match: same district and petition profile"),
                     (LP, "Linear probability model, district fixed effects"),
                     (LG, "Logit, district fixed effects (average effect on pro se filers)")):
        t4_rows.append([label, est(7, "discharged", e), est(13, "discharged", e)])
    for spec, label in (("Pro se at closing instead of at filing", "Linear model: representation at closing"),
                        ("Single (non-joint) petitions only", "Linear model: single petitions only"),
                        (SCHED, "Linear model: schedules filed, plus income, debt, homeownership")):
        t4_rows.append([label, rb(7, spec), rb(13, spec)])
    t4_rows.append("B. Dismissed (pro se minus represented, percentage points)")
    for e, label in ((RAW, "Raw difference"), (EX, "Exact match: same district and petition profile"),
                     (LP, "Linear probability model, district fixed effects"),
                     (LG, "Logit, district fixed effects (average effect on pro se filers)")):
        t4_rows.append([label, est(7, "dismissed", e), est(13, "dismissed", e)])
    t4 = table(["", "Chapter 7", "Chapter 13"], t4_rows, right=(1, 2), sections=(0, 8))

    a1 = table(["Step", "Cases"], [[s, n(c)] for s, c in zip(log_c.step, log_c.cases)], right=(1,))
    a2 = table(["Step", "Cases"], [[s, n(c)] for s, c in zip(log_k.step, log_k.cases)], right=(1,))
    coding = [
        ["Discharged", "A standard discharge; B hardship discharge"],
        ["Dismissed: fee or documents", "H failure to pay filing fee; I failure to file information; U both"],
        ["Dismissed: plan payments", "T failure to make plan payments"],
        ["Dismissed: other or abuse", "J abuse; K other reason"],
        ["Closed, discharge withheld", "N, O no financial-management certificate (O printed as 0 in the codebook); P domestic support; S other"],
        ["Closed, no discharge (other)", "D not applicable; E denied; F waived; G revoked; R homestead exemption / felony"],
        ["Excluded from the sample", "L, M transfers; X filed in error; Y split or deconsolidated; Z closed in error"],
    ]
    a3 = table(["Outcome group", "Debtor 1 final disposition codes (D1FDSP)"], coding)

    fig = {k: (FIG / f"{k}.png").as_uri() for k in ("fig1_outcomes", "fig2_cohort", "fig3_gaps", "fig4_districts")}
    pro_close = int(changes.loc["Pro se", "Represented"])
    rep_close = int(changes.loc["Represented", "Pro se"])

    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Does a Lawyer Change the Outcome?</title>
<style>{font_css(fonts)}{CSS}</style></head><body>
<div class="rule"></div>
<div class="kicker">Independent research note · December 2026</div>
<h1>Does a Lawyer Change the Outcome?</h1>
<div class="sub">Attorney representation and U.S. consumer bankruptcy cases, fiscal year 2025</div>
<div class="byline"><b>LIU Minjie</b> · MFin 2026–27, The University of Hong Kong<br>Code and data:
<a href="{REPO_URL}">github.com/minjieliu726/bankruptcy-attorney-outcomes</a></div>

<div class="abstract"><span class="lab">ABSTRACT</span>
This note uses the Federal Judicial Center's Integrated Database to compare consumer bankruptcy cases filed with
and without a lawyer. Among {n(n_closed)} chapter 7 and 13 cases closed in fiscal year 2025,
{pct(c7['discharged_pct_represented'])} of represented chapter 7 debtors received a discharge, against
{pct(c7['discharged_pct_pro_se'])} of those who filed <i>pro se</i>; in chapter 13 the rates were
{pct(c13['discharged_pct_represented'])} and {pct(c13['discharged_pct_pro_se'])}. Pro se cases fail early and
mostly on paperwork: of the chapter 13 petitions filed pro se between October 2024 and January 2025,
{pct(coh['ch13_pro_se_dismissed_pct'])} were dismissed within six months, with a jump on the 46th day, when the
Bankruptcy Code dismisses cases whose required documents are missing. Compared with represented debtors in the same
district who share their petition profile, pro se debtors were discharged {pts(c7['discharge_gap_pp_exact_match'])}
percentage points less often in chapter 7 and {pts(c13['discharge_gap_pp_exact_match'])} points less often in
chapter 13; fixed-effects regressions give similar answers. To remove the gap, selection on unrecorded traits would
have to be {min(c[k] for c in (c7, c13) for k in deltas):.1f} to {max(c[k] for c in (c7, c13) for k in deltas):.1f} times as strong as selection on the recorded
ones, depending on the assumption made. For pro se debtors the discharge rate depends strongly on the district; for
represented debtors it barely does. These are associations, not the causal effect of hiring a lawyer.
</div>

<div class="tiles">
 <div class="tile"><div class="num">{pct(c7['discharged_pct_pro_se'])} <small>vs {pct(c7['discharged_pct_represented'])}</small></div>
  <div class="lab">chapter 7 discharge rate, pro se vs represented, cases closed in FY 2025</div></div>
 <div class="tile"><div class="num">{pct(c13['discharged_pct_pro_se'])} <small>vs {pct(c13['discharged_pct_represented'])}</small></div>
  <div class="lab">chapter 13 discharge rate, pro se vs represented</div></div>
 <div class="tile"><div class="num">{pct(coh['ch13_pro_se_dismissed_pct'])}</div>
  <div class="lab">of pro se chapter 13 petitions dismissed within 180 days ({pct(coh['ch13_represented_dismissed_pct'])} with a lawyer)</div></div>
 <div class="tile"><div class="num">{pts(c7['discharge_gap_pp_exact_match'])}–{pts(c13['discharge_gap_pp_exact_match'])} <small>pts</small></div>
  <div class="lab">discharge gap against represented debtors in the same district with the same petition profile (ch. 7–ch. 13)</div></div>
</div>
<div class="samp">Samples: {n(n_closed)} consumer chapter 7 and 13 cases of individual debtors closed 1 October 2024–30 September 2025 ·
{n(coh['cases'])} petitions filed 1 October 2024–31 January 2025 · Federal Judicial Center, Integrated Database, FY 2025 file</div>

<h2><span class="no">1</span>Question and data</h2>
<p>Individuals in the United States can file for bankruptcy without a lawyer. In chapter 7 the debtor's
non-exempt assets are liquidated and most remaining debts are discharged a few months after filing; in the data
below the median represented debtor was discharged {D(7, 'Discharged', 'Represented').median_days:.0f} days after
filing. In chapter 13 the debtor repays creditors under a plan of three to five years and is discharged at its end.
Both chapters require the debtor to file schedules of assets, debts, income and expenses, a statement of financial
affairs and, before discharge, proof of a financial-management course. This note asks how case outcomes differ
between debtors who file with a lawyer and those who file pro se, and how much of the difference remains when they
are compared with similar debtors.</p>
<p>The data are the Federal Judicial Center's Integrated Database (IDB) for fiscal year 2025, the case records that
the Administrative Office of the U.S. Courts uses for its published caseload statistics. The main sample keeps
voluntary consumer cases of individual debtors, filed under chapter 7 or 13 and closed during the year as counted
in the official statistics; reopened cases and closings that do not decide the case (transfers, splits, closings in
error) are excluded, leaving {n(n_closed)} cases: {n(c7['cases'])} in chapter 7 and {n(c13['cases'])} in chapter 13
(Appendix A). Representation is the court's pro se flag for the first-listed debtor at filing. The outcome is that
debtor's final disposition, grouped into discharge, three kinds of dismissal and closing without discharge
(Appendix B). A second sample follows the {n(coh['cases'])} petitions filed between 1 October 2024 and 31 January
2025 for 180 days, which every one of them completes before the data end on 30 September 2025.</p>

<h2><span class="no">2</span>Who files without a lawyer</h2>
<p>Pro se filers made up {pct(M['closed_cases']['pro_se_pct'], 2)} of the closed cases ({pct(c7['pro_se_pct'])} in
chapter 7 and {pct(c13['pro_se_pct'])} in chapter 13), and they differ from represented filers on every
petition-level measure (Table 1). In chapter 7, {pct(c7['fee_waived_pct_pro_se'])} of pro se filers had the filing
fee waived because they could not pay it and {pct(c7['fee_installments_pct_pro_se'])} paid it in installments,
against {pct(c7['fee_waived_pct_represented'])} and {pct(c7['fee_installments_pct_represented'])} of represented
filers. Pro se filers were also about three times as likely to have filed for bankruptcy in the previous eight years
({pct(c7['prior_filing_pct_pro_se'])} against {pct(c7['prior_filing_pct_represented'])}); in chapter 13 half of
them had ({pct(c13['prior_filing_pct_pro_se'])}). These differences are why the raw gaps below cannot be read as
the effect of a lawyer, and why section 5 compares like with like.</p>
<div class="tcap"><b>Table 1</b>&nbsp; Petition profile by chapter and representation (share of cases)</div>
{t1}
<div class="tnote">Cases closed in FY 2025. Fee status as reported at filing; fee waivers are available only in chapter 7.
Estimated assets and liabilities are the ranges ticked on the petition.</div>

<h2><span class="no">3</span>How the cases end</h2>
<p>Nearly every represented chapter 7 debtor was discharged ({pct(c7['discharged_pct_represented'])}), against
{pct(c7['discharged_pct_pro_se'])} of pro se debtors (Figure 1, Table 2). The difference does not come from
discharges being denied, which is rare in both groups, but from dismissals: {pct(c7['dismissed_any_pct_pro_se'])}
of pro se chapter 7 cases were dismissed, against {pct(c7['dismissed_any_pct_represented'])} of represented cases,
and {pct(c7['dismissed_fee_or_documents_pct_pro_se'])} were dismissed for an unpaid filing fee or missing documents.
In chapter 13, {pct(c13['dismissed_any_pct_pro_se'])} of pro se cases ended in dismissal, {pct(c13['dismissed_fee_or_documents_pct_pro_se'])}
for an unpaid fee or missing documents; only {n(D(13, 'Discharged', 'Pro se').cases)} of
{n(c13['pro_se_cases'])} pro se chapter 13 debtors were discharged. Represented chapter 13 cases fail too, but
later and for a different reason: {pct(S(13, 'Represented')['Dismissed: plan payments'])} were dismissed for missed
plan payments, a median of {D(13, 'Dismissed: plan payments', 'Represented').median_days:.0f} days after filing.</p>
<div class="fig"><img src="{fig['fig1_outcomes']}">
<div class="cap"><b>Figure 1</b> · Final disposition of the first-listed debtor, cases closed in FY 2025, by chapter at filing
and representation at filing. "Closed without discharge" combines discharges withheld and other closings without
discharge (Table 2). n = cases in each group.</div></div>
<div class="tcap"><b>Table 2</b>&nbsp; Final disposition by chapter and representation (share of cases)</div>
{t2}
<div class="tnote">Discharge withheld: mainly no certificate of the required financial-management course. Columns sum to 100%.</div>

<h2><span class="no">4</span>How quickly pro se cases fail</h2>
<p>Closed cases mix filing years, so the timing is clearest in the filing cohort (Figure 2). Within 30 days of filing,
{pct(coh['ch13_pro_se_dismissed_pct_day30'])} of pro se chapter 13 petitions had been dismissed; within 90 days,
{pct(coh['ch13_pro_se_dismissed_pct_day90'])}; within 180 days, {pct(coh['ch13_pro_se_dismissed_pct'])}, against
{pct(coh['ch13_represented_dismissed_pct'])} of represented chapter 13 petitions. In chapter 7 the shares were
{pct(coh['ch7_pro_se_dismissed_pct'])} and {pct(coh['ch7_represented_dismissed_pct'])}. The curves jump on the 46th
day after filing: {d46} pro se chapter 13 petitions were dismissed on that day against {d45} on day 45 (in chapter 7,
{d46_7} against {d45_7}). Under 11 U.S.C. § 521(i), a chapter 7 or 13 case whose debtor has not filed the required
schedules and statements within 45 days is dismissed automatically on the 46th day. Courts code these dismissals
differently: {d46k} of the {d46} day-46 dismissals above are recorded as "other reason" rather than "failure to file
information", so the fee-or-documents group understates paperwork failures.</p>
<div class="fig"><img src="{fig['fig2_cohort']}">
<div class="cap"><b>Figure 2</b> · Cumulative share of new petitions dismissed by each day since filing, petitions filed
1 October 2024–31 January 2025 (each followed to day 180). Solid lines: chapter 13; dashed lines: chapter 7.
n = petitions in each group.</div></div>
<p>The closed cases tell the same story (Appendix Table A3). A pro se dismissal for an unpaid fee or missing documents came a
median of {D(7, 'Dismissed: fee or documents', 'Pro se').median_days:.0f} days after filing in chapter 7 and
{D(13, 'Dismissed: fee or documents', 'Pro se').median_days:.0f} days in chapter 13. Pro se debtors who did reach a
chapter 7 discharge got it almost as quickly as represented ones (median
{D(7, 'Discharged', 'Pro se').median_days:.0f} against {D(7, 'Discharged', 'Represented').median_days:.0f} days):
the difference lies in whether a case gets through its first weeks, not in how long it takes afterwards.</p>


<h2><span class="no">5</span>The lawyer or the debtor?</h2>
<p>Because pro se filers are poorer and more often repeat filers, part of the raw gap would remain even if every
debtor had a lawyer. Three adjustments compare like with like, each estimated separately for the two chapters and
using only information on the petition: filing-fee status, joint petition, a prior filing in the last eight years
and the ranges of estimated assets and liabilities. <i>Exact matching</i> compares each pro se case with represented
cases in the same district that share all of these characteristics and averages the difference over pro se cases;
{pct(c7['exact_match_pro_se_matched_pct'])} of pro se chapter 7 cases and {pct(c13['exact_match_pro_se_matched_pct'])}
of pro se chapter 13 cases have such a counterpart, and a bootstrap over districts gives the 95% interval. A
<i>linear probability model</i> adds district fixed effects, with standard errors clustered by district, and a
<i>logit</i> with the same terms reports the average change in predicted probability over pro se cases.</p>
<p>The adjustments shrink the gap but leave most of it (Figure 3, Table 3). In chapter 7 the discharge gap falls from
{pts(c7['discharge_gap_pp_raw'])} percentage points to between {pts(c7['discharge_gap_pp_exact_match'])} and
{pts(c7['discharge_gap_pp_logit_fe'])}; in chapter 13, from {pts(c13['discharge_gap_pp_raw'])} to between
{pts(c13['discharge_gap_pp_exact_match'])} and {pts(c13['discharge_gap_pp_lpm_fe'])}. Measuring representation at
closing instead of at filing changes little, since few debtors switch ({pro_close:,} pro se filers had a lawyer at
closing and {rep_close:,} represented filers were pro se), and neither does dropping joint petitions. The gap is
smallest among debtors who filed their schedules, with income, debt and homeownership added as controls:
{pts(sched7.estimate_pp)} points in chapter 7 and {pts(sched13.estimate_pp)} in chapter 13. That sample keeps only
{share_sched7:.0f}% of pro se chapter 7 cases and {share_sched13:.0f}% of pro se chapter 13 cases, those that got past
the paperwork, so it removes much of what drives the gap and is best read as the gap that remains even for pro se
debtors who complete their filings.</p>
<div class="fig"><img src="{fig['fig3_gaps']}">
<div class="cap"><b>Figure 3</b> · Pro se minus represented discharge rate. Open circle: raw difference. Filled circles:
adjusted estimates; lines show 95% intervals where available (bootstrap for exact matching, clustered standard errors
for linear models; none for the logit). Chapter 7: {n(c7['cases'])} cases; chapter 13: {n(c13['cases'])} cases.</div></div>
<div class="tcap"><b>Table 3</b>&nbsp; Pro se gap in discharge and dismissal rates under alternative comparisons</div>
{t4}
<div class="tnote">Percentage points, pro se minus represented. Brackets: 95% interval from 1,000 bootstrap draws over districts;
parentheses: standard errors clustered by district. Controls: filing-fee status, joint petition, prior filing in eight
years, estimated asset and liability ranges; districts with fewer than 100 cases in a chapter share one fixed effect.</div>

<p>How strong would selection on unrecorded traits have to be to explain the gap away? Oster's (2019)
coefficient-stability method infers it from how much the gap and the R² move when the recorded controls and district
fixed effects are added to a regression of discharge on representation. In chapter 7 they move the gap from
{pts(c7['discharge_gap_pp_raw'])} to {pts(c7['discharge_gap_pp_lpm_fe'])} points while the R² rises from
{c7['oster_r2_without_controls']:.2f} to {c7['oster_r2_with_controls_and_districts']:.2f}; in chapter 13, from
{pts(c13['discharge_gap_pp_raw'])} to {pts(c13['discharge_gap_pp_lpm_fe'])} while it rises from
{c13['oster_r2_without_controls']:.2f} to {c13['oster_r2_with_controls_and_districts']:.2f}. If, as Oster suggests, no model could explain
more than 1.3 times the R² of the controlled regression, the unrecorded traits would have to be related to
representation {c7['oster_delta_for_zero_gap_rmax_1_3']:.1f} (chapter 7) and {c13['oster_delta_for_zero_gap_rmax_1_3']:.1f} (chapter 13) times as
strongly as the recorded ones to remove the gap; if they were exactly as strongly related, the gap would still be
{pts(c7['oster_discharge_gap_pp_at_delta_1_rmax_1_3'])} and {pts(c13['oster_discharge_gap_pp_at_delta_1_rmax_1_3'])} points. With a
stricter bound of twice the R², the thresholds fall to {c7['oster_delta_for_zero_gap_rmax_2']:.1f} and
{c13['oster_delta_for_zero_gap_rmax_2']:.1f} and the gap under equal selection to {pts(c7['oster_discharge_gap_pp_at_delta_1_rmax_2'])} and
{pts(c13['oster_discharge_gap_pp_at_delta_1_rmax_2'])} points. The sign of the gap survives under both bounds, but its size, in chapter 7
especially, depends on how much the unrecorded traits matter, and the benchmark is only as informative as the
recorded controls, which describe the petition rather than the debtor.</p>

<h2><span class="no">6</span>Where the case is filed</h2>
<p>For represented chapter 7 debtors the court hardly matters: across the {dist['districts_with_100_pro_se_ch7_cases']}
districts with at least 100 pro se chapter 7 cases, their discharge rate stays between
{pct(dist['ch7_represented_discharge_pct_min'])} and {pct(dist['ch7_represented_discharge_pct_max'])}. For pro se
debtors it ranges from {pct(dist['ch7_pro_se_discharge_pct_min'][1])} in {district_name(dist['ch7_pro_se_discharge_pct_min'][0])}
to {pct(dist['ch7_pro_se_discharge_pct_max'][1])} in {district_name(dist['ch7_pro_se_discharge_pct_max'][0])}, around a median of
{pct(dist['ch7_pro_se_discharge_pct_median'])} (Figure 4). The data do not say why. Local procedures, the help
available to self-represented filers and the mix of debtors who file alone are all candidates that this database
cannot separate; the district table in the repository is a starting point for that question.</p>
<div class="fig"><img src="{fig['fig4_districts']}">
<div class="cap"><b>Figure 4</b> · Chapter 7 discharge rate by district for pro se and represented debtors, cases closed in
FY 2025; districts with at least 100 pro se chapter 7 cases. Each dot is one district; vertical position within a row
is jittered only to separate dots. Black tick: median district.</div></div>

<h2><span class="no">7</span>What the data cannot say</h2>
<ul>
<li><b>Association, not a causal effect.</b> Who hires a lawyer is not random, and the database records nothing about
a debtor beyond the petition: not education, the complexity of the finances, or why the debtor filed alone. The
estimates say how much worse comparable pro se debtors fare, not what a lawyer would change for a given debtor.
Section 5 shows how strong that selection would have to be to explain the gap away.</li>
<li><b>No attorney identities.</b> The database flags whether a debtor is represented but does not name lawyers, so
the performance of individual lawyers or firms cannot be compared.</li>
<li><b>Closed cases mix filing years.</b> Chapter 13 discharges in FY 2025 mostly end plans begun in 2019 or 2020, while
early dismissals come from recent filings. The filing cohort removes this problem for the first six months only.</li>
<li><b>Coding and reporting.</b> Courts record similar dismissals under different codes, and the financial fields are
reported by debtors and not verified. The analysis covers one fiscal year.</li>
</ul>

<h2><span class="no">8</span>Reproducibility</h2>
<p>The repository at <a href="{REPO_URL}">{REPO_URL.replace('https://', '')}</a> holds the code, the two analysis
extracts and every table and figure in this note. <span class="sans" style="font-size:8.6pt">scripts/run_all.py</span>
rebuilds the results from the extracts in about half a minute, or from the raw FJC file when it has been downloaded
(its SHA-256 is checked first); this note is generated from the outputs by
<span class="sans" style="font-size:8.6pt">report/build_note.py</span>, so its numbers are read from the results rather
than typed. The test suite checks the outcome coding, compares the fixed-effects estimator with statsmodels on
simulated data, recomputes the headline figures from the extracts and, when the raw file is present, rebuilds the
extracts byte for byte.</p>

<h2>References</h2>
<div class="refs">
<p>Federal Judicial Center. <i>Integrated Database: bankruptcy cases filed, terminated, and pending, FY 2008–present</i>.
FY 2025 file <span class="sans" style="font-size:8pt">cpbankfy25_0.zip</span>, SHA-256 {M['source']['sha256'][:16]}…;
<a href="https://fjc.gov/node/13181">fjc.gov/node/13181</a>, accessed 10 December 2026.</p>
<p>Federal Judicial Center (2023). <i>Bankruptcy Petition NewSTATS Snapshots (BPNS) Database Codebook</i>. February 2023.</p>
<p>Oster, E. (2019). Unobservable selection and coefficient stability: Theory and evidence. <i>Journal of Business
&amp; Economic Statistics, 37</i>(2), 187–204.</p>
<p>11 U.S.C. § 521(i): automatic dismissal of a voluntary chapter 7 or 13 case if the required information is not filed
within 45 days of the petition.</p>
<p>11 U.S.C. § 1322(d): length of a chapter 13 plan (three or five years).</p>
</div>

<h2>Appendix A · Samples and timing</h2>
<div class="tcap"><b>Table A1</b>&nbsp; Closed cases, FY 2025</div>
{a1}
<div class="tcap"><b>Table A2</b>&nbsp; Filing cohort, petitions filed 1 October 2024–31 January 2025</div>
{a2}
<div class="tnote">The closing and filing indicators select the cases counted in the published statistics; they leave out
intra-district transfers. Reopened cases are identified by the generation field in the case key.</div>
<div class="tcap"><b>Table A3</b>&nbsp; Days from filing to final disposition, cases closed in FY 2025</div>
{t3}
<div class="tnote">IQR: interquartile range. Chapter 13 discharges follow a three- to five-year plan:
{pct(c13['represented_discharges_filed_2019_2020_pct'])} of represented chapter 13 discharges in FY 2025 came from cases filed in 2019 or 2020.</div>
<h2>Appendix B · Outcome coding</h2>
{a3}
<div class="tnote">Codes valid for cases filed since 17 October 2006 (codebook, DEBTOR1 FINAL DISPOSITION).</div>


</body></html>"""
    return html


async def render(html_path: Path, out: Path) -> None:
    from playwright.async_api import async_playwright

    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=chrome) if chrome else await p.chromium.launch()
        page = await browser.new_page()
        await page.goto(html_path.as_uri())
        await page.evaluate("document.fonts.ready")
        footer = ("<div style='width:100%;font-family:Inter,Arial,sans-serif;font-size:6.8pt;color:#8a8983;"
                  "padding:0 20mm;display:flex;justify-content:space-between'><span>LIU Minjie · Attorney representation "
                  "and U.S. consumer bankruptcy, FY 2025</span><span><span class='pageNumber'></span> / "
                  "<span class='totalPages'></span></span></div>")
        await page.pdf(path=str(out), format="A4", print_background=True, display_header_footer=True,
                       header_template="<div></div>", footer_template=footer,
                       margin={"top": "17mm", "bottom": "19mm", "left": "20mm", "right": "20mm"})
        await browser.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--fonts", type=Path, default=None)
    args = ap.parse_args()
    args.out = args.out.resolve()  # relative paths work too (the browser needs absolute file URIs)
    args.fonts = args.fonts.resolve() if args.fonts else None
    html = build_html(args.fonts)
    html_path = args.out.with_suffix(".html")
    html_path.write_text(html, encoding="utf-8")
    asyncio.run(render(html_path, args.out))
    html_path.unlink()
    from pypdf import PdfReader, PdfWriter
    reader = PdfReader(args.out)
    writer = PdfWriter(clone_from=reader)
    writer.add_metadata({"/Title": "Does a Lawyer Change the Outcome? Attorney Representation and U.S. Consumer Bankruptcy, FY 2025",
                         "/Author": "LIU Minjie", "/Subject": "Independent research note",
                         "/CreationDate": f"D:{date.today():%Y%m%d}000000"})
    writer.write(args.out)
    print(f"wrote {args.out} ({len(reader.pages)} pages)")


if __name__ == "__main__":
    main()
