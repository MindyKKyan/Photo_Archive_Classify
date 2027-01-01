"""Classify a local library without changing the archive originals."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from .color import color_label, estimate_color
from .constants import DEFAULT_CONTENT_LABELS
from .images import ImageLoadError, load_image
from .pairs import group_media, iter_media_files
from .place import place_file
from .vision import (
    VisionUnavailable,
    classify_content,
    cluster_embeddings,
    count_faces,
    embed_faces,
    face_count_label,
    require_vision,
)


def _safe_label(label: str) -> str:
    cleaned = "".join(ch if ch.isalnum() or ch in {"-", "_"} else "-" for ch in label.strip().lower())
    return cleaned.strip("-") or "unlabeled"


def _iter_groups(root: Path, output: Path):
    root = root.resolve()
    output = output.resolve()
    files = []
    for path in iter_media_files(root):
        try:
            path.resolve().relative_to(output)
            continue
        except ValueError:
            files.append(path)
    return group_media(files)


def classify_library(
    root: Path,
    output: Path,
    mode: str,
    labels: list[str] | None = None,
    report_path: Path | None = None,
) -> dict:
    root = root.expanduser().resolve()
    output = output.expanduser().resolve()
    if mode not in {"color", "content", "faces", "people"}:
        raise ValueError("mode must be color, content, faces, or people")
    if not root.is_dir():
        raise FileNotFoundError(f"Photo folder not found: {root}")
    if mode != "color":
        require_vision(mode)

    output.mkdir(parents=True, exist_ok=True)
    groups = _iter_groups(root, output)
    content_labels = list(labels or DEFAULT_CONTENT_LABELS)

    items = []
    skipped = []
    placements = []
    label_counts: Counter[str] = Counter()

    pending_people: list[dict] = []

    for group in groups:
        still = group.primary_still
        if still is None:
            skipped.append({"group": group.key, "reason": "no still image", "files": [str(path) for path in group.files]})
            continue
        try:
            image = load_image(still)
        except ImageLoadError as exc:
            skipped.append({"group": group.key, "reason": str(exc), "files": [str(still)]})
            continue

        record = {
            "still": str(still),
            "files": [str(path) for path in group.files],
            "mode": mode,
        }
        if mode == "color":
            color = estimate_color(image)
            record["label"] = color_label(color)
            record["color"] = {key: color[key] for key in ("hue", "sat", "val")}
            items.append(record)
        elif mode == "content":
            record["label"] = classify_content(image, content_labels)
            items.append(record)
        elif mode == "faces":
            count = count_faces(image)
            record["face_count"] = count
            record["label"] = face_count_label(count)
            items.append(record)
        else:
            embeddings = embed_faces(image)
            record["face_count"] = len(embeddings)
            record["embeddings"] = embeddings
            pending_people.append(record)

    if mode == "people":
        flat_embeddings = []
        owners = []
        for index, record in enumerate(pending_people):
            if not record["embeddings"]:
                record["labels"] = ["no-face"]
                items.append(record)
                continue
            for embedding in record["embeddings"]:
                flat_embeddings.append(embedding)
                owners.append(index)
        cluster_ids = cluster_embeddings(flat_embeddings) if flat_embeddings else []
        grouped: dict[int, set[int]] = defaultdict(set)
        for owner, cluster_id in zip(owners, cluster_ids):
            grouped[owner].add(cluster_id)
        for index, record in enumerate(pending_people):
            if "labels" in record:
                continue
            record["labels"] = [f"person-{cluster_id + 1:02d}" for cluster_id in sorted(grouped.get(index, []))]
            record.pop("embeddings", None)
            items.append(record)

    for record in items:
        labels_for_item = record.get("labels") or [record["label"]]
        record.pop("embeddings", None)
        for label in labels_for_item:
            folder = output / _safe_label(label)
            label_counts[label] += 1
            for file_name in record["files"]:
                src = Path(file_name)
                dest = folder / src.name
                if dest.exists():
                    relative = src.relative_to(root)
                    dest = folder / "_".join(relative.parts)
                status = place_file(src, dest)
                placements.append({"source": str(src), "destination": str(dest), "label": label, "status": status})

    report = {
        "mode": mode,
        "root": str(root),
        "output": str(output),
        "labels": content_labels if mode == "content" else None,
        "items": [
            {key: value for key, value in item.items() if key != "embeddings"}
            for item in items
        ],
        "placements": placements,
        "skipped": skipped,
        "counts": dict(sorted(label_counts.items())),
        "totals": {
            "groups": len(groups),
            "classified": len(items),
            "skipped": len(skipped),
            "placed": sum(1 for item in placements if item["status"] in {"hardlink", "copy"}),
            "collisions": sum(1 for item in placements if item["status"] == "collision"),
        },
        "model_status": "local",
    }
    destination = report_path or (output / "classification-report.json")
    destination = Path(destination).expanduser().resolve()
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["report_path"] = str(destination)
    return report
