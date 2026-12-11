"""Run the five pipeline scripts from inside the app ("Set up data" button on Home).

The app calls the very same script code you run in the terminal, so results are identical. Output
is captured and shown on the page. A lock file stops two people (for example two visitors of the
online app) from running the pipeline at the same time.
"""

from __future__ import annotations

import contextlib
import gc
import importlib.util
import inspect
import io
import os
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from bioinsight.config import PROJECT_ROOT, Settings
from bioinsight.dashboard import workflow_status

SCRIPTS = {
    "Download the GEO data": "download_data",
    "Clean and check the data": "preprocess",
    "Save the gene-by-gene statistics": "run_statistics",
    "Train and test the models": "train_models",
    "Write the interpretation report": "interpret",
}
LOCK_NAME = ".pipeline.lock"
STALE_AFTER_S = 30 * 60


@dataclass
class StepResult:
    step: str
    ok: bool
    output: str
    seconds: float


class PipelineBusy(RuntimeError):
    """Another run is in progress."""


def _load(script: str):
    path = PROJECT_ROOT / "scripts" / f"{script}.py"
    spec = importlib.util.spec_from_file_location(f"bioinsight_script_{script}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_script(script: str) -> tuple[int, str]:
    """Run scripts/<script>.py main() and return (exit code, printed output)."""
    main = _load(script).main
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            code = main([]) if inspect.signature(main).parameters else main()
        except Exception as exc:          # report, never crash the page
            print(f"[FAIL] {exc.__class__.__name__}: {exc}")
            code = 1
    return int(code or 0), buf.getvalue()


@contextlib.contextmanager
def pipeline_lock(results_dir: Path):
    results_dir.mkdir(parents=True, exist_ok=True)
    lock = results_dir / LOCK_NAME
    if lock.exists() and time.time() - lock.stat().st_mtime > STALE_AFTER_S:
        lock.unlink(missing_ok=True)           # left behind by a crash
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise PipelineBusy("The data are already being prepared. Please wait and reload in a few minutes.") from exc
    os.close(fd)
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def remaining_steps(settings: Settings) -> list[str]:
    return [s.name for s in workflow_status(settings) if not s.done]


def run_remaining(settings: Settings, on_step: Callable[[str], None] | None = None) -> list[StepResult]:
    """Run every step that is not done yet, in order; stop at the first failure."""
    results = []
    with pipeline_lock(settings.paths["results"]):
        for step in remaining_steps(settings):
            if on_step:
                on_step(step)
            t = time.perf_counter()
            code, out = run_script(SCRIPTS[step])
            results.append(StepResult(step, code == 0, out, time.perf_counter() - t))
            gc.collect()                       # release each step's data before the next (small servers)
            if code != 0:
                break
    return results
