"""Generated test photos. No personal library is used."""

from __future__ import annotations

from pathlib import Path

from PIL import Image


def write_jpeg(path: Path, color: tuple[int, int, int], taken_at: str | None = None, size: tuple[int, int] = (48, 48)) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    image = Image.new("RGB", size, color)
    if taken_at:
        exif = Image.Exif()
        exif[36867] = taken_at
        image.save(path, format="JPEG", exif=exif)
    else:
        image.save(path, format="JPEG")
    return path


def write_bytes(path: Path, payload: bytes = b"sidecar") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    return path
