"""Check that the Python version and installed packages match requirements.txt.

Used by scripts/check_environment.py (terminal) and the Home page (app).
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from bioinsight.config import PROJECT_ROOT

REQUIREMENTS_FILE = PROJECT_ROOT / "requirements.txt"
_PIN = re.compile(r"^\s*([A-Za-z0-9_.\-]+)\s*==\s*([A-Za-z0-9_.\-]+)\s*$")


@dataclass(frozen=True)
class PackageStatus:
    name: str
    required: str
    installed: str | None

    @property
    def ok(self) -> bool:
        return self.installed == self.required


def read_pinned_requirements(path: Path = REQUIREMENTS_FILE) -> dict[str, str]:
    """Return {package: version} for every 'name==version' line."""
    pins: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        match = _PIN.match(line)
        if match is None:
            raise ValueError(f"requirements.txt line is not pinned as name==version: '{line}'")
        pins[match.group(1)] = match.group(2)
    return pins


def check_packages(pins: dict[str, str] | None = None) -> list[PackageStatus]:
    pins = pins if pins is not None else read_pinned_requirements()
    statuses = []
    for name, required in pins.items():
        try:
            installed = metadata.version(name)
        except metadata.PackageNotFoundError:
            installed = None
        statuses.append(PackageStatus(name, required, installed))
    return statuses


def python_ok(minimum: tuple[int, int]) -> bool:
    return sys.version_info[:2] >= minimum


def python_version() -> str:
    return ".".join(str(p) for p in sys.version_info[:3])
