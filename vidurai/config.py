import os
from pathlib import Path

def get_vidurai_home() -> Path:
    """
    Canonical data-directory resolver for Vidurai.
    Uses VIDURAI_HOME env var if set, otherwise defaults to ~/.vidurai.
    This guarantees consistency across Python CLI, Daemon, and VS Code Extension.
    """
    return Path(os.getenv("VIDURAI_HOME", os.path.expanduser("~/.vidurai")))

VIDURAI_HOME = get_vidurai_home()
