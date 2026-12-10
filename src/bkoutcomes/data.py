"""Read the FJC bankruptcy IDB snapshot and build the two analysis samples."""
from __future__ import annotations

import hashlib
import tempfile
import zipfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import config
from .outcomes import CODE_TO_OUTCOME, NOT_DECIDED_HERE


# ---------------------------------------------------------------- raw file
def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def expected_checksums(path: Path = config.CHECKSUMS) -> dict[str, str]:
    out = {}
    for line in path.read_text().splitlines():
        if line.strip():
            digest, name = line.split()
            out[name] = digest
    return out


def verify_raw(zip_path: Path) -> None:
    want = expected_checksums()[zip_path.name]
    got = sha256(zip_path)
    if got != want:
        raise ValueError(f"{zip_path.name}: sha256 {got} does not match {want}")


def read_raw(zip_path: Path = config.RAW / config.RAW_ZIP_NAME) -> pd.DataFrame:
    """Read the needed columns of the SAS file inside the FJC zip archive."""
    import pyreadstat

    verify_raw(zip_path)
    with tempfile.TemporaryDirectory() as tmp, zipfile.ZipFile(zip_path) as zf:
        zf.extract(config.RAW_SAS_NAME, tmp)
        df, _ = pyreadstat.read_sas7bdat(str(Path(tmp) / config.RAW_SAS_NAME), usecols=config.RAW_COLUMNS)
    for col in ("ORGFLDT", "FILEDATE", "D1FDSPDT"):
        df[col] = pd.to_datetime(df[col])
    return df


# ---------------------------------------------------------------- shared coding
FEE = {"p": "Paid in full", "i": "Installments", "c": "Installments", "w": "Waived", "u": "Not paid"}
FEE_LEVELS = ["Paid in full", "Installments", "Waived", "Not paid"]
RANGE_LEVELS = ["A", "B", "C", "D+"]   # A: $0-50k, B: $50k-100k, C: $100k-500k, D+: above $500k


def value_range(code) -> str | None:
    """Estimated assets or liabilities range at filing (codes valid since December 2007)."""
    if code in ("A", "B", "C"):
        return code
    if isinstance(code, str) and code in tuple("DEFGHIJKLM"):
        return "D+"
    return None


def _generation(casekey: pd.Series) -> pd.Series:
    # CASEKEY ends with GENERATION and SEQUENCE: '00' for an original case, 'r1', 'r2', ... for reopenings
    return casekey.str[-2]


@dataclass
class Step:
    label: str
    n: int


def _apply(df: pd.DataFrame, steps: list[tuple[str, pd.Series]]) -> tuple[pd.DataFrame, list[Step]]:
    keep = pd.Series(True, index=df.index)
    log = [Step("All records in the FY 2025 snapshot", len(df))]
    for label, cond in steps:
        keep &= cond.fillna(False).astype(bool)
        log.append(Step(label, int(keep.sum())))
    return df[keep].copy(), log


# ---------------------------------------------------------------- closed cases
def build_closed(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[Step]]:
    """Consumer chapter 7 and 13 cases of individual debtors closed during FY 2025."""
    fee = raw["ORGFEESTS"].map(FEE)
    assets = raw["EASST"].map(value_range)
    liabilities = raw["ELBLTS"].map(value_range)
    steps = [
        ("Closed during FY 2025 (closing indicator)", raw["SNAPCLOS"].eq(1)),
        ("Individual debtor", raw["DBTRTYP"].eq("i")),
        ("Debts primarily consumer debts", raw["NTRDBT"].eq("c")),
        ("Voluntary petition", raw["CASETYP"].eq("v")),
        ("Filed under chapter 7 or chapter 13", raw["ORGFLCHP"].isin(["7", "13"])),
        ("Original case, not a reopening", _generation(raw["CASEKEY"]).eq("0")),
        ("Decided in this court (no transfer, split or closing in error)",
         raw["D1FDSP"].isin(CODE_TO_OUTCOME.keys())),
        ("Representation at filing recorded", raw["ORGD1FPRSE"].isin(["y", "n"])),
        ("Fee status and estimated assets and liabilities recorded",
         fee.notna() & assets.notna() & liabilities.notna()),
    ]
    sel, log = _apply(raw.assign(_fee=fee, _assets=assets, _liab=liabilities), steps)
    out = pd.DataFrame({
        "district": sel["DISTRICT"],
        "chapter": sel["ORGFLCHP"].astype(int),
        "closing_chapter": pd.to_numeric(sel["CLCHPT"], errors="coerce").astype("Int64"),
        "pro_se": sel["ORGD1FPRSE"].eq("y").astype(int),
        "pro_se_at_close": sel["D1CPRSE"].map({"y": 1, "n": 0}).astype("Int64"),
        "joint": sel["JOINT"].eq("y").astype(int),
        "prior_filing": sel["PRFILE"].str.upper().eq("Y").astype(int),
        "fee": sel["_fee"],
        "assets": sel["_assets"],
        "liabilities": sel["_liab"],
        "disposition": sel["D1FDSP"],
        "filed_year": sel["ORGFLDT"].dt.year.astype(int),
        "days": (sel["D1FDSPDT"] - sel["ORGFLDT"]).dt.days.astype(int),
        # schedule amounts (whole dollars); missing where the debtor filed no schedules
        "real_property": sel["REALPROP"].round(0),
        "total_liabilities": sel["TOTLBLTS"].round(0),
        "monthly_income": sel["CNTMNTHI"].round(0),
    }).reset_index(drop=True)
    return out, log


# ---------------------------------------------------------------- filing cohort
def build_cohort(raw: pd.DataFrame) -> tuple[pd.DataFrame, list[Step]]:
    """New consumer chapter 7 and 13 petitions filed 1 October 2024 to 31 January 2025."""
    filed = raw["FILEDATE"]
    steps = [
        ("Filed during FY 2025 (filing indicator)", raw["SNAPFILE"].eq(1)),
        ("Individual debtor", raw["DBTRTYP"].eq("i")),
        ("Debts primarily consumer debts", raw["NTRDBT"].eq("c")),
        ("Voluntary petition", raw["CASETYP"].eq("v")),
        ("Filed under chapter 7 or chapter 13", raw["ORGFLCHP"].isin(["7", "13"])),
        ("New petition (not reopened, transferred in or split)",
         _generation(raw["CASEKEY"]).eq("0") & ~raw["ORIGIN"].isin(["t", "s", "i"])),
        (f"Filed {config.COHORT_FROM} to {config.COHORT_TO}",
         filed.between(pd.Timestamp(config.COHORT_FROM), pd.Timestamp(config.COHORT_TO))),
        ("Representation at filing recorded", raw["ORGD1FPRSE"].isin(["y", "n"])),
        ("Not moved out of the court (transfer, split or closing in error)",
         ~raw["D1FDSP"].isin(NOT_DECIDED_HERE.keys())),
    ]
    sel, log = _apply(raw, steps)
    closed = sel["D1FDSP"].isin(CODE_TO_OUTCOME.keys())
    out = pd.DataFrame({
        "district": sel["DISTRICT"],
        "chapter": sel["ORGFLCHP"].astype(int),
        "pro_se": sel["ORGD1FPRSE"].eq("y").astype(int),
        "disposition": sel["D1FDSP"].where(closed),
        "days": (sel["D1FDSPDT"] - sel["FILEDATE"]).dt.days.where(closed).astype("Int64"),
    }).reset_index(drop=True)
    return out, log


# ---------------------------------------------------------------- extracts
def write_extract(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # mtime=0 keeps the gzip bytes identical between runs
    import gzip
    with gzip.GzipFile(path, "wb", mtime=0) as gz:
        gz.write(df.to_csv(index=False, lineterminator="\n").encode())


def read_closed(path: Path = config.CLOSED_EXTRACT) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"district": str, "disposition": str, "fee": str,
                                  "assets": str, "liabilities": str},
                     keep_default_na=False, na_values=[""])
    for col in ("closing_chapter", "pro_se_at_close"):
        df[col] = df[col].astype("Int64")
    return df


def read_cohort(path: Path = config.COHORT_EXTRACT) -> pd.DataFrame:
    df = pd.read_csv(path, dtype={"district": str, "disposition": str}, keep_default_na=False, na_values=[""])
    df["days"] = df["days"].astype("Int64")
    return df


def log_frame(log: list[Step]) -> pd.DataFrame:
    return pd.DataFrame({"step": [s.label for s in log], "cases": [s.n for s in log]})


def as_bool(x: pd.Series) -> np.ndarray:
    return x.astype(bool).to_numpy()
