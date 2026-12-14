"""Cover art lookup with a small on-disk cache.

Android exposes album art through a ``content://`` URI that Kivy cannot load
directly, so the stream is copied into the app cache and the resulting file
path is handed to the ``Image`` widget instead.
"""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional, Sequence

from .env import is_android
from .models import Track

log = logging.getLogger(__name__)

COVER_NAMES: Sequence[str] = ("cover.jpg", "cover.png", "folder.jpg", "front.jpg")


def _local_cover(track: Track) -> Optional[str]:
    if not track.is_local_file:
        return None
    folder = Path(track.uri).parent
    for name in COVER_NAMES:
        candidate = folder / name
        if candidate.is_file():
            return str(candidate)
    return None


def resolve_artwork(track: Optional[Track], cache_dir: Path) -> Optional[str]:
    """Return a local image path for ``track``, or ``None`` when unavailable."""
    if track is None:
        return None
    if not is_android():
        return _local_cover(track)
    if not track.album_id:
        return None

    target = Path(cache_dir) / f"album-{track.album_id}.jpg"
    try:
        if target.is_file() and target.stat().st_size > 0:
            return str(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not _copy_album_art(track.album_id, target):
            return None
        return str(target) if target.stat().st_size > 0 else None
    except Exception as exc:  # noqa: BLE001 - artwork is always best effort
        log.warning("cover art lookup failed for %s: %s", track.id, exc)
        return None


def _copy_album_art(album_id: str, target: Path) -> bool:  # pragma: no cover
    """Copy ``content://media/external/audio/albumart/<id>`` into ``target``."""
    from jnius import autoclass

    activity = autoclass("org.kivy.android.PythonActivity")
    uri_class = autoclass("android.net.Uri")
    resolver = activity.mActivity.getContentResolver()
    uri = uri_class.parse(f"content://media/external/audio/albumart/{album_id}")
    descriptor = resolver.openFileDescriptor(uri, "r")
    if descriptor is None:
        return False
    # detachFd hands ownership of the file descriptor to us, so the copy is a
    # plain os.read loop instead of thousands of JNI calls.
    raw_fd = descriptor.detachFd()
    try:
        with target.open("wb") as handle:
            while True:
                chunk = os.read(raw_fd, 65536)
                if not chunk:
                    break
                handle.write(chunk)
    finally:
        os.close(raw_fd)
    return True
