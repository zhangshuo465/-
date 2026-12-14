"""Audio backends.

Three implementations share one small state machine:

* :class:`AndroidPlayer` - ``android.media.MediaPlayer`` through pyjnius.
  This is what runs on the phone and supports background playback.
* :class:`KivyPlayer` - ``kivy.core.audio``; convenient for development on a
  desktop, where a real ``MediaPlayer`` does not exist.
* :class:`SilentPlayer` - no audio at all; keeps logical state so the UI and
  the queue can be exercised headlessly in tests.
"""

from __future__ import annotations

import logging
import time
from typing import Callable, Optional

from .env import is_android
from .models import Track

log = logging.getLogger(__name__)

# The Java listener classes can only be declared where pyjnius exists. On a
# desktop/CI machine the names stay None and the Android backend is unused.
try:  # pragma: no cover - depends on the runtime
    from jnius import PythonJavaClass, java_method

    class _CompletionListener(PythonJavaClass):
        __javainterfaces__ = ["android/media/MediaPlayer$OnCompletionListener"]
        __javacontext__ = "app"

        def __init__(self, callback: Callable[[], None]) -> None:
            super().__init__()
            self.callback = callback

        @java_method("(Landroid/media/MediaPlayer;)V")
        def onCompletion(self, player) -> None:  # noqa: N802 - Java name
            self.callback()

    class _PreparedListener(PythonJavaClass):
        __javainterfaces__ = ["android/media/MediaPlayer$OnPreparedListener"]
        __javacontext__ = "app"

        def __init__(self, callback: Callable[[], None]) -> None:
            super().__init__()
            self.callback = callback

        @java_method("(Landroid/media/MediaPlayer;)V")
        def onPrepared(self, player) -> None:  # noqa: N802 - Java name
            self.callback()

    class _ErrorListener(PythonJavaClass):
        __javainterfaces__ = ["android/media/MediaPlayer$OnErrorListener"]
        __javacontext__ = "app"

        def __init__(self, callback: Callable[[str], None]) -> None:
            super().__init__()
            self.callback = callback

        @java_method("(Landroid/media/MediaPlayer;II)Z")
        def onError(self, player, what, extra) -> bool:  # noqa: N802 - Java name
            self.callback(f"MediaPlayer error {what}/{extra}")
            return True

except ImportError:  # pragma: no cover - desktop/CI
    _CompletionListener = None  # type: ignore[assignment,misc]
    _PreparedListener = None  # type: ignore[assignment,misc]
    _ErrorListener = None  # type: ignore[assignment,misc]


class PlayerBase:
    """Shared state machine; subclasses only implement the audio calls."""

    def __init__(self) -> None:
        self.on_complete: Optional[Callable[[], None]] = None
        self.on_error: Optional[Callable[[str], None]] = None
        self._track: Optional[Track] = None
        self._playing = False
        self._paused = False
        self._duration_ms = 0

    # -- observable state ----------------------------------------------

    @property
    def track(self) -> Optional[Track]:
        return self._track

    @property
    def is_playing(self) -> bool:
        return self._playing and not self._paused

    @property
    def is_paused(self) -> bool:
        return self._playing and self._paused

    @property
    def duration_ms(self) -> int:
        return self._duration_ms

    @property
    def position_ms(self) -> int:
        return 0

    # -- commands -------------------------------------------------------

    def play(self, track: Track) -> None:
        self._track = track
        self._duration_ms = track.duration_ms
        self._playing = True
        self._paused = False
        self._guard("start playback", self._start_playback, track)

    def pause(self) -> None:
        if not self.is_playing:
            return
        self._guard("pause", self._pause_playback)
        self._paused = True

    def resume(self) -> None:
        if not self.is_paused:
            return
        self._guard("resume", self._resume_playback)
        self._paused = False

    def toggle_pause(self) -> bool:
        if self.is_playing:
            self.pause()
        elif self.is_paused:
            self.resume()
        else:
            return False
        return self.is_playing

    def stop(self) -> None:
        self._playing = False
        self._paused = False
        self._guard("stop", self._stop_playback)

    def seek_ms(self, position_ms: int) -> None:
        self._guard("seek", self._seek_playback, max(0, int(position_ms)))

    def poll(self) -> None:
        """Called by the UI clock; desktop backends detect end of track here."""

    def release(self) -> None:
        self.stop()

    # -- internals ------------------------------------------------------

    def _guard(self, what: str, action: Callable[..., None], *args) -> None:
        try:
            action(*args)
        except Exception as exc:  # noqa: BLE001 - never let audio kill the UI
            log.exception("%s failed", what)
            if self.on_error is not None:
                self.on_error(f"{what} failed: {exc}")

    def _notify_complete(self) -> None:
        self._playing = False
        self._paused = False
        if self.on_complete is not None:
            self.on_complete()

    # -- subclass hooks --------------------------------------------------

    def _start_playback(self, track: Track) -> None:
        raise NotImplementedError

    def _pause_playback(self) -> None:
        raise NotImplementedError

    def _resume_playback(self) -> None:
        raise NotImplementedError

    def _stop_playback(self) -> None:
        raise NotImplementedError

    def _seek_playback(self, position_ms: int) -> None:
        raise NotImplementedError


class SilentPlayer(PlayerBase):
    """Runs without an audio device and still reports a believable position."""

    def __init__(self) -> None:
        super().__init__()
        self._started_at = 0.0
        self._elapsed_ms = 0

    @property
    def position_ms(self) -> int:
        if self._playing and not self._paused:
            return self._elapsed_ms + int(
                (time.monotonic() - self._started_at) * 1000
            )
        return self._elapsed_ms

    def poll(self) -> None:
        if self._playing and not self._paused:
            if self._duration_ms and self.position_ms >= self._duration_ms:
                self._elapsed_ms = self._duration_ms
                self._notify_complete()

    def _start_playback(self, track: Track) -> None:
        self._elapsed_ms = 0
        self._started_at = time.monotonic()

    def _pause_playback(self) -> None:
        self._elapsed_ms = self.position_ms
        self._started_at = time.monotonic()

    def _resume_playback(self) -> None:
        self._started_at = time.monotonic()

    def _stop_playback(self) -> None:
        self._elapsed_ms = 0

    def _seek_playback(self, position_ms: int) -> None:
        self._elapsed_ms = position_ms
        self._started_at = time.monotonic()


class KivyPlayer(PlayerBase):
    """Desktop backend built on ``kivy.core.audio.SoundLoader``."""

    def __init__(self) -> None:
        super().__init__()
        self._sound = None
        self._position_ms = 0

    @property
    def position_ms(self) -> int:
        if self._sound is None:
            return self._position_ms
        try:
            seconds = self._sound.get_pos()
        except Exception:  # noqa: BLE001 - the sound may vanish mid-call
            return self._position_ms
        if seconds is None or seconds < 0:
            return self._position_ms
        self._position_ms = int(seconds * 1000)
        return self._position_ms

    def poll(self) -> None:
        if not self.is_playing or self._sound is None:
            return
        length = self._sound.length or 0
        if length and self.position_ms >= length * 1000 - 150:
            self._notify_complete()

    def _start_playback(self, track: Track) -> None:
        from kivy.core.audio import SoundLoader

        self._stop_playback()
        if not track.is_local_file:
            raise RuntimeError("the desktop backend can only play local files")
        sound = SoundLoader.load(track.uri)
        if sound is None:
            raise RuntimeError(f"cannot decode {track.uri}")
        self._sound = sound
        self._position_ms = 0
        sound.play()

    def _pause_playback(self) -> None:
        if self._sound is not None:
            self._sound.stop()

    def _resume_playback(self) -> None:
        if self._sound is not None:
            self._sound.play()

    def _stop_playback(self) -> None:
        if self._sound is not None:
            try:
                self._sound.stop()
                self._sound.unload()
            except Exception:  # noqa: BLE001
                pass
            self._sound = None

    def _seek_playback(self, position_ms: int) -> None:
        # SoundLoader has no reliable cross-platform seek; remember it instead.
        self._position_ms = position_ms


class AndroidPlayer(PlayerBase):
    """Real device backend: ``android.media.MediaPlayer`` via pyjnius."""

    def __init__(self) -> None:
        super().__init__()
        self._mp = None
        self._prepared = False
        self._pending_play = False
        self._listeners: list = []

    @property
    def position_ms(self) -> int:
        if self._mp is None:
            return 0
        try:
            return int(self._mp.getCurrentPosition())
        except Exception:  # noqa: BLE001 - player not prepared yet
            return 0

    @property
    def duration_ms(self) -> int:
        if self._mp is not None:
            try:
                value = int(self._mp.getDuration())
                if value > 0:
                    return value
            except Exception:  # noqa: BLE001 - player not prepared yet
                pass
        return self._duration_ms

    def _ensure_player(self):
        if self._mp is not None:
            return self._mp
        if _CompletionListener is None:
            raise RuntimeError("pyjnius/Android MediaPlayer is unavailable")
        from jnius import autoclass, cast

        media_player = autoclass("android.media.MediaPlayer")()
        completion = _CompletionListener(self._handle_complete)
        prepared = _PreparedListener(self._handle_prepared)
        error = _ErrorListener(self._handle_error)
        media_player.setOnCompletionListener(
            cast("android.media.MediaPlayer$OnCompletionListener", completion)
        )
        media_player.setOnPreparedListener(
            cast("android.media.MediaPlayer$OnPreparedListener", prepared)
        )
        media_player.setOnErrorListener(
            cast("android.media.MediaPlayer$OnErrorListener", error)
        )
        self._listeners = [completion, prepared, error]
        self._mp = media_player
        return media_player

    def _start_playback(self, track: Track) -> None:
        from jnius import autoclass

        media_player = self._ensure_player()
        self._prepared = False
        self._pending_play = True
        media_player.reset()
        if track.uri.startswith("content://"):
            activity = autoclass("org.kivy.android.PythonActivity")
            uri_class = autoclass("android.net.Uri")
            media_player.setDataSource(activity.mActivity, uri_class.parse(track.uri))
        else:
            media_player.setDataSource(track.uri)
        media_player.prepareAsync()

    def _pause_playback(self) -> None:
        if self._mp is not None:
            self._mp.pause()

    def _resume_playback(self) -> None:
        if self._mp is not None:
            self._mp.start()

    def _stop_playback(self) -> None:
        if self._mp is not None:
            try:
                self._mp.reset()
            except Exception:  # noqa: BLE001
                pass

    def _seek_playback(self, position_ms: int) -> None:
        if self._mp is not None:
            self._mp.seekTo(position_ms)

    # -- Java callbacks (may run on a Java thread!) ---------------------

    def _handle_prepared(self) -> None:
        self._prepared = True
        if self._pending_play and self._mp is not None:
            self._pending_play = False
            self._mp.start()

    def _handle_complete(self) -> None:
        self._prepared = False
        self._notify_complete()

    def _handle_error(self, what: str) -> None:
        if self.on_error is not None:
            self.on_error(what)


def create_player(prefer: Optional[str] = None) -> PlayerBase:
    """Pick a backend. ``prefer`` may be ``"android"``, ``"kivy"`` or ``"silent"``."""
    choice = prefer or ("android" if is_android() else "kivy")
    if choice == "android":
        try:
            return AndroidPlayer()
        except Exception as exc:  # noqa: BLE001
            log.warning("falling back to silent player: %s", exc)
            return SilentPlayer()
    if choice == "kivy":
        try:
            import kivy  # noqa: F401
        except ImportError:
            log.warning("Kivy is not installed; using the silent player")
            return SilentPlayer()
        return KivyPlayer()
    return SilentPlayer()
