"""Playback queue with repeat modes and shuffle support.

The queue is pure Python and knows nothing about audio backends or widgets,
which keeps the fiddly parts (wrap-around, shuffle, removal) easy to test.
"""

from __future__ import annotations

import random
from enum import Enum
from typing import Iterable, List, Optional

from .models import Track


class RepeatMode(str, Enum):
    OFF = "off"
    ALL = "all"
    ONE = "one"

    def cycle(self) -> "RepeatMode":
        order = (RepeatMode.OFF, RepeatMode.ALL, RepeatMode.ONE)
        return order[(order.index(self) + 1) % len(order)]

    @classmethod
    def parse(cls, value: object) -> "RepeatMode":
        try:
            return cls(str(value))
        except ValueError:
            return cls.ALL


class PlayQueue:
    """Ordered list of tracks plus a cursor.

    ``_order`` holds indices into ``_tracks``; shuffling only permutes
    ``_order`` so the original library ordering is never lost.
    """

    def __init__(
        self,
        tracks: Iterable[Track] = (),
        *,
        repeat: RepeatMode = RepeatMode.ALL,
        shuffle: bool = False,
        rng: Optional[random.Random] = None,
    ) -> None:
        self._rng = rng or random.Random()
        self.repeat = RepeatMode(repeat)
        self._shuffle = bool(shuffle)
        self._tracks: List[Track] = []
        self._order: List[int] = []
        self._pos = -1
        self.set_tracks(list(tracks))

    # -- inspection -----------------------------------------------------

    @property
    def tracks(self) -> List[Track]:
        return list(self._tracks)

    def __len__(self) -> int:
        return len(self._tracks)

    @property
    def current(self) -> Optional[Track]:
        index = self.current_index
        return None if index is None else self._tracks[index]

    @property
    def current_index(self) -> Optional[int]:
        """Index of the current track inside :attr:`tracks` (not the order)."""
        if 0 <= self._pos < len(self._order):
            return self._order[self._pos]
        return None

    @property
    def shuffle(self) -> bool:
        return self._shuffle

    @property
    def upcoming(self) -> List[Track]:
        """Tracks that will play after the current one, in playing order."""
        return [self._tracks[i] for i in self._order[self._pos + 1 :]]

    # -- building -------------------------------------------------------

    def set_tracks(self, tracks: Iterable[Track], start: int = 0) -> Optional[Track]:
        """Replace the queue content and select ``tracks[start]``."""
        self._tracks = list(tracks)
        if not self._tracks:
            self._order, self._pos = [], -1
            return None
        start = max(0, min(start, len(self._tracks) - 1))
        self._reshuffle(first=start)
        self._pos = self._order.index(start)
        return self.current

    def add_track(self, track: Track) -> None:
        self._tracks.append(track)
        self._order.append(len(self._tracks) - 1)
        if self._pos < 0:
            self._pos = 0

    def remove_track(self, track_index: int) -> Optional[Track]:
        """Remove a track by its position in :attr:`tracks`.

        The track that is playing keeps playing (unless it is the removed one),
        which is what users expect when deleting from a list mid-playback.
        """
        if not 0 <= track_index < len(self._tracks):
            return None
        previous_current = self.current_index
        del self._tracks[track_index]
        self._order = [
            i - 1 if i > track_index else i for i in self._order if i != track_index
        ]
        if not self._order:
            self._pos = -1
            return None
        if previous_current is None:
            self._pos = 0
            return self.current
        new_current = previous_current - (1 if previous_current > track_index else 0)
        new_current = min(max(new_current, 0), len(self._tracks) - 1)
        if new_current in self._order:
            self._pos = self._order.index(new_current)
        else:  # the playing track was the removed one
            self._pos = min(self._pos, len(self._order) - 1)
        return self.current

    # -- navigation -----------------------------------------------------

    def jump_to(self, track_index: int) -> Optional[Track]:
        if not 0 <= track_index < len(self._tracks):
            raise IndexError(f"track index out of range: {track_index}")
        self._pos = self._order.index(track_index)
        return self.current

    def next(self, manual: bool = True) -> Optional[Track]:
        """Advance one track.

        Returns ``None`` when playback should stop. In ``ONE`` mode an
        automatic advance repeats the current track, while a manual press of
        "next" still moves on.
        """
        if not self._tracks:
            return None
        if not manual and self.repeat is RepeatMode.ONE and self._pos >= 0:
            return self.current

        position = self._pos + 1
        if position >= len(self._order):
            if self.repeat is RepeatMode.OFF:
                self._pos = len(self._order) - 1
                return None
            if self._shuffle:
                self._reshuffle(first=None)
            position = 0
        self._pos = position
        return self.current

    def previous(self) -> Optional[Track]:
        """Go back one track, wrapping when repeat is enabled."""
        if not self._tracks:
            return None
        if self._pos <= 0:
            if self.repeat is RepeatMode.ALL:
                self._pos = len(self._order) - 1
            else:
                self._pos = 0
            return self.current
        self._pos -= 1
        return self.current

    # -- modes ----------------------------------------------------------

    def set_repeat(self, mode: RepeatMode) -> RepeatMode:
        self.repeat = RepeatMode(mode)
        return self.repeat

    def cycle_repeat(self) -> RepeatMode:
        return self.set_repeat(self.repeat.cycle())

    def set_shuffle(self, enabled: bool) -> bool:
        """Enable or disable shuffle while keeping the current track."""
        self._shuffle = bool(enabled)
        current = self.current_index
        self._reshuffle(first=current if current is not None else 0)
        self._pos = self._order.index(current) if current is not None else 0
        return self._shuffle

    def toggle_shuffle(self) -> bool:
        return self.set_shuffle(not self._shuffle)

    # -- internals ------------------------------------------------------

    def _reshuffle(self, first: Optional[int]) -> None:
        """Rebuild ``_order``, optionally pinned to start with ``first``."""
        count = len(self._tracks)
        if not self._shuffle:
            self._order = list(range(count))
            return
        if first is None:
            rest = list(range(count))
            self._rng.shuffle(rest)
            self._order = rest
            return
        rest = [i for i in range(count) if i != first]
        self._rng.shuffle(rest)
        self._order = [first] + rest
