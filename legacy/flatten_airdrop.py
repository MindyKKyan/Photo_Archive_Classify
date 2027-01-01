#!/usr/bin/env python3
"""Flatten iPhone AirDrop photo folders into the month directory.

AirDrop from iPhone to Mac often wraps each photo in its own folder, e.g.
    2026/1Jan/IMG_4696/IMG_4696.HEIC
    2026/1Jan/IMG_4696/IMG_4696.MOV

This script moves those files up one level and removes the empty folders.

Usage:
    python3 flatten_airdrop.py --dry-run 2026/1Jan
    python3 flatten_airdrop.py 2026/1Jan
    python3 flatten_airdrop.py --all
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


SKIP_NAMES = {".DS_Store"}
PHOTOS_ROOT = Path(__file__).resolve().parent


def is_month_dir(path: Path) -> bool:
    """True for folders like 2026/1Jan that sit under a year directory."""
    return path.is_dir() and path.parent.name.isdigit() and path.name != path.parent.name


def iter_month_dirs(root: Path) -> list[Path]:
    months: list[Path] = []
    for year in sorted(p for p in root.iterdir() if p.is_dir() and p.name.isdigit()):
        for month in sorted(p for p in year.iterdir() if p.is_dir()):
            months.append(month)
    return months


def flatten_month(month_dir: Path, dry_run: bool) -> dict[str, int]:
    stats = {
        "moved": 0,
        "skipped_collision": 0,
        "removed_dirs": 0,
        "kept_dirs": 0,
        "errors": 0,
    }

    subdirs = sorted(p for p in month_dir.iterdir() if p.is_dir())
    if not subdirs:
        print(f"{month_dir}: no subfolders to flatten")
        return stats

    print(f"{month_dir}: {len(subdirs)} subfolder(s)")

    for subdir in subdirs:
        nested_dirs = [p for p in subdir.iterdir() if p.is_dir()]
        files = [p for p in subdir.iterdir() if p.is_file() and p.name not in SKIP_NAMES]
        hidden = [p for p in subdir.iterdir() if p.is_file() and p.name in SKIP_NAMES]

        if nested_dirs:
            print(f"  KEEP {subdir.name}/  (contains nested folders: {[p.name for p in nested_dirs]})")
            stats["kept_dirs"] += 1
            continue

        remaining = False
        for src in files:
            dest = month_dir / src.name
            if dest.exists():
                print(f"  SKIP collision: {src.relative_to(month_dir)} -> {dest.name}")
                stats["skipped_collision"] += 1
                remaining = True
                continue

            print(f"  {'DRY ' if dry_run else ''}MOVE {src.relative_to(month_dir)} -> {dest.name}")
            if not dry_run:
                try:
                    shutil.move(str(src), str(dest))
                except OSError as exc:
                    print(f"  ERROR moving {src}: {exc}", file=sys.stderr)
                    stats["errors"] += 1
                    remaining = True
                    continue
            stats["moved"] += 1

        if remaining:
            stats["kept_dirs"] += 1
            continue

        if dry_run:
            print(f"  DRY RMDIR {subdir.name}/")
            stats["removed_dirs"] += 1
            continue

        for leftover in hidden:
            leftover.unlink(missing_ok=True)
        try:
            subdir.rmdir()
            stats["removed_dirs"] += 1
        except OSError as exc:
            print(f"  KEEP {subdir.name}/  (not empty after move: {exc})")
            stats["kept_dirs"] += 1

    return stats


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Move AirDrop photo files out of per-item subfolders into the month folder."
    )
    parser.add_argument(
        "target",
        nargs="?",
        help="Month folder to flatten, e.g. 2026/1Jan. Omit when using --all.",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Flatten every year/month folder under this photos directory.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print planned moves without changing any files.",
    )
    return parser.parse_args()


def resolve_targets(args: argparse.Namespace) -> list[Path]:
    if args.all:
        return iter_month_dirs(PHOTOS_ROOT)
    if not args.target:
        raise SystemExit("Provide a month folder, or pass --all. Example: python3 flatten_airdrop.py 2026/1Jan")

    target = Path(args.target)
    if not target.is_absolute():
        candidate = (Path.cwd() / target).resolve()
        if not candidate.exists():
            candidate = (PHOTOS_ROOT / target).resolve()
        target = candidate
    else:
        target = target.resolve()

    if not target.is_dir():
        raise SystemExit(f"Not a directory: {target}")
    return [target]


def main() -> int:
    args = parse_args()
    targets = resolve_targets(args)
    totals = {"moved": 0, "skipped_collision": 0, "removed_dirs": 0, "kept_dirs": 0, "errors": 0}

    if args.dry_run:
        print("Dry run: no files will be moved.\n")

    for month_dir in targets:
        stats = flatten_month(month_dir, dry_run=args.dry_run)
        for key, value in stats.items():
            totals[key] += value

    print(
        "\nSummary: "
        f"moved={totals['moved']} "
        f"removed_dirs={totals['removed_dirs']} "
        f"skipped_collision={totals['skipped_collision']} "
        f"kept_dirs={totals['kept_dirs']} "
        f"errors={totals['errors']}"
    )
    return 1 if totals["errors"] or totals["skipped_collision"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
