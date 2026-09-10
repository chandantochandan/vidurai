"""Install the small personal-machine launcher used by ordinary zsh shells."""
from __future__ import annotations

import os
from pathlib import Path


MARKER = "# Vidurai personal launcher PATH"


def install_user_launcher(python_executable: str, home: Path | None = None) -> dict[str, str]:
    """Create a local launcher and an idempotent zprofile PATH entry.

    The caller supplies the runtime executable, avoiding PATH/PYTHONPATH
    assumptions.  This changes only the user's local ``~/.local/bin`` and
    ``~/.zprofile``; it never changes a project repository.
    """
    home = home or Path.home()
    local_bin = home / ".local" / "bin"
    local_bin.mkdir(parents=True, exist_ok=True)
    launcher = local_bin / "vidurai"
    launcher.write_text(f'#!/bin/zsh\nexec "{python_executable}" -m vidurai.cli "$@"\n', encoding="utf-8")
    os.chmod(launcher, 0o755)
    zprofile = home / ".zprofile"
    existing = zprofile.read_text(encoding="utf-8") if zprofile.exists() else ""
    entry = f"{MARKER}\nexport PATH=\"$HOME/.local/bin:$PATH\"\n"
    if MARKER not in existing:
        separator = "" if not existing or existing.endswith("\n") else "\n"
        zprofile.write_text(existing + separator + entry, encoding="utf-8")
    return {"launcher": str(launcher), "profile": str(zprofile), "python": python_executable}
