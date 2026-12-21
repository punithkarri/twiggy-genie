"""Download and extract the official twiggy_genie_v1 dataset from CloudFront."""

from __future__ import annotations

import urllib.request
import zipfile
from pathlib import Path

DATASET_URL = "https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797832421911-twiggy_genie_v1.zip"
ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
ZIP_PATH = DATA_DIR / "twiggy_genie_v1.zip"
EXTRACT_DIR = DATA_DIR / "twiggy_genie_v1"


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    target_check = EXTRACT_DIR / "twiggy_genie_v1" / "restaurants.json"
    if target_check.exists():
        print(f"Dataset already present at {target_check}")
        return
    print(f"Downloading official dataset from {DATASET_URL} ...")
    urllib.request.urlretrieve(DATASET_URL, ZIP_PATH)
    with zipfile.ZipFile(ZIP_PATH, "r") as zf:
        zf.extractall(EXTRACT_DIR)
    print(f"Extracted cleanly to {EXTRACT_DIR}")


if __name__ == "__main__":
    main()
