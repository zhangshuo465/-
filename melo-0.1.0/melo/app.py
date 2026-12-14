"""The Kivy application: wiring, playback orchestration, persisted state."""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import List

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.properties import BooleanProperty, NumericProperty, StringProperty
from kivy.uix.screenmanager import ScreenManager

from .core.artwork import resolve_artwork
from .core.env import is_android
from .core.library import Library, load_tracks
from .core.models import Track, format_time
from .core.player import create_player
from .core.queue import PlayQueue, RepeatMode
from .storage.store import JsonStore
from .ui import theme
from .ui.screens import LibraryScreen, NowPlayingScreen

log = logging.getLogger(__name__)

TICK_SECONDS = 0.25


class MeloApp(App):
    """Two screens, one queue, one audio backend."""

    # Live values the KV rules bind to.
    now_title = StringProperty("Nothing playing")
    now_subtitle = StringProperty("Pick a song from your library")
    play_label = StringProperty("Play")
    position_text = StringProperty("0:00")
    duration_text = StringProperty("0:00")
    seek_value = NumericProperty(0.0)
    artwork_source = StringProperty("")
    shuffle_on = BooleanProperty(False)
    repeat_on = BooleanProperty(True)
    repeat_label = StringProperty("Repeat: All")

    # -- lifecycle ------------------------------------------------------

    def build(self):
        self.title = "Melo"
        Window.clearcolor = theme.BACKGROUND
        if not is_android():
            Window.size = (400, 780)

        # Plain attributes are enough here: KV reads them, they never change.
        self.background = theme.BACKGROUND
        self.surface = theme.SURFACE
        self.surface_high = theme.SURFACE_HIGH
        self.text = theme.TEXT
        self.text_muted = theme.TEXT_MUTED
        self.accent = theme.ACCENT

        self.store = JsonStore(Path(self.user_data_dir) / "state.json")
        self.artwork_dir = Path(self.user_data_dir) / "artwork"
        state = self.store.read()

        self.library = Library()
        self.queue = PlayQueue(
            repeat=RepeatMode.parse(state.get("repeat", RepeatMode.ALL.value)),
            shuffle=bool(state.get("shuffle", False)),
        )
        self.search_query = ""
        self._seeking = False
        self._pending_seek = 0.0

        self.player = create_player()
        self.player.on_complete = self._on_track_end
        self.player.on_error = self._on_player_error
        self.sync_controls()

        self.sm = ScreenManager()
        self.library_screen = LibraryScreen()
        self.sm.add_widget(self.library_screen)
        self.sm.add_widget(NowPlayingScreen())

        Window.bind(on_keyboard=self._on_key)
        Clock.schedule_interval(self._tick, TICK_SECONDS)
        self.load_library_async()
        return self.sm

    def on_stop(self):
        try:
            self._persist()
            if getattr(self, "player", None) is not None:
                self.player.release()
        except Exception:  # noqa: BLE001 - never crash on shutdown
            log.exception("shutdown failed")

    # -- library --------------------------------------------------------

    @property
    def visible_tracks(self) -> List[Track]:
        return self.library.search(self.search_query)

    def load_library_async(self):
        """Scan off the UI thread; MediaStore queries can be slow."""

        def work():
            try:
                tracks = load_tracks()
            except Exception:  # noqa: BLE001
                log.exception("library scan failed")
                tracks = []
            Clock.schedule_once(lambda _dt: self._library_ready(tracks), 0)

        threading.Thread(target=work, name="melo-scan", daemon=True).start()

    def _library_ready(self, tracks):
        self.library.replace(tracks)
        self._refresh_rows()

    def on_search(self, text: str):
        self.search_query = text or ""
        self._refresh_rows()

    # -- playback -------------------------------------------------------

    def play_index(self, index: int):
        tracks = self.visible_tracks
        if not tracks or not 0 <= index < len(tracks):
            return
        track = tracks[index]
        if track == self.queue.current:
            if self.player.is_playing:
                self.player.pause()
                self.play_label = "Play"
                return
            if self.player.is_paused:
                self.player.resume()
                self.play_label = "Pause"
                return
        self.queue.set_tracks(tracks, start=index)
        self._start_current()

    def _start_current(self):
        track = self.queue.current
        if track is None:
            return
        self.player.play(track)
        self.play_label = "Pause"
        self.now_title = track.title
        self.now_subtitle = track.subtitle
        self.duration_text = track.duration_text
        self.position_text = "0:00"
        self.seek_value = 0.0
        self.artwork_source = resolve_artwork(track, self.artwork_dir) or ""
        self._refresh_rows()

    def _stop_idle(self):
        self.player.stop()
        self.play_label = "Play"
        self.position_text = "0:00"
        self.seek_value = 0.0
        self._refresh_rows()

    def toggle_play(self):
        if self.queue.current is None:
            tracks = self.visible_tracks
            if tracks:
                self.play_index(0)
            return
        if self.player.is_playing:
            self.player.pause()
            self.play_label = "Play"
        elif self.player.is_paused:
            self.player.resume()
            self.play_label = "Pause"
        else:
            self._start_current()
        self._refresh_rows()

    def next_track(self):
        self._advance(manual=True)

    def prev_track(self):
        if self.player.is_playing and self.player.position_ms > 4000:
            self.player.seek_ms(0)
            self.position_text = "0:00"
            self.seek_value = 0.0
            return
        track = self.queue.previous()
        if track is not None:
            self._start_current()

    def _advance(self, manual: bool):
        if len(self.queue) == 0:
            return
        track = self.queue.next(manual=manual)
        if track is None:
            self._stop_idle()
            return
        self._start_current()

    def _on_track_end(self):
        # Called from the MediaPlayer Java thread on Android.
        Clock.schedule_once(lambda _dt: self._advance(manual=False), 0)

    def _on_player_error(self, message: str):
        log.error("player error: %s", message)

    # -- seeking --------------------------------------------------------

    @property
    def is_seeking(self) -> bool:
        return self._seeking

    def begin_seek(self):
        self._seeking = True

    def preview_seek(self, value: float):
        if not self._seeking:
            return
        self._pending_seek = float(value)
        duration = self.player.duration_ms
        if duration:
            self.position_text = format_time(duration * self._pending_seek)

    def finish_seek(self, value: float):
        self._seeking = False
        duration = self.player.duration_ms
        if duration:
            fraction = max(0.0, min(1.0, float(value)))
            position = int(fraction * duration)
            self.player.seek_ms(position)
            self.position_text = format_time(position)
            self.seek_value = fraction
        self._pending_seek = 0.0

    # -- modes ----------------------------------------------------------

    def sync_controls(self):
        self.shuffle_on = self.queue.shuffle
        self.repeat_on = self.queue.repeat is not RepeatMode.OFF
        self.repeat_label = f"Repeat: {self.queue.repeat.value.title()}"

    def toggle_shuffle(self):
        self.queue.toggle_shuffle()
        self.sync_controls()
        self._persist()

    def cycle_repeat(self):
        self.queue.cycle_repeat()
        self.sync_controls()
        self._persist()

    # -- screens --------------------------------------------------------

    def show_library(self):
        self.sm.current = "library"

    def show_now_playing(self):
        self.sm.current = "now_playing"

    def _on_key(self, _window, key, *_args):
        if key == 27 and self.sm.current != "library":
            self.sm.current = "library"
            return True
        return False

    # -- clock ----------------------------------------------------------

    def _tick(self, _dt):
        player = self.player
        player.poll()
        if not player.is_playing or self._seeking:
            return
        duration = player.duration_ms
        if duration <= 0:
            return
        position = max(0, min(player.position_ms, duration))
        self.seek_value = position / duration
        self.position_text = format_time(position)
        self.duration_text = format_time(duration)

    # -- persistence ----------------------------------------------------

    def _refresh_rows(self):
        if getattr(self, "library_screen", None) is not None:
            self.library_screen.refresh_rows()

    def _persist(self):
        data = self.store.read()
        data.update(
            {"repeat": self.queue.repeat.value, "shuffle": self.queue.shuffle}
        )
        self.store.write(data)
