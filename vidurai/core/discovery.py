"""
Utility for discovering bundled executables and tools.
"""

import os
import shutil
from pathlib import Path
from typing import Optional
import logging

logger = logging.getLogger("vidurai.discovery")

def find_codex_executable() -> Optional[Path]:
    """
    Discover the Codex executable.
    
    Tries paths in the following order:
    1. System PATH via shutil.which
    2. MacOS typical application path
    3. Vidurai home bin directory
    4. NPM global bin paths
    """
    # 1. System PATH
    if codex_path := shutil.which("codex"):
        return Path(codex_path)

    # Common fallback paths
    home = Path.home()
    
    fallback_paths = [
        # MacOS typical bundle
        Path("/Applications/ChatGPT.app/Contents/Resources/codex"),
        # Vidurai integration installation
        home / ".vidurai" / "bin" / "codex",
        # Common NPM global path
        home / ".npm-global" / "bin" / "codex",
        home / ".nvm" / "versions" / "node" / "current" / "bin" / "codex",
        # Local relative fallback
        Path.cwd() / "node_modules" / ".bin" / "codex"
    ]

    for path in fallback_paths:
        if path.exists() and os.access(path, os.X_OK):
            logger.info(f"Found bundled codex executable at {path}")
            return path

    return None
