"""One shared logging setup: messages go to the console and to logs/bioinsight.log."""

from __future__ import annotations

import logging
from pathlib import Path

_FORMAT = "%(asctime)s | %(levelname)-7s | %(name)s | %(message)s"


def get_logger(name: str, log_dir: Path | None = None) -> logging.Logger:
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(_FORMAT))
    logger.addHandler(console)
    if log_dir is not None:
        log_dir.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_dir / "bioinsight.log", encoding="utf-8")
        file_handler.setFormatter(logging.Formatter(_FORMAT))
        logger.addHandler(file_handler)
    logger.propagate = False
    return logger


def run_logged(name: str, main, log_dir: Path | None = None) -> int:
    """Run a script's main(), recording start, result, duration and any crash in logs/bioinsight.log.

    The script's own printed output is unchanged; the log is a permanent record for troubleshooting.
    """
    import time
    if log_dir is None:
        try:
            from bioinsight.config import get_settings
            log_dir = get_settings().paths["logs"]
        except Exception:          # config problems are reported by the script itself
            log_dir = None
    logger = get_logger(f"bioinsight.{name}", log_dir)
    for h in logger.handlers:      # keep the console clean: scripts print their own summary
        if isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler):
            h.setLevel(logging.WARNING)
    start = time.perf_counter()
    logger.info("start")
    try:
        code = main()
    except Exception:
        logger.exception("crashed after %.1f s", time.perf_counter() - start)
        raise
    level = logging.INFO if code == 0 else logging.WARNING
    logger.log(level, "finished with exit code %s in %.1f s", code, time.perf_counter() - start)
    return code
