"""Data types shared by the player, the library and the UI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Union

AUDIO_EXTENSIONS = frozenset(
    {".mp3", ".m4a", ".aac", ".flac", ".ogg", ".oga", ".opus", ".wav", ".wma", ".mp4"}
)


def format_time(milliseconds: Union[int, float, None]) -> str:
    """Format a duration in milliseconds as ``m:ss`` or ``h:mm:ss``."""
    if not milliseconds or milliseconds < 0:
        return "0:00"
    total = int(milliseconds // 1000)
    hours, remainder = divmod(total, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{seconds:02d}"
    return f"{minutes}:{seconds:02d}"


@dataclass(frozen=True)
class Track:
    """A single playable audio file.

    ``uri`` is a ``content://`` URL on Android and an absolute file path on
    the desktop. ``album_id`` is only used to look up cover art on Android.
    """

    id: str
    title: str
    artist: str = ""
    album: str = ""
    duration_ms: int = 0
    uri: str = ""
    album_id: str = ""

    @property
    def duration_text(self) -> str:
        return format_time(self.duration_ms)

    @property
    def subtitle(self) -> str:
        parts = [part for part in (self.artist, self.album) if part]
        return " \u00b7 ".join(parts) if parts else "Unknown artist"

    @property
    def is_local_file(self) -> bool:
        return bool(self.uri) and not self.uri.startswith("content://")
