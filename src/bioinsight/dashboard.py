"""Workflow status for the Home dashboard: which steps are done, and the command for the next one.

Pure file checks, no Streamlit, so it is easy to test.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from bioinsight.config import Settings

PY = r".\.venv\Scripts\python.exe"


@dataclass(frozen=True)
class Step:
    name: str
    done: bool
    command: str
    page: str | None      # app page that shows this step's results


def _downloaded(settings: Settings) -> bool:
    path = settings.paths["raw_data"] / "manifest.json"
    if not path.exists():
        return False
    try:
        names = " ".join(json.loads(path.read_text(encoding="utf-8")))
    except (ValueError, OSError):
        return False
    return all(ds.accession in names for ds in (settings.primary_dataset, settings.validation_dataset))


def workflow_status(settings: Settings) -> list[Step]:
    proc, res = settings.paths["processed_data"], settings.paths["results"]
    accs = (settings.primary_dataset.accession, settings.validation_dataset.accession)
    processed = all((proc / f"{a}_expression_genes.parquet").exists() and (proc / f"{a}_samples.parquet").exists()
                    for a in accs)
    return [
        Step("Download the GEO data", _downloaded(settings) or processed, rf"{PY} scripts\download_data.py", None),
        Step("Clean and check the data", processed, rf"{PY} scripts\preprocess.py", "app_pages/data_processing.py"),
        Step("Save the gene-by-gene statistics",
             all((res / f"{a}_differential_expression.parquet").exists() for a in accs),
             rf"{PY} scripts\run_statistics.py", "app_pages/statistics.py"),
        Step("Train and test the models", (res / "ml_summary.json").exists(),
             rf"{PY} scripts\train_models.py", "app_pages/machine_learning.py"),
        Step("Write the interpretation report", (res / "interpretation.md").exists(),
             rf"{PY} scripts\interpret.py", "app_pages/interpretation.py"),
    ]


def next_step(steps: list[Step]) -> Step | None:
    return next((s for s in steps if not s.done), None)
