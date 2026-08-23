"""Shared Vidurai configuration values and configuration submodules."""

import os
from pathlib import Path


def get_vidurai_home() -> Path:
    """Return the canonical Vidurai data directory."""
    return Path(os.getenv("VIDURAI_HOME", os.path.expanduser("~/.vidurai")))


VIDURAI_HOME = get_vidurai_home()
