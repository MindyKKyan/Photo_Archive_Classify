"""Command-line interface for local photo archive and classification."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .classify import classify_library
from .flatten import flatten_library
from .images import heic_support_status
from .organize import organize_inbox
from .vision import VisionUnavailable, vision_packages_status


def _resolve_dir(path: str, must_exist: bool = True) -> Path:
    resolved = Path(path).expanduser().resolve()
    if must_exist and not resolved.is_dir():
        raise FileNotFoundError(f"Folder not found: {resolved}")
    return resolved


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="photo-archive",
        description="File local photos by date and classify them by color, content, or faces.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command")

    flatten = sub.add_parser("flatten", help="Move AirDrop files out of per-item subfolders")
    flatten.add_argument("--root", required=True, help="Photo library root")
    flatten.add_argument("--target", help="One folder to flatten, relative to --root or absolute")
    flatten.add_argument("--all", action="store_true", help="Flatten year/month folders and top-level month folders")
    flatten.add_argument("--dry-run", action="store_true", help="Print the plan without moving files")

    organize = sub.add_parser("organize", help="File an inbox into year/month folders by EXIF capture date")
    organize.add_argument("--root", required=True, help="Photo library root")
    organize.add_argument("--inbox", required=True, help="Folder of new photos to file")
    organize.add_argument("--apply", action="store_true", help="Move files. Without this flag, only the plan is written")
    organize.add_argument("--report", help="Where to write the import report JSON")

    classify = sub.add_parser("classify", help="Classify photos into a separate output folder")
    classify.add_argument("--root", required=True, help="Photo library root")
    classify.add_argument("--by", required=True, choices=("color", "content", "faces", "people"), help="Classification mode")
    classify.add_argument("--output", required=True, help="Folder for classification results")
    classify.add_argument("--labels", help="Comma-separated content labels")
    classify.add_argument("--report", help="Where to write the classification report JSON")

    sub.add_parser("doctor", help="Show HEIC and local vision support")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 1

    try:
        if args.command == "flatten":
            root = _resolve_dir(args.root)
            target = None
            if args.target:
                candidate = Path(args.target).expanduser()
                target = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()
                if not target.is_dir():
                    raise FileNotFoundError(f"Folder not found: {target}")
            report = flatten_library(root, target, flatten_all=args.all, dry_run=args.dry_run)
            print(json.dumps(report, indent=2))
            totals = report["totals"]
            return 1 if totals["errors"] or totals["skipped_collision"] else 0

        if args.command == "organize":
            root = Path(args.root).expanduser().resolve()
            inbox = _resolve_dir(args.inbox)
            report_path = Path(args.report).expanduser() if args.report else None
            if not args.apply and report_path is None:
                report_path = Path.cwd() / "import-report.json"
            report = organize_inbox(root, inbox, apply=args.apply, report_path=report_path)
            print(json.dumps({"totals": report["totals"], "counts_by_month": report["counts_by_month"], "report_path": report.get("report_path")}, indent=2))
            return 1 if report["totals"]["errors"] or report["totals"]["collisions"] else 0

        if args.command == "classify":
            root = _resolve_dir(args.root)
            output = Path(args.output).expanduser().resolve()
            labels = [item.strip() for item in args.labels.split(",") if item.strip()] if args.labels else None
            report_path = Path(args.report).expanduser() if args.report else None
            report = classify_library(root, output, mode=args.by, labels=labels, report_path=report_path)
            print(json.dumps({"totals": report["totals"], "counts": report["counts"], "report_path": report.get("report_path")}, indent=2))
            return 1 if report["totals"]["collisions"] else 0

        if args.command == "doctor":
            print(json.dumps({"heic": heic_support_status(), "vision": vision_packages_status()}, indent=2))
            return 0

        parser.print_help()
        return 1
    except VisionUnavailable as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
