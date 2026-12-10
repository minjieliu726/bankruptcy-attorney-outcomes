"""Download the FJC FY 2025 bankruptcy file and codebook into data/raw/ and verify them."""
from __future__ import annotations

import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bkoutcomes import config as C  # noqa: E402
from bkoutcomes.data import expected_checksums, sha256  # noqa: E402


def main() -> None:
    C.RAW.mkdir(parents=True, exist_ok=True)
    want = expected_checksums()
    for name, url in ((C.RAW_ZIP_NAME, C.RAW_ZIP_URL), (C.CODEBOOK_NAME, C.CODEBOOK_URL)):
        dest = C.RAW / name
        if not dest.exists():
            print(f"downloading {url}")
            urllib.request.urlretrieve(url, dest)
        got = sha256(dest)
        status = "ok" if got == want[name] else f"MISMATCH (expected {want[name]})"
        print(f"{name}: {dest.stat().st_size / 1e6:.1f} MB, sha256 {got} {status}")
        if got != want[name]:
            print("The FJC may have revised the file; see data/README.md.")


if __name__ == "__main__":
    main()
