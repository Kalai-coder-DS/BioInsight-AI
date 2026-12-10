"""Tests for config loading and validation."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from bioinsight.config import CONFIG_FILE, ConfigError, ensure_directories, get_settings, parse_settings


@pytest.fixture()
def raw_config() -> dict:
    return yaml.safe_load(CONFIG_FILE.read_text(encoding="utf-8"))


def test_real_config_loads():
    settings = get_settings()
    assert settings.primary_dataset.accession == "GSE19804"
    assert settings.validation_dataset.accession == "GSE10072"
    assert settings.minimum_python == (3, 12)
    assert settings.cv_folds >= 2
    assert 0 < settings.fdr_alpha < 1


def test_paths_resolve_inside_project():
    settings = get_settings()
    root = CONFIG_FILE.parent.resolve()
    for path in settings.paths.values():
        assert root in path.parents


def test_llm_off_by_default():
    assert get_settings().llm_enabled is False


def test_missing_section_raises(raw_config):
    broken = copy.deepcopy(raw_config)
    del broken["datasets"]
    with pytest.raises(ConfigError, match="datasets"):
        parse_settings(broken)


def test_absolute_path_rejected(raw_config, tmp_path):
    broken = copy.deepcopy(raw_config)
    broken["paths"]["models"] = str(tmp_path.resolve())
    with pytest.raises(ConfigError, match="relative"):
        parse_settings(broken)


@pytest.mark.parametrize("alpha", [0, 1, 1.5, -0.1])
def test_invalid_fdr_alpha_rejected(raw_config, alpha):
    broken = copy.deepcopy(raw_config)
    broken["analysis"]["fdr_alpha"] = alpha
    with pytest.raises(ConfigError, match="fdr_alpha"):
        parse_settings(broken)


def test_invalid_python_version_rejected(raw_config):
    broken = copy.deepcopy(raw_config)
    broken["python"]["minimum_version"] = "three"
    with pytest.raises(ConfigError, match="minimum_version"):
        parse_settings(broken)


def test_non_mapping_rejected():
    with pytest.raises(ConfigError):
        parse_settings(["not", "a", "mapping"])  # type: ignore[arg-type]


def test_ensure_directories_creates_missing(raw_config, tmp_path: Path):
    settings = parse_settings(raw_config, root=tmp_path)
    created = ensure_directories(settings)
    assert len(created) == len(settings.paths)
    assert all(p.is_dir() for p in settings.paths.values())
    assert ensure_directories(settings) == []  # second call creates nothing
