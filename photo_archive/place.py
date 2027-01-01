"""Place classification results without moving archive originals."""

from __future__ import annotations

import os
import shutil
from pathlib import Path


def place_file(src: Path, dest: Path) -> str:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        return "collision"
    try:
        os.link(src, dest)
        return "hardlink"
    except OSError:
        shutil.copy2(src, dest)
        return "copy"
