"""Local image loading and EXIF capture-date reading."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from .constants import HEIC_EXTENSIONS, STILL_EXTENSIONS

_HEIF_READY = False
_HEIF_ERROR = ""


def register_heif() -> None:
    global _HEIF_READY, _HEIF_ERROR
    if _HEIF_READY or _HEIF_ERROR:
        return
    try:
        from pillow_heif import register_heif_opener

        register_heif_opener()
        _HEIF_READY = True
    except Exception as exc:  # pragma: no cover - depends on optional install
        _HEIF_ERROR = str(exc)


def heic_support_status() -> dict[str, str | bool]:
    register_heif()
    qlmanage = shutil.which("qlmanage") if sys.platform == "darwin" else None
    return {
        "pillow_heif": _HEIF_READY,
        "qlmanage": bool(qlmanage),
        "available": bool(_HEIF_READY or qlmanage),
        "detail": "pillow-heif" if _HEIF_READY else ("macOS qlmanage" if qlmanage else (_HEIF_ERROR or "no HEIC decoder")),
    }


class ImageLoadError(RuntimeError):
    pass


def _parse_exif_datetime(raw: object) -> datetime | None:
    if not raw:
        return None
    text = str(raw).strip()
    for fmt in ("%Y:%m:%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y:%m:%d"):
        try:
            return datetime.strptime(text[:19], fmt)
        except ValueError:
            continue
    return None


def exif_datetime(image: Image.Image) -> datetime | None:
    try:
        exif = image.getexif()
    except Exception:
        return None
    if not exif:
        return None
    for tag in (36867, 36868, 306):  # DateTimeOriginal, DateTimeDigitized, DateTime
        parsed = _parse_exif_datetime(exif.get(tag))
        if parsed:
            return parsed
    return None


def _open_heic_with_qlmanage(path: Path) -> Image.Image:
    qlmanage = shutil.which("qlmanage")
    if not qlmanage:
        raise ImageLoadError("qlmanage is not available")
    with tempfile.TemporaryDirectory(prefix="pac-heic-") as tmp:
        result = subprocess.run(
            [qlmanage, "-t", "-s", "4096", "-o", tmp, str(path)],
            check=False,
            capture_output=True,
            text=True,
        )
        produced = list(Path(tmp).glob("*"))
        if result.returncode != 0 or not produced:
            detail = (result.stderr or result.stdout or "qlmanage produced no preview").strip()
            raise ImageLoadError(f"qlmanage could not decode {path.name}: {detail}")
        image = Image.open(produced[0])
        image.load()
        return image.copy()


def load_image(path: str | Path) -> Image.Image:
    photo = Path(path)
    register_heif()
    suffix = photo.suffix.lower()
    try:
        if suffix in HEIC_EXTENSIONS and not _HEIF_READY:
            image = _open_heic_with_qlmanage(photo)
        else:
            image = Image.open(photo)
            image.load()
    except (UnidentifiedImageError, OSError, ImageLoadError) as exc:
        if suffix in HEIC_EXTENSIONS:
            try:
                image = _open_heic_with_qlmanage(photo)
            except ImageLoadError as fallback_exc:
                raise ImageLoadError(str(fallback_exc)) from exc
        else:
            raise ImageLoadError(f"Could not decode {photo.name}: {exc}") from exc
    return ImageOps.exif_transpose(image)


def capture_datetime(path: str | Path) -> datetime | None:
    """Return EXIF capture time. File modification time is never used."""
    photo = Path(path)
    if photo.suffix.lower() not in STILL_EXTENSIONS:
        return None
    register_heif()
    try:
        if photo.suffix.lower() in HEIC_EXTENSIONS and not _HEIF_READY:
            # Quick Look previews usually drop EXIF, so an undecoded HEIC has no capture date here.
            return None
        with Image.open(photo) as image:
            return exif_datetime(image)
    except Exception:
        return None
