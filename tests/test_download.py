"""Tests for the downloader, using a fake HTTP session (no network needed)."""

from __future__ import annotations

import pytest
import requests

from bioinsight.data import download as dl
from bioinsight.data.download import DownloadError, fetch, fetch_first_available, load_manifest


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200):
        self.body, self.status_code = body, status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")

    def iter_content(self, chunk_size):
        yield self.body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeSession:
    def __init__(self, responses):
        self.responses, self.calls = dict(responses), []

    def get(self, url, **kwargs):
        self.calls.append(url)
        result = self.responses[url]
        if isinstance(result, Exception):
            raise result
        return result


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(dl.time, "sleep", lambda s: None)


def test_download_records_checksum_and_skips_second_time(tmp_path):
    url = "https://example.invalid/GSE1_series_matrix.txt.gz"
    session = FakeSession({url: FakeResponse(b"SYNTHETIC bytes")})
    rec = fetch(url, "GSE1", "series_matrix", tmp_path, session=session, retries=1)
    assert rec.size_bytes == 15 and len(rec.sha256) == 64
    assert load_manifest(tmp_path)["GSE1_series_matrix.txt.gz"]["sha256"] == rec.sha256
    fetch(url, "GSE1", "series_matrix", tmp_path, session=session, retries=1)
    assert len(session.calls) == 1  # verified copy reused


def test_html_page_rejected(tmp_path):
    url = "https://example.invalid/x.gz"
    session = FakeSession({url: FakeResponse(b"<!DOCTYPE html><html>browser check</html>")})
    with pytest.raises(DownloadError, match="web page"):
        fetch(url, "GSE1", "series_matrix", tmp_path, session=session, retries=2)
    assert not (tmp_path / "x.gz").exists() and not (tmp_path / "x.gz.part").exists()


def test_http_error_retried_then_fails(tmp_path):
    url = "https://example.invalid/x.gz"
    session = FakeSession({url: FakeResponse(b"", status=503)})
    with pytest.raises(DownloadError, match="after 3 attempts"):
        fetch(url, "GSE1", "series_matrix", tmp_path, session=session, retries=3)
    assert len(session.calls) == 3


def test_falls_back_to_second_source(tmp_path):
    first, second = "https://example.invalid/GPL1.annot.gz", "https://example.invalid/acc.cgi?acc=GPL1"
    session = FakeSession({first: requests.ConnectionError("down"), second: FakeResponse(b"ID\tGene Symbol\n")})
    rec = fetch_first_available((first, second), "GPL1", "annotation", tmp_path, session=session, retries=1)
    assert rec.url == second and rec.path == "GPL1_platform_table.txt"
