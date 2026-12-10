# Data

## Source

**Federal Judicial Center (FJC), Integrated Database (IDB): bankruptcy cases filed, terminated and pending, FY 2025 snapshot.**
Page: <https://fjc.gov/node/13181> · file `cpbankfy25_0.zip` (SAS dataset `cpbankfy25.sas7bdat`, 1,224,862 records, 87 fields) ·
codebook: *Bankruptcy Petition NewSTATS Snapshots (BPNS) Database Codebook*, February 2023.

The FY 2025 snapshot holds one record for every bankruptcy case that was filed or closed between
1 October 2024 and 30 September 2025, or was pending on 30 September 2025. The records are the ones the
Administrative Office of the U.S. Courts uses for its published caseload tables. The data are a U.S.
government work and are not subject to copyright.

`python scripts/download_data.py` downloads both files into `data/raw/` (ignored by git, 116 MB) and checks them against
`SHA256SUMS`:

| File | Size | SHA-256 |
| --- | --- | --- |
| `cpbankfy25_0.zip` | 116.1 MB | `633ac642e73b5a79c216397c602db473d3587f9547676a349f63f5c769872f83` |
| `bankruptcy_idb_codebook_rev02282023.pdf` | 0.5 MB | `3208a6d4a7e780fdac9b7e5de875d96e6bae9bd7b3786efc8078a81ce1a909f5` |

Files downloaded on 10 December 2026. The FJC revises its files from time to time (it reposted all bankruptcy
files in November 2021 after correcting debtor-level fields), so a later download may not match these checksums.

## Fields used

| Field | Codebook name | Use |
| --- | --- | --- |
| `SNAPCLOS`, `SNAPFILE` | Closing / filing indicator | Cases counted as closed or filed in FY 2025 in the published statistics |
| `DBTRTYP`, `NTRDBT`, `CASETYP` | Type of debtor, nature of debt, type of case | Individual debtors with primarily consumer debts, voluntary petitions |
| `ORGFLCHP`, `CLCHPT` | Original filing chapter, closing chapter | Chapter 7 or 13 at filing |
| `CASEKEY` (generation), `ORIGIN` | Case key, origin | Drop reopened cases; the cohort also drops cases transferred in or split off |
| `ORGD1FPRSE`, `D1CPRSE` | Debtor 1 pro se at filing / at closing | Representation (`y` = pro se) |
| `D1FDSP`, `D1FDSPDT` | Debtor 1 final disposition and its date | Outcome and timing |
| `ORGFLDT`, `FILEDATE` | Original filing date, filing date | Days from filing to disposition |
| `JOINT`, `PRFILE`, `ORGFEESTS` | Joint petition, prior filing in 8 years, filing-fee status at filing | Controls |
| `EASST`, `ELBLTS` | Estimated assets and liabilities (ranges on the petition) | Controls |
| `CNTMNTHI`, `TOTLBLTS`, `REALPROP` | Current monthly income, total liabilities, real property (schedules) | Robustness controls, where filed |
| `DISTRICT` | District | Fixed effects, matching cells, district table (`district_codes.csv`, codebook appendix A) |

Debtor ZIP code and county are not read.

## Samples

`scripts/run_all.py` writes two extracts to `data/processed/` (no case numbers, ZIP codes or exact dates).
The construction logs are in `results/tables/sample_closed_cases.csv` and `results/tables/sample_filing_cohort.csv`.

**Closed cases, FY 2025 (`closed_fy2025.csv.gz`, 505,430 cases)**

| Step | Cases |
| --- | ---: |
| All records in the FY 2025 snapshot | 1,224,862 |
| Closed during FY 2025 (closing indicator) | 536,590 |
| Individual debtor | 525,759 |
| Debts primarily consumer debts | 514,337 |
| Voluntary petition | 514,277 |
| Filed under chapter 7 or chapter 13 | 513,867 |
| Original case, not a reopening | 505,780 |
| Decided in this court (no transfer, split or closing in error) | 505,436 |
| Representation at filing recorded | 505,431 |
| Fee status and estimated assets and liabilities recorded | 505,430 |

**Filing cohort, 1 October 2024 to 31 January 2025 (`filed_oct2024_jan2025.csv.gz`, 158,963 cases)**

| Step | Cases |
| --- | ---: |
| All records in the FY 2025 snapshot | 1,224,862 |
| Filed during FY 2025 (filing indicator) | 557,376 |
| Individual debtor | 544,543 |
| Debts primarily consumer debts | 532,136 |
| Voluntary petition | 532,065 |
| Filed under chapter 7 or chapter 13 | 531,563 |
| New petition (not reopened, transferred in or split) | 523,280 |
| Filed 2024-10-01 to 2025-01-31 | 159,179 |
| Representation at filing recorded | 159,179 |
| Not moved out of the court (transfer, split or closing in error) | 158,963 |

Every cohort case has at least 242 days of follow-up before the snapshot ends on 30 September 2025, so
dismissals within 180 days of filing are fully observed, with two months to spare for the closing to be reported.

## Outcome coding (`D1FDSP`)

| Group | Codes |
| --- | --- |
| Discharged | A standard discharge, B hardship discharge |
| Dismissed: fee or documents | H failure to pay filing fee, I failure to file information, U both |
| Dismissed: plan payments | T failure to make plan payments |
| Dismissed: other or abuse | J abuse, K other reason |
| Closed, discharge withheld | N, O (no financial-management certificate; printed as `0` in the codebook), P, S |
| Closed, no discharge (other) | D not applicable, E denied, F waived, G revoked, R homestead/felony |
| Excluded (not decided in this court) | L, M transfers; X filed in error; Y split; Z closed in error |
