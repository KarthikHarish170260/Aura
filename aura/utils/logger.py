"""Logging setup for the Aura application.

Provides :func:`setup_logging` which configures rotating file and console
handlers, and :func:`get_logger` as a convenience wrapper.
"""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional

_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

_initialized: bool = False


def setup_logging(
    log_dir: Optional[str] = None,
    level: int = logging.DEBUG,
) -> logging.Logger:
    """Configure root-level logging with rotating file and console handlers.

    Args:
        log_dir: Directory in which log files are created.  Defaults to
            a ``logs`` sub-directory next to the calling script.
        level: Minimum log level for the root logger.

    Returns:
        The configured root :class:`logging.Logger`.
    """
    global _initialized  # noqa: PLW0603

    root_logger = logging.getLogger()

    if _initialized:
        return root_logger

    root_logger.setLevel(level)

    # Resolve log directory.
    if log_dir is None:
        log_path = Path(os.getcwd()) / "logs"
    else:
        log_path = Path(log_dir)
    log_path.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(_LOG_FORMAT, datefmt=_DATE_FORMAT)

    # Rotating file handler — 5 MB per file, 3 backups.
    file_handler = RotatingFileHandler(
        filename=str(log_path / "aura.log"),
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    # Console (stderr) handler.
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    _initialized = True
    root_logger.info("Logging initialised — file: %s", log_path / "aura.log")
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """Return a named child logger.

    If :func:`setup_logging` has not been called yet, it is invoked with
    defaults so callers never get an un-configured logger.

    Args:
        name: Dot-separated logger name (typically ``__name__``).

    Returns:
        A :class:`logging.Logger` instance.
    """
    if not _initialized:
        setup_logging()
    return logging.getLogger(name)
