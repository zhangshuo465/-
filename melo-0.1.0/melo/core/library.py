"""Track discovery.

On Android the system MediaStore is queried through pyjnius, so metadata and
cover art come from the same place every other media app uses. Everywhere
else the music folder is walked directly, which is what makes the app
runnable (and testable) on a normal desktop.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple

from .env import is_android
from .models import AUDIO_EXTENSIONS, Track

log = logging.getLogger(__name__)

SKIP_DIRS = frozenset(
    {
        "node_modules",
        "__pycache__",
        "Android",
        "backups",
        "Lost.DIR",
        "System Volume Information",
    }
)


def parse_filename(path: Path) -> Tuple[str, str]:
    """Guess ``(artist, title)`` from a file name.

    Handles the very common ``Artist - Title.mp3`` convention and otherwise
    treats the whole stem as the title.
    """
    stem = path.stem.replace("_", " ").strip()
    if " - " in stem:
        artist, title = stem.split(" - ", 1)
        if artist.strip() and title.strip():
            return artist.strip(), title.strip()
    return "", stem


def _ignored(path: Path) -> bool:
    return any(
        part in SKIP_DIRS or (part.startswith(".") and part not in (".", ".."))
        for part in path.parts
    )


def scan_directories(paths: Iterable[Path], min_bytes: int = 1024) -> List[Track]:
    """Walk ``paths`` and return every audio file found."""
    tracks: List[Track] = []
    seen = set()
    for entry in paths:
        base = Path(entry).expanduser()
        if base.is_file():
            candidates: Sequence[Path] = [base]
        elif base.is_dir():
            candidates = [path for path in sorted(base.rglob("*")) if path.is_file()]
        else:
            log.warning("skipping missing music path: %s", base)
            continue

        for path in candidates:
            if path.suffix.lower() not in AUDIO_EXTENSIONS:
                continue
            if _ignored(path):
                continue
            try:
                if path.stat().st_size < min_bytes:
                    continue
            except OSError:
                continue
            key = str(path.resolve())
            if key in seen:
                continue
            seen.add(key)
            artist, title = parse_filename(path)
            album = path.parent.name if path.parent != base else ""
            tracks.append(
                Track(id=key, title=title, artist=artist, album=album, uri=key)
            )
    return tracks


def default_music_paths() -> List[Path]:
    """Reasonable default scan targets for desktop runs."""
    candidates = [Path.home() / "Music", Path.cwd() / "music"]
    existing = [path for path in candidates if path.is_dir()]
    return existing or [Path.home()]


def scan_media_store() -> List[Track]:  # pragma: no cover - Android only
    """Query ``MediaStore.Audio`` for every audio track on the device."""
    from jnius import autoclass

    activity = autoclass("org.kivy.android.PythonActivity")
    media = autoclass("android.provider.MediaStore$Audio$Media")
    resolver = activity.mActivity.getContentResolver()

    projection = [
        media._ID,
        media.TITLE,
        media.ARTIST,
        media.ALBUM,
        media.DURATION,
        media.ALBUM_ID,
    ]
    order = f"{media.TITLE} COLLATE NOCASE ASC"
    cursor = resolver.query(media.EXTERNAL_CONTENT_URI, projection, None, None, order)
    tracks: List[Track] = []
    if cursor is None:
        return tracks
    try:
        columns = {name: cursor.getColumnIndexOrThrow(name) for name in projection}
        while cursor.moveToNext():
            media_id = cursor.getLong(columns[media._ID])
            tracks.append(
                Track(
                    id=str(media_id),
                    title=cursor.getString(columns[media.TITLE]) or "Unknown title",
                    artist=cursor.getString(columns[media.ARTIST]) or "",
                    album=cursor.getString(columns[media.ALBUM]) or "",
                    duration_ms=int(cursor.getLong(columns[media.DURATION])),
                    uri=f"content://media/external/audio/media/{media_id}",
                    album_id=str(cursor.getLong(columns[media.ALBUM_ID])),
                )
            )
    finally:
        cursor.close()
    return tracks


def load_tracks(paths: Optional[Iterable[Path]] = None) -> List[Track]:
    """Load the whole library, picking the right source for the platform."""
    if is_android():
        return scan_media_store()
    return scan_directories(paths if paths is not None else default_music_paths())


class Library:
    """The full track list plus the search used by the list view."""

    def __init__(self, tracks: Iterable[Track] = ()) -> None:
        self._tracks: List[Track] = list(tracks)

    @property
    def tracks(self) -> List[Track]:
        return list(self._tracks)

    def __len__(self) -> int:
        return len(self._tracks)

    def replace(self, tracks: Iterable[Track]) -> None:
        self._tracks = sorted(
            tracks, key=lambda track: (track.title.casefold(), track.artist.casefold())
        )

    def load(self, paths: Optional[Iterable[Path]] = None) -> int:
        """Scan the platform library; returns the number of tracks found."""
        self.replace(load_tracks(paths))
        log.info("library loaded: %d tracks", len(self._tracks))
        return len(self._tracks)

    def search(self, query: str) -> List[Track]:
        """Case-insensitive, whitespace separated AND search over all fields."""
        terms = query.casefold().split()
        if not terms:
            return list(self._tracks)
        matches = []
        for track in self._tracks:
            haystack = f"{track.title} {track.artist} {track.album}".casefold()
            if all(term in haystack for term in terms):
                matches.append(track)
        return matches

    def find(self, track_id: str) -> Optional[Track]:
        for track in self._tracks:
            if track.id == track_id:
                return track
        return None
