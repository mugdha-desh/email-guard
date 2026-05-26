"""Configures and returns module-level loggers."""

import logging
import os
import sys

_configured = False


def _configure():
    global _configured
    if _configured:
        return
    _configured = True

    from config.settings import Config
    cfg = Config()  # fresh instance to avoid circular import

    level = getattr(logging, cfg.log_level.upper(), logging.INFO)
    fmt = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root = logging.getLogger()
    root.setLevel(level)

    # Console (WARNING+ only to keep stdout clean)
    ch = logging.StreamHandler(sys.stdout)
    ch.setLevel(logging.WARNING)
    ch.setFormatter(fmt)
    root.addHandler(ch)

    # File
    fh = logging.FileHandler(cfg.log_file)
    fh.setLevel(level)
    fh.setFormatter(fmt)
    root.addHandler(fh)


def get_logger(name: str) -> logging.Logger:
    _configure()
    return logging.getLogger(name)
