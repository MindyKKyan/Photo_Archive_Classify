"""File inbox photos into year/month folders by EXIF capture date."""

from __future__ import annotations

import json
import shutil
import sys
from collections import Counter
from pathlib import Path

from .constants import MONTH_NAMES, UNDATED_DIR
from .images import capture_datetime
from .pairs import group_media, iter_media_files


def month_folder_name(month: int) -> str:
    return MONTH_NAMES[month - 1]


def destination_dir(root: Path, taken_at) -> Path:
    if taken_at is None:
        return root / UNDATED_DIR
    return root / f"{taken_at.year:04d}" / month_folder_name(taken_at.month)


def _move_file(src: Path, dest: Path, apply: bool) -> str:
    if dest.exists():
        return "collision"
    if apply:
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.move(str(src), str(dest))
        except OSError as exc:
            print(f"ERROR moving {src}: {exc}", file=sys.stderr)
            return "error"
    return "moved"


def organize_inbox(root: Path, inbox: Path, apply: bool, report_path: Path | None = None) -> dict:
    root = root.expanduser().resolve()
    inbox = inbox.expanduser().resolve()
    if not inbox.is_dir():
        raise FileNotFoundError(f"Inbox folder not found: {inbox}")
    root.mkdir(parents=True, exist_ok=True)

    groups = group_media(iter_media_files(inbox))
    moved = []
    collisions = []
    errors = []
    undated = []
    unpaired = []
    month_counts: Counter[str] = Counter()

    for group in groups:
        still = group.primary_still
        taken_at = capture_datetime(still) if still else None
        dest_dir = destination_dir(root, taken_at)
        month_key = str(dest_dir.relative_to(root))
        if taken_at is None:
            undated.append(
                {
                    "group": group.key,
                    "files": [str(path) for path in group.files],
                    "reason": "no EXIF capture date",
                }
            )
        if group.unpaired:
            unpaired.append(
                {
                    "group": group.key,
                    "stills": [path.name for path in group.stills],
                    "videos": [path.name for path in group.videos],
                }
            )

        for src in group.files:
            dest = dest_dir / src.name
            status = _move_file(src, dest, apply=apply)
            record = {"source": str(src), "destination": str(dest), "status": status, "capture_date": taken_at.isoformat() if taken_at else None}
            if status == "moved":
                moved.append(record)
                month_counts[month_key] += 1
            elif status == "collision":
                collisions.append(record)
            else:
                errors.append(record)

    report = {
        "apply": apply,
        "root": str(root),
        "inbox": str(inbox),
        "moved": moved,
        "collisions": collisions,
        "errors": errors,
        "undated": undated,
        "unpaired_live_photos": unpaired,
        "counts_by_month": dict(sorted(month_counts.items())),
        "totals": {
            "groups": len(groups),
            "moved": len(moved),
            "collisions": len(collisions),
            "errors": len(errors),
            "undated_groups": len(undated),
            "unpaired_groups": len(unpaired),
        },
    }

    if report_path is None and apply:
        report_path = root / "import-report.json"
    if report_path is not None:
        report_path = Path(report_path).expanduser().resolve()
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        report["report_path"] = str(report_path)
    return report
