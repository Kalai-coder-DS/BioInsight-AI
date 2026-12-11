"""Smoke tests: each page runs without raising, using Streamlit's AppTest."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("page", ["app_pages/home.py", "app_pages/about.py", "app_pages/data_processing.py",
                                  "app_pages/interpretation.py",
                                  "app_pages/glossary.py", "app_pages/report.py"])
def test_page_runs_without_errors(page, monkeypatch):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / page), default_timeout=30).run()
    assert not at.exception, at.exception


def test_home_shows_datasets_and_no_results(monkeypatch):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "app_pages/home.py"), default_timeout=30).run()
    html = " ".join(m.value for m in at.markdown)
    assert "GSE19804" in html and "GSE10072" in html
    assert any("pinned packages match" in s.value for s in at.success)


def test_main_app_runs(monkeypatch):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not at.exception, at.exception
