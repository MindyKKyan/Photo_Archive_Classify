"""Shared file-type and folder-name constants."""

from __future__ import annotations

SKIP_NAMES = {".DS_Store"}
STILL_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".bmp", ".heic", ".heif", ".gif"}
HEIC_EXTENSIONS = {".heic", ".heif"}
VIDEO_EXTENSIONS = {".mov", ".mp4", ".m4v"}
SIDECAR_EXTENSIONS = {".aae"}
MEDIA_EXTENSIONS = STILL_EXTENSIONS | VIDEO_EXTENSIONS | SIDECAR_EXTENSIONS

MONTH_NAMES = (
    "1Jan",
    "2Feb",
    "3Mar",
    "4Apr",
    "5May",
    "6Jun",
    "7Jul",
    "8Aug",
    "9Sep",
    "10Oct",
    "11Nov",
    "12Dec",
)

UNDATED_DIR = "_undated"

DEFAULT_CONTENT_LABELS = (
    "food",
    "landscape",
    "city",
    "pet",
    "portrait",
    "document",
    "screenshot",
    "indoor",
    "night",
    "other",
)
