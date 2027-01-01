"""Flatten AirDrop per-item folders into a target directory."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from .constants import SKIP_NAMES


def is_year_dir(path: Path) -> bool:
    return path.is_dir() and path.name.isdigit() and len(path.name) == 4


def iter_flatten_targets(root: Path) -> list[Path]:
    """Return month-like folders under an explicit library root.

    Year folders such as 2026 contribute their child month folders.
    Top-level folders such as 12Dec are included directly.
    """
    targets: list[Path] = []
    for child in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        if is_year_dir(child):
            targets.extend(sorted(p for p in child.iterdir() if p.is_dir() and not p.name.startswith(".")))
        else:
            targets.append(child)
    return targets


def flatten_folder(folder: Path, dry_run: bool) -> dict[str, int]:
    stats = {
        "moved": 0,
        "skipped_collision": 0,
        "removed_dirs": 0,
        "kept_dirs": 0,
        "errors": 0,
    }
    subdirs = sorted(p for p in folder.iterdir() if p.is_dir() and not p.name.startswith("."))
    if not subdirs:
        return stats

    for subdir in subdirs:
        nested_dirs = [p for p in subdir.iterdir() if p.is_dir()]
        files = [p for p in subdir.iterdir() if p.is_file() and p.name not in SKIP_NAMES]
        hidden = [p for p in subdir.iterdir() if p.is_file() and p.name in SKIP_NAMES]

        if nested_dirs:
            stats["kept_dirs"] += 1
            continue

        remaining = False
        for src in files:
            dest = folder / src.name
            if dest.exists():
                stats["skipped_collision"] += 1
                remaining = True
                continue
            if not dry_run:
                try:
                    shutil.move(str(src), str(dest))
                except OSError as exc:
                    print(f"ERROR moving {src}: {exc}", file=sys.stderr)
                    stats["errors"] += 1
                    remaining = True
                    continue
            stats["moved"] += 1

        if remaining:
            stats["kept_dirs"] += 1
            continue

        if dry_run:
            stats["removed_dirs"] += 1
            continue

        for leftover in hidden:
            leftover.unlink(missing_ok=True)
        try:
            subdir.rmdir()
            stats["removed_dirs"] += 1
        except OSError:
            stats["kept_dirs"] += 1

    return stats


def flatten_library(root: Path, target: Path | None, flatten_all: bool, dry_run: bool) -> dict[str, object]:
    if flatten_all:
        folders = iter_flatten_targets(root)
    elif target is not None:
        folders = [target]
    else:
        folders = [root]

    totals = {"moved": 0, "skipped_collision": 0, "removed_dirs": 0, "kept_dirs": 0, "errors": 0}
    details = []
    for folder in folders:
        stats = flatten_folder(folder, dry_run=dry_run)
        details.append({"folder": str(folder), **stats})
        for key, value in stats.items():
            totals[key] += value
    return {"dry_run": dry_run, "root": str(root), "folders": details, "totals": totals}
