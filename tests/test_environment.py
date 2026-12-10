"""Tests that the installed environment matches requirements.txt."""

from __future__ import annotations

import sys

import pytest

from bioinsight.environment import PackageStatus, check_packages, read_pinned_requirements


def test_python_version_supported():
    assert sys.version_info[:2] >= (3, 12)


def test_requirements_are_all_pinned():
    pins = read_pinned_requirements()
    assert "streamlit" in pins and "scikit-learn" in pins
    assert all(version[0].isdigit() for version in pins.values())


def test_installed_packages_match_pins():
    mismatched = [s for s in check_packages() if not s.ok]
    assert mismatched == [], f"Packages differ from requirements.txt: {mismatched}"


def test_unpinned_line_rejected(tmp_path):
    req = tmp_path / "requirements.txt"
    req.write_text("pandas>=2\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not pinned"):
        read_pinned_requirements(req)


def test_missing_package_reported():
    status = check_packages({"definitely-not-a-real-package-xyz": "1.0"})[0]
    assert status == PackageStatus("definitely-not-a-real-package-xyz", "1.0", None)
    assert status.ok is False


@pytest.mark.parametrize(
    "module",
    ["streamlit", "pandas", "numpy", "scipy", "sklearn", "statsmodels", "matplotlib",
     "seaborn", "plotly", "joblib", "pyarrow", "requests", "yaml"],
)
def test_core_modules_import(module):
    __import__(module)
