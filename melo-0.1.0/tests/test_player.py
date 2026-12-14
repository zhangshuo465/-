import time
import unittest

from melo.core.models import Track
from melo.core.player import SilentPlayer, create_player


class SilentPlayerTest(unittest.TestCase):
    def test_play_pause_resume(self):
        player = SilentPlayer()
        player.play(Track(id="1", title="Song", duration_ms=1000))
        self.assertTrue(player.is_playing)
        self.assertFalse(player.is_paused)

        player.pause()
        self.assertTrue(player.is_paused)
        self.assertFalse(player.is_playing)

        self.assertTrue(player.toggle_pause())
        self.assertTrue(player.is_playing)

    def test_completion_fires_once(self):
        player = SilentPlayer()
        events = []
        player.on_complete = lambda: events.append(1)
        player.play(Track(id="1", title="Song", duration_ms=10))
        time.sleep(0.05)
        player.poll()
        self.assertEqual(events, [1])
        player.poll()
        self.assertEqual(events, [1])
        self.assertFalse(player.is_playing)

    def test_pause_keeps_position(self):
        player = SilentPlayer()
        player.play(Track(id="1", title="Song", duration_ms=10_000))
        time.sleep(0.03)
        player.pause()
        paused_at = player.position_ms
        time.sleep(0.03)
        self.assertEqual(player.position_ms, paused_at)
        self.assertGreater(paused_at, 0)

    def test_stop_resets_position(self):
        player = SilentPlayer()
        player.play(Track(id="1", title="Song", duration_ms=5000))
        time.sleep(0.02)
        player.stop()
        self.assertFalse(player.is_playing)
        self.assertEqual(player.position_ms, 0)

    def test_seek_moves_position(self):
        player = SilentPlayer()
        player.play(Track(id="1", title="Song", duration_ms=10_000))
        player.seek_ms(3000)
        self.assertGreaterEqual(player.position_ms, 3000)

    def test_error_callback_receives_messages(self):
        player = SilentPlayer()
        errors = []
        player.on_error = errors.append
        player.seek_ms(-5)  # clamped, not an error
        self.assertEqual(errors, [])


class FactoryTest(unittest.TestCase):
    def test_silent_backend(self):
        self.assertIsInstance(create_player("silent"), SilentPlayer)

    def test_unknown_backend_falls_back_to_silent(self):
        self.assertIsInstance(create_player("nonsense"), SilentPlayer)

