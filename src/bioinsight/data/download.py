"""Download GEO files once, verify them, and record what was downloaded.

Every downloaded file is listed in data/raw/manifest.json with its source URL, size,
SHA-256 checksum and download time, so the analysis can be reproduced and audited.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

USER_AGENT = "BioInsightAI/0.3 (educational research tool; python-requests)"
CHUNK = 1 << 20  # 1 MB


class DownloadError(RuntimeError):
    """Raised when a file cannot be downloaded after all retries."""


@dataclass
class DownloadRecord:
    accession: str
    kind: str  # "series_matrix" or "annotation"
    url: str
    path: str
    size_bytes: int
    sha256: str
    downloaded_at: str


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(CHUNK), b""):
            digest.update(block)
    return digest.hexdigest()


def filename_for(url: str, accession: str, kind: str) -> str:
    """Pick a stable local file name. Query-string URLs (GEO acc.cgi) get a descriptive name."""
    name = Path(urlparse(url).path).name
    if kind == "annotation" and (not name or name.endswith(".cgi")):
        return f"{accession}_platform_table.txt"
    return name


def _looks_like_html(path: Path) -> bool:
    with path.open("rb") as fh:
        head = fh.read(512).lstrip().lower()
    return head.startswith(b"<!doctype html") or head.startswith(b"<html")


def download_file(url: str, dest: Path, *, timeout: int = 120, retries: int = 3,
                  session: requests.Session | None = None) -> Path:
    """Stream a URL to dest via a temporary file; retry with back-off on failure."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    http = session or requests.Session()
    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            with http.get(url, stream=True, timeout=timeout, headers={"User-Agent": USER_AGENT}) as resp:
                resp.raise_for_status()
                with tmp.open("wb") as fh:
                    for chunk in resp.iter_content(chunk_size=CHUNK):
                        if chunk:
                            fh.write(chunk)
            if tmp.stat().st_size == 0:
                raise DownloadError(f"Empty response from {url}")
            if _looks_like_html(tmp):
                raise DownloadError(f"{url} returned a web page instead of a data file "
                                    "(the server may be showing a browser check).")
            tmp.replace(dest)
            return dest
        except (requests.RequestException, DownloadError, OSError) as exc:
            last_error = exc
            tmp.unlink(missing_ok=True)
            if attempt < retries:
                time.sleep(2 ** attempt)
    raise DownloadError(f"Could not download {url} after {retries} attempts: {last_error}")


def load_manifest(raw_dir: Path) -> dict[str, dict]:
    path = raw_dir / "manifest.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_manifest(raw_dir: Path, manifest: dict[str, dict]) -> None:
    path = raw_dir / "manifest.json"
    path.write_text(json.dumps(manifest, indent=2, sort_keys=True), encoding="utf-8")


def fetch(url: str, accession: str, kind: str, raw_dir: Path, *, force: bool = False,
          timeout: int = 120, retries: int = 3, session: requests.Session | None = None) -> DownloadRecord:
    """Download one file unless a verified copy already exists; update the manifest."""
    dest = raw_dir / filename_for(url, accession, kind)
    manifest = load_manifest(raw_dir)
    known = manifest.get(dest.name)
    if dest.exists() and not force and known and known.get("sha256") == sha256_of(dest):
        return DownloadRecord(**known)
    download_file(url, dest, timeout=timeout, retries=retries, session=session)
    record = DownloadRecord(
        accession=accession,
        kind=kind,
        url=url,
        path=dest.name,
        size_bytes=dest.stat().st_size,
        sha256=sha256_of(dest),
        downloaded_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
    manifest[dest.name] = asdict(record)
    save_manifest(raw_dir, manifest)
    return record


def fetch_first_available(urls: tuple[str, ...], accession: str, kind: str, raw_dir: Path,
                          **kwargs) -> DownloadRecord:
    """Try each URL in order and return the first successful download."""
    errors = []
    for url in urls:
        try:
            return fetch(url, accession, kind, raw_dir, **kwargs)
        except DownloadError as exc:
            errors.append(str(exc))
    raise DownloadError("All sources failed:\n  - " + "\n  - ".join(errors))
