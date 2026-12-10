"""Load project settings from config.yaml and resolve folder paths.

Every other module gets paths and settings from here, so nothing is hard-coded
twice and the project behaves the same on Windows, macOS and Linux.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]
CONFIG_FILE: Path = PROJECT_ROOT / "config.yaml"

REQUIRED_PATH_KEYS = ("raw_data", "processed_data", "models", "results", "logs")
COLLAPSE_METHODS = ("max_mean", "mean")


class ConfigError(ValueError):
    """Raised when config.yaml is missing or malformed."""


@dataclass(frozen=True)
class LabelRules:
    """Regular expressions that turn GEO sample text into Tumour/Normal labels."""

    normal_pattern: str
    tumour_pattern: str
    patient_id_pattern: str


@dataclass(frozen=True)
class DatasetInfo:
    accession: str
    platform: str
    description: str
    series_matrix_url: str
    annotation_urls: tuple[str, ...]
    labels: LabelRules


@dataclass(frozen=True)
class PreprocessingSettings:
    max_missing_fraction: float
    collapse_method: str
    drop_control_probes: bool


@dataclass(frozen=True)
class DownloadSettings:
    timeout_seconds: int
    retries: int


@dataclass(frozen=True)
class Settings:
    name: str
    version: str
    random_seed: int
    minimum_python: tuple[int, int]
    paths: dict[str, Path]
    primary_dataset: DatasetInfo
    validation_dataset: DatasetInfo
    preprocessing: PreprocessingSettings
    download: DownloadSettings
    fdr_alpha: float
    min_abs_log2_fold_change: float
    cv_folds: int
    llm_enabled: bool
    llm_api_key_env_var: str
    raw: dict[str, Any]


def _require(mapping: dict[str, Any], key: str, where: str) -> Any:
    if not isinstance(mapping, dict) or key not in mapping:
        raise ConfigError(f"config.yaml is missing '{key}' in section '{where}'.")
    return mapping[key]


def _label_rules(section: dict[str, Any], where: str) -> LabelRules:
    rules = LabelRules(
        normal_pattern=str(_require(section, "normal_pattern", where)),
        tumour_pattern=str(_require(section, "tumour_pattern", where)),
        patient_id_pattern=str(_require(section, "patient_id_pattern", where)),
    )
    for name in ("normal_pattern", "tumour_pattern", "patient_id_pattern"):
        try:
            re.compile(getattr(rules, name))
        except re.error as exc:
            raise ConfigError(f"{where}.{name} is not a valid regular expression: {exc}") from exc
    return rules


def _dataset(section: dict[str, Any], where: str) -> DatasetInfo:
    urls = _require(section, "annotation_urls", where)
    if not isinstance(urls, list) or not urls:
        raise ConfigError(f"{where}.annotation_urls must be a non-empty list of URLs.")
    return DatasetInfo(
        accession=str(_require(section, "accession", where)),
        platform=str(_require(section, "platform", where)),
        description=str(_require(section, "description", where)),
        series_matrix_url=str(_require(section, "series_matrix_url", where)),
        annotation_urls=tuple(str(u) for u in urls),
        labels=_label_rules(_require(section, "labels", where), f"{where}.labels"),
    )


def parse_settings(data: dict[str, Any], root: Path = PROJECT_ROOT) -> Settings:
    """Validate a config dictionary and turn it into a Settings object."""
    if not isinstance(data, dict):
        raise ConfigError("config.yaml must contain a mapping at the top level.")

    project = _require(data, "project", "top level")
    paths_section = _require(data, "paths", "top level")
    datasets = _require(data, "datasets", "top level")
    analysis = _require(data, "analysis", "top level")
    llm = data.get("llm", {}) or {}

    paths: dict[str, Path] = {}
    for key in REQUIRED_PATH_KEYS:
        rel = Path(str(_require(paths_section, key, "paths")))
        if rel.is_absolute():
            raise ConfigError(f"paths.{key} must be relative to the project root, got '{rel}'.")
        paths[key] = (root / rel).resolve()

    min_py = str(_require(_require(data, "python", "top level"), "minimum_version", "python"))
    try:
        major, minor = (int(p) for p in min_py.split(".")[:2])
    except ValueError as exc:
        raise ConfigError(f"python.minimum_version must look like '3.12', got '{min_py}'.") from exc

    fdr_alpha = float(_require(analysis, "fdr_alpha", "analysis"))
    if not 0 < fdr_alpha < 1:
        raise ConfigError("analysis.fdr_alpha must be between 0 and 1.")
    cv_folds = int(_require(analysis, "cv_folds", "analysis"))
    if cv_folds < 2:
        raise ConfigError("analysis.cv_folds must be at least 2.")

    prep = _require(data, "preprocessing", "top level")
    max_missing = float(_require(prep, "max_missing_fraction", "preprocessing"))
    if not 0 <= max_missing < 1:
        raise ConfigError("preprocessing.max_missing_fraction must be in [0, 1).")
    collapse = str(_require(prep, "collapse_method", "preprocessing"))
    if collapse not in COLLAPSE_METHODS:
        raise ConfigError(f"preprocessing.collapse_method must be one of {COLLAPSE_METHODS}.")
    dl = _require(data, "download", "top level")

    return Settings(
        name=str(_require(project, "name", "project")),
        version=str(_require(project, "version", "project")),
        random_seed=int(_require(project, "random_seed", "project")),
        minimum_python=(major, minor),
        paths=paths,
        primary_dataset=_dataset(_require(datasets, "primary", "datasets"), "datasets.primary"),
        validation_dataset=_dataset(_require(datasets, "validation", "datasets"), "datasets.validation"),
        preprocessing=PreprocessingSettings(
            max_missing_fraction=max_missing,
            collapse_method=collapse,
            drop_control_probes=bool(_require(prep, "drop_control_probes", "preprocessing")),
        ),
        download=DownloadSettings(
            timeout_seconds=int(_require(dl, "timeout_seconds", "download")),
            retries=max(1, int(_require(dl, "retries", "download"))),
        ),
        fdr_alpha=fdr_alpha,
        min_abs_log2_fold_change=float(_require(analysis, "min_abs_log2_fold_change", "analysis")),
        cv_folds=cv_folds,
        llm_enabled=bool(llm.get("enabled", False)),
        llm_api_key_env_var=str(llm.get("api_key_env_var", "BIOINSIGHT_LLM_API_KEY")),
        raw=data,
    )


CONFIG_ENV_VAR = "BIOINSIGHT_CONFIG"


def get_settings(config_file: Path | None = None) -> Settings:
    """Return validated settings from config.yaml.

    The BIOINSIGHT_CONFIG environment variable can point to another config file;
    tests use this to run pages against small synthetic data in a temporary folder.
    """
    if config_file is None:
        config_file = Path(os.environ.get(CONFIG_ENV_VAR, CONFIG_FILE))
    return _load_settings(Path(config_file).resolve())


@lru_cache(maxsize=4)
def _load_settings(config_file: Path) -> Settings:
    if not config_file.exists():
        raise ConfigError(f"Could not find {config_file}. Run commands from the project folder.")
    with config_file.open("r", encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    return parse_settings(data, root=config_file.parent)


def dataset_by_key(settings: Settings, key: str) -> DatasetInfo:
    """Return the dataset for 'primary' or 'validation'."""
    if key == "primary":
        return settings.primary_dataset
    if key == "validation":
        return settings.validation_dataset
    raise ValueError(f"Unknown dataset key '{key}'. Use 'primary' or 'validation'.")


def ensure_directories(settings: Settings | None = None) -> list[Path]:
    """Create the data, model, result and log folders if they do not exist."""
    settings = settings or get_settings()
    created = []
    for path in settings.paths.values():
        if not path.exists():
            path.mkdir(parents=True, exist_ok=True)
            created.append(path)
    return created
