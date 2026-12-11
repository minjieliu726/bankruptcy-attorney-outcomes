# Does a Lawyer Change the Outcome? Attorney Representation in U.S. Consumer Bankruptcy, FY 2025

[![tests](https://github.com/minjieliu726/bankruptcy-attorney-outcomes/actions/workflows/tests.yml/badge.svg)](https://github.com/minjieliu726/bankruptcy-attorney-outcomes/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.12%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

How do bankruptcy cases end for debtors who file without a lawyer (*pro se*), and how much of the
difference remains when they are compared with similar debtors who had one? This project uses the
Federal Judicial Center's Integrated Database to follow **505,430** consumer chapter 7 and 13 cases closed
in fiscal year 2025 and **158,963** petitions filed between October 2024 and January 2025. One script
rebuilds every table, figure and number from the public file, and the test suite checks the headline figures.

📄 **Research note:** [`report/LIU_Minjie_Research_Note_Bankruptcy_Representation.pdf`](report/LIU_Minjie_Research_Note_Bankruptcy_Representation.pdf)

## Key results

| Question | Result |
| --- | --- |
| How often are debtors discharged? | Chapter 7: **97.5%** with a lawyer, **68.2%** pro se. Chapter 13: **50.3%** with a lawyer, **2.1%** pro se |
| Why do pro se cases fail? | Mostly paperwork: **17.0%** (ch. 7) and **60.0%** (ch. 13) of pro se cases were dismissed for an unpaid filing fee or missing documents, against 0.6% and 2.9% with a lawyer |
| How fast? | **90.9%** of pro se chapter 13 petitions filed Oct 2024–Jan 2025 were dismissed within 180 days (13.0% with a lawyer). Dismissals jump on day 46, when 11 U.S.C. § 521(i) dismisses cases without their schedules |
| Is it the lawyer or the debtor? | Comparing debtors in the same district with the same petition profile, the discharge gap is **23.5 points** (ch. 7) and **32.3 points** (ch. 13); regression estimates are 25.9–26.8 and 34.2–36.7. To remove the gap, selection on unrecorded traits would have to be **1.4 to 5.9 times** as strong as on the recorded ones (Oster, 2019) |
| Does the court matter? | Across 42 districts the pro se chapter 7 discharge rate ranges from **38.5%** to **87.6%**; with a lawyer it stays between 93.5% and 99.5% |
| Who files alone? | 7.65% of closed cases. In chapter 7, 34.6% of pro se filers had the filing fee waived, against 1.7% of represented filers |

![Outcomes by representation](results/figures/fig1_outcomes.png)

![Dismissals in the first six months](results/figures/fig2_cohort.png)

![Adjusted gaps](results/figures/fig3_gaps.png)

![District variation](results/figures/fig4_districts.png)

## Data

Federal Judicial Center, Integrated Database, *bankruptcy cases filed, terminated and pending*, FY 2025 snapshot
(`cpbankfy25_0.zip`, 1,224,862 case records; <https://fjc.gov/node/13181>). These are the records the
Administrative Office of the U.S. Courts uses for its published caseload statistics; they are a U.S. government
work. The raw file (116 MB) is not stored here: `scripts/download_data.py` fetches it and checks its SHA-256.
The two analysis extracts it produces are in `data/processed/` (no case numbers, ZIP codes or exact dates), so the
analysis runs without the download. Sample construction, field definitions and the outcome coding are in
[`data/README.md`](data/README.md).

```mermaid
flowchart LR
    A["FJC IDB FY 2025<br/>1,224,862 case records"] --> B["Closed in FY 2025<br/>individual, consumer,<br/>chapter 7 or 13"]
    A --> C["Filed Oct 2024 to Jan 2025<br/>new petitions"]
    B --> D["505,430 closed cases<br/>outcome = final disposition"]
    C --> E["158,963 petitions<br/>followed 180 days"]
    D --> F["Outcome shares<br/>days to disposition"]
    D --> G["Adjusted gaps<br/>exact match, LPM, logit<br/>district fixed effects"]
    D --> H["District table"]
    E --> I["Dismissal curves<br/>day-46 jump"]
    F --> R["results/<br/>tables + figures + metrics.json"]
    G --> R
    H --> R
    I --> R
```

## Method

- **Representation**: the clerk's pro se flag for the first-listed debtor at filing (`ORGD1FPRSE`). Representation
  at closing is a robustness check; only 1,103 pro se filers had a lawyer at closing and 1,485 represented filers
  were pro se at closing.
- **Outcome**: the first-listed debtor's final disposition (`D1FDSP`): discharge; dismissal for an unpaid fee or
  missing documents, for missed plan payments, or for other reasons; or closing without discharge. Transfers,
  splits and closings in error are excluded.
- **Adjusted comparisons** (chapters estimated separately; controls are petition-level: filing-fee status, joint
  petition, prior filing in eight years, estimated asset and liability ranges):
  - *Exact match*: pro se cases against represented cases in the same district with identical controls,
    averaged over pro se cases; 95% interval from 1,000 district bootstrap draws.
  - *Linear probability model* with district fixed effects and district-clustered standard errors.
  - *Logit* with district fixed effects: mean change in predicted probability over pro se cases.
- **Sensitivity to unobserved selection**: Oster's (2019) coefficient stability, from how much the gap and the R²
  move when the controls and district fixed effects are added: the selection on unrecorded traits, relative to the
  recorded ones, that would remove the gap (δ), and the gap if both were equally strong (δ = 1), for a maximum R² of
  1.3 times the controlled R² (Oster's rule of thumb) and, more strictly, twice it.
- **Filing cohort**: every petition filed between 1 October 2024 and 31 January 2025 is followed for 180 days,
  which avoids the mix of filing years in closed cases.

| Specification (discharge gap, percentage points) | Chapter 7 | Chapter 13 |
| --- | ---: | ---: |
| Raw difference | −29.3 | −48.2 |
| Exact match: district and petition profile | −23.5 [−27.7, −20.1] | −32.3 [−38.1, −26.0] |
| Linear probability, district fixed effects | −25.9 (1.94) | −36.7 (1.92) |
| Logit, district fixed effects | −26.8 | −34.2 |
| Representation at closing | −26.0 | −35.9 |
| Single petitions only | −25.4 | −35.9 |
| Cases with schedules filed, plus income, debt and homeownership | −15.3 | −30.0 |

Brackets: 95% bootstrap interval; parentheses: clustered standard error. The last row keeps only debtors who
filed their schedules (71% of pro se chapter 7 and 23% of pro se chapter 13 cases), so it removes part of the
paperwork failures that drive the gap.

| Sensitivity to unobserved selection (Oster, 2019) | Chapter 7 | Chapter 13 |
| --- | ---: | ---: |
| R² of the discharge regression: representation only → with controls and districts | 0.13 → 0.16 | 0.07 → 0.16 |
| δ that would remove the gap, maximum R² = 1.3 × controlled R² | 4.8 | 5.9 |
| Gap if δ = 1 (points) | −20.5 | −30.4 |
| δ that would remove the gap, maximum R² = 2 × controlled R² | 1.4 | 1.8 |
| Gap if δ = 1 (points) | −7.8 | −15.9 |

δ above 1 means selection on unrecorded traits would have to be stronger than selection on the recorded ones. The
sign of the gap survives under both bounds, but its size, especially in chapter 7, depends on how much the
unrecorded traits matter; and the recorded controls describe the petition rather than the debtor, which limits how
much this benchmark can say.

## What this does and does not show

- **Association, not a causal effect.** Who hires a lawyer is not random, and the database records nothing about
  debtors beyond the petition. The estimates say how much worse comparable pro se debtors fare, not what a lawyer
  would change for a given debtor; the sensitivity table above shows how strong that selection would have to be.
- **No attorney identities.** The database flags representation but does not name lawyers, so individual lawyers
  or firms cannot be compared.
- **Closed cases mix filing years.** Two thirds of represented chapter 13 discharges in FY 2025 end plans begun in
  2019 or 2020 (median 1,868 days after filing), while early dismissals come from recent filings; the filing cohort
  addresses the first six months only.
- **Coding varies by court.** Of the 275 pro se chapter 13 dismissals on day 46, 172 are coded "other reason"
  rather than "failure to file information", so the fee-or-documents group understates paperwork failures.
- One fiscal year; financial fields are reported by debtors and not verified.

## Reproduce

```bash
git clone https://github.com/minjieliu726/bankruptcy-attorney-outcomes.git
cd bankruptcy-attorney-outcomes
python -m pip install -r requirements.txt
python scripts/run_all.py        # from the committed extracts, about 30 seconds
python -m pytest -q              # tests

python scripts/download_data.py  # optional: the 116 MB FJC file, checked against data/SHA256SUMS
python scripts/run_all.py        # now rebuilds the extracts from the raw file first
```

`make install`, `make data`, `make results` and `make test` do the same. `results/tables/district_summary.csv`
is a tidy district-level table that can go straight into Tableau or Power BI.

## Layout

```text
├── data/
│   ├── README.md               source, checksums, fields, sample construction, outcome coding
│   ├── SHA256SUMS              checksums of the FJC file and codebook
│   ├── district_codes.csv      district names (codebook appendix A)
│   ├── processed/              analysis extracts written by run_all.py
│   └── raw/                    FJC download (git-ignored)
├── src/bkoutcomes/
│   ├── config.py               paths, source URLs, sample windows
│   ├── outcomes.py             disposition codes to outcome groups
│   ├── data.py                 reading the SAS file, building both samples
│   ├── analysis.py             tables, exact matching, fixed-effects models, cohort curves
│   └── figures.py              the four figures
├── scripts/
│   ├── download_data.py
│   └── run_all.py              one command for every table, figure and metric
├── results/
│   ├── metrics.json            headline numbers used in this README and the note
│   ├── tables/                 CSV tables
│   └── figures/                PNG figures
├── report/                     research note (PDF) and the script that builds it
└── tests/                      outcome coding, estimators against statsmodels, published numbers
```

## 中文简介

**美国个人破产案件：律师代理与案件结果（2025 财年）**

本项目使用美国联邦司法中心（FJC）公开的破产案件数据库，分析 2025 财年结案的 505,430 件个人消费者破产案件（第 7 章和第 13 章），以及 2024 年 10 月至 2025 年 1 月新提交的 158,963 件申请，比较有律师代理和自行申请（pro se）的债务人在免责、驳回和结案时长上的差异。

- **免责率差距大**：第 7 章有律师的免责率 97.5%，自行申请 68.2%；第 13 章分别为 50.3% 和 2.1%。
- **失败主要卡在材料上**：自行申请的案件中，第 7 章有 17.0%、第 13 章有 60.0% 因未缴申请费或材料不全被驳回，有律师的分别只有 0.6% 和 2.9%。
- **失败来得很快**：自行申请的第 13 章案件中，90.9% 在提交后 180 天内被驳回；第 46 天出现明显跳升，对应《破产法》第 521(i) 条的自动驳回规定。
- **对未观测因素的敏感性**：按 Oster（2019）系数稳定性方法，未记录的债务人特征与是否请律师的关联，至少要达到已记录特征的 1.4–5.9 倍（取决于对最大 R² 的假设），才能把差距完全解释掉；差距的方向稳健，但第 7 章的幅度对这一假设较敏感。
- **控制差异后仍显著**：在同一地区、申请材料特征相同的债务人之间比较，第 7 章免责率差 23.5 个百分点，第 13 章差 32.3 个百分点；回归估计分别为 25.9–26.8 和 34.2–36.7 个百分点。
- **地区差异明显**：42 个地区中，自行申请的第 7 章免责率从 38.5% 到 87.6% 不等；有律师的始终在 93.5%–99.5% 之间。

方法：Python（pandas、statsmodels）清洗数据，按地区和申请特征精确匹配，并用带地区固定效应的线性概率模型和 Logit 模型估计差距，以地区聚类标准误和自助法给出置信区间。结果为相关关系而非因果效应；数据库不含律师身份，无法比较个别律师的表现。

## Author

LIU Minjie · MFin candidate, The University of Hong Kong · BS in Accountancy + Data Science, University of Illinois Urbana-Champaign

Analysis and code were written with the help of an AI assistant (Claude); every number comes from the code in this repository.

## License

Code: MIT (see `LICENSE`). Data: U.S. government work (Federal Judicial Center).
