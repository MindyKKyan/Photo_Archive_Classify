"""Group Live Photo stills, videos, and sidecar files."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from .constants import MEDIA_EXTENSIONS, SIDECAR_EXTENSIONS, SKIP_NAMES, STILL_EXTENSIONS, VIDEO_EXTENSIONS


@dataclass
class MediaGroup:
    key: str
    directory: Path
    stills: list[Path] = field(default_factory=list)
    videos: list[Path] = field(default_factory=list)
    sidecars: list[Path] = field(default_factory=list)

    @property
    def files(self) -> list[Path]:
        return [*self.stills, *self.videos, *self.sidecars]

    @property
    def primary_still(self) -> Path | None:
        return self.stills[0] if self.stills else None

    @property
    def unpaired(self) -> bool:
        has_still = bool(self.stills)
        has_video = bool(self.videos)
        return has_still != has_video and (has_still or has_video)


def is_media_file(path: Path) -> bool:
    return path.is_file() and path.name not in SKIP_NAMES and not path.name.startswith(".") and path.suffix.lower() in MEDIA_EXTENSIONS


def iter_media_files(folder: Path) -> list[Path]:
    files: list[Path] = []
    for path in sorted(folder.rglob("*")):
        if is_media_file(path):
            files.append(path)
    return files


def group_media(files: list[Path]) -> list[MediaGroup]:
    groups: dict[tuple[str, str], MediaGroup] = {}
    for path in files:
        key = (str(path.parent.resolve()), path.stem.lower())
        group = groups.get(key)
        if group is None:
            group = MediaGroup(key=path.stem, directory=path.parent)
            groups[key] = group
        suffix = path.suffix.lower()
        if suffix in STILL_EXTENSIONS:
            group.stills.append(path)
        elif suffix in VIDEO_EXTENSIONS:
            group.videos.append(path)
        elif suffix in SIDECAR_EXTENSIONS:
            group.sidecars.append(path)
    return [groups[key] for key in sorted(groups)]
