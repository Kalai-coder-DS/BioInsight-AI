r"""Download the GEO series matrix and platform annotation for each dataset.

Usage (project folder, venv active):
    python scripts/download_data.py              # both datasets
    python scripts/download_data.py --dataset primary
    python scripts/download_data.py --force      # re-download even if files exist

Files go to data/raw/ and are listed with SHA-256 checksums in data/raw/manifest.json.
"""

from __future__ import annotations

import argparse
import sys

from bioinsight.config import dataset_by_key, ensure_directories, get_settings
from bioinsight.data.download import DownloadError, fetch, fetch_first_available
from bioinsight.logging_utils import run_logged


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dataset", choices=["primary", "validation", "all"], default="all")
    parser.add_argument("--force", action="store_true", help="download again even if a verified copy exists")
    args = parser.parse_args(argv)

    settings = get_settings()
    ensure_directories(settings)
    raw_dir = settings.paths["raw_data"]
    keys = ["primary", "validation"] if args.dataset == "all" else [args.dataset]
    opts = {"force": args.force, "timeout": settings.download.timeout_seconds,
            "retries": settings.download.retries}

    failures = 0
    for key in keys:
        ds = dataset_by_key(settings, key)
        print(f"\n== {ds.accession} ({key}) ==")
        try:
            rec = fetch(ds.series_matrix_url, ds.accession, "series_matrix", raw_dir, **opts)
            print(f"[ OK ] series matrix  {rec.path}  {rec.size_bytes / 1e6:.1f} MB  sha256 {rec.sha256[:12]}...")
            rec = fetch_first_available(ds.annotation_urls, ds.platform, "annotation", raw_dir, **opts)
            print(f"[ OK ] annotation     {rec.path}  {rec.size_bytes / 1e6:.1f} MB  from {rec.url}")
        except DownloadError as exc:
            failures += 1
            print(f"[FAIL] {exc}")

    if failures:
        print("\nSome downloads failed. Check your internet connection and run the script again;"
              " finished files are kept and skipped.")
        return 1
    print(f"\nAll files saved in {raw_dir}. Next: python scripts/preprocess.py")
    return 0


if __name__ == "__main__":
    sys.exit(run_logged("download_data", main))
