r"""Verify the BioInsight AI environment.

Usage (from the project folder, with the virtual environment active):
    python scripts/check_environment.py

Exit code 0 = ready, 1 = something needs fixing (the message says what).
"""

from __future__ import annotations

import sys

try:
    from bioinsight.config import ConfigError, ensure_directories, get_settings
    from bioinsight.environment import check_packages, python_ok, python_version
except ModuleNotFoundError as exc:  # package not installed in this venv
    print(f"[FAIL] Could not import the bioinsight package ({exc}).")
    print("       Activate the virtual environment and run: pip install -e .")
    sys.exit(1)


def main() -> int:
    problems = 0
    try:
        settings = get_settings()
    except ConfigError as exc:
        print(f"[FAIL] config.yaml: {exc}")
        return 1
    print(f"[ OK ] config.yaml loaded ({settings.name} {settings.version})")

    need = ".".join(map(str, settings.minimum_python))
    if python_ok(settings.minimum_python):
        print(f"[ OK ] Python {python_version()} (minimum {need})")
    else:
        print(f"[FAIL] Python {python_version()} is below {need}. Recreate the venv with Python {need}+.")
        problems += 1

    for status in check_packages():
        if status.ok:
            print(f"[ OK ] {status.name}=={status.installed}")
        else:
            found = status.installed or "not installed"
            print(f"[FAIL] {status.name}: need {status.required}, found {found}")
            problems += 1

    created = ensure_directories(settings)
    for path in created:
        print(f"[INFO] Created folder {path}")
    for key, path in settings.paths.items():
        probe = path / ".write_test"
        try:
            probe.write_text("ok", encoding="utf-8")
            probe.unlink()
            print(f"[ OK ] {key} folder is writable: {path}")
        except OSError as exc:
            print(f"[FAIL] Cannot write to {path}: {exc}")
            problems += 1

    if problems:
        print(f"\n{problems} problem(s) found. Fix them and run this script again.")
        return 1
    print("\nEnvironment ready. Start the app with: streamlit run app.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
