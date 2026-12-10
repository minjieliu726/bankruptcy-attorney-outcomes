"""Paths, source files and analysis settings."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
RESULTS = ROOT / "results"
TABLES = RESULTS / "tables"
FIGURES = RESULTS / "figures"
METRICS = RESULTS / "metrics.json"

# Federal Judicial Center, Integrated Database (IDB), bankruptcy petitions, FY 2025 snapshot
SOURCE_PAGE = "https://fjc.gov/node/13181"
RAW_ZIP_NAME = "cpbankfy25_0.zip"
RAW_ZIP_URL = "https://www.fjc.gov/sites/default/files/idb/datasets/cpbankfy25_0.zip"
RAW_SAS_NAME = "cpbankfy25.sas7bdat"
CODEBOOK_NAME = "bankruptcy_idb_codebook_rev02282023.pdf"
CODEBOOK_URL = ("https://www.fjc.gov/sites/default/files/idb/codebooks/"
                "Bankruptcy%20IDB%20Online%20Codebook%20rev%2002282023.pdf")
CHECKSUMS = DATA / "SHA256SUMS"
DISTRICTS = DATA / "district_codes.csv"

# Analysis extracts written by scripts/run_all.py from the raw file (no case identifiers)
CLOSED_EXTRACT = PROCESSED / "closed_fy2025.csv.gz"
COHORT_EXTRACT = PROCESSED / "filed_oct2024_jan2025.csv.gz"

# Fiscal year 2025 runs from 1 October 2024 to 30 September 2025
FY_START = "2024-10-01"
FY_END = "2025-09-30"

# Filing cohort: every case filed in the first four months of FY 2025 has at least
# 242 days of follow-up before the snapshot ends, so a 180-day window is fully observed
# and leaves two months for a dismissal order to be closed and reported.
COHORT_FROM = "2024-10-01"
COHORT_TO = "2025-01-31"
COHORT_WINDOW_DAYS = 180

# Columns read from the SAS file. Debtor ZIP code and county are not read.
RAW_COLUMNS = [
    "SNAPFILE", "SNAPCLOS", "CASEKEY", "DISTRICT", "ORIGIN", "ORGFLDT", "FILEDATE",
    "ORGFLCHP", "CLCHPT", "NTRDBT", "JOINT", "ORGD1FPRSE", "D1CPRSE", "ORGFEESTS",
    "CASETYP", "DBTRTYP", "PRFILE", "EASST", "ELBLTS", "REALPROP", "TOTLBLTS",
    "CNTMNTHI", "D1FDSP", "D1FDSPDT",
]

CHAPTERS = (7, 13)
DISTRICT_MIN_PRO_SE = 100   # districts shown in the district comparison need this many pro se cases
