import random
import unittest

from melo.core.models import Track
from melo.core.queue import PlayQueue, RepeatMode


def songs(count):
    return [Track(id=str(i), title=f"Song {i}") for i in range(count)]


class EmptyQueueTest(unittest.TestCase):
    def test_no_tracks(self):
        queue = PlayQueue()
        self.assertEqual(len(queue), 0)
        self.assertIsNone(queue.current)
        self.assertIsNone(queue.current_index)
        self.assertIsNone(queue.next())
        self.assertIsNone(queue.previous())


class NavigationTest(unittest.TestCase):
    def setUp(self):
        self.queue = PlayQueue(songs(3), repeat=RepeatMode.OFF)

    def test_starts_on_first_track(self):
        self.assertEqual(self.queue.current.title, "Song 0")
        self.assertEqual(self.queue.current_index, 0)

    def test_next_moves_forward(self):
        self.assertEqual(self.queue.next().title, "Song 1")
        self.assertEqual(self.queue.next().title, "Song 2")

    def test_next_stops_at_end_without_repeat(self):
        self.queue.next()
        self.queue.next()
        self.assertIsNone(self.queue.next())
        self.assertEqual(self.queue.current.title, "Song 2")

    def test_previous_at_start_restarts(self):
        self.queue.next()
        self.assertEqual(self.queue.previous().title, "Song 0")
        self.assertEqual(self.queue.previous().title, "Song 0")

    def test_jump_to(self):
        self.assertEqual(self.queue.jump_to(2).title, "Song 2")
        self.assertEqual(self.queue.current_index, 2)

    def test_jump_to_out_of_range(self):
        with self.assertRaises(IndexError):
            self.queue.jump_to(3)

    def test_upcoming(self):
        self.queue.jump_to(1)
        self.assertEqual([t.title for t in self.queue.upcoming], ["Song 2"])


class RepeatTest(unittest.TestCase):
    def test_repeat_all_wraps_forward(self):
        queue = PlayQueue(songs(3), repeat=RepeatMode.ALL)
        queue.jump_to(2)
        self.assertEqual(queue.next().title, "Song 0")

    def test_repeat_all_wraps_backwards(self):
        queue = PlayQueue(songs(3), repeat=RepeatMode.ALL)
        self.assertEqual(queue.previous().title, "Song 2")

    def test_repeat_one_repeats_on_auto_advance_only(self):
        queue = PlayQueue(songs(3), repeat=RepeatMode.ONE)
        self.assertEqual(queue.next(manual=False).title, "Song 0")
        self.assertEqual(queue.next(manual=True).title, "Song 1")

    def test_cycle_order(self):
        self.assertIs(RepeatMode.OFF.cycle(), RepeatMode.ALL)
        self.assertIs(RepeatMode.ALL.cycle(), RepeatMode.ONE)
        self.assertIs(RepeatMode.ONE.cycle(), RepeatMode.OFF)

    def test_parse(self):
        self.assertIs(RepeatMode.parse("one"), RepeatMode.ONE)
        self.assertIs(RepeatMode.parse("nonsense"), RepeatMode.ALL)


class ShuffleTest(unittest.TestCase):
    def test_selected_track_plays_first(self):
        queue = PlayQueue(songs(10), shuffle=True, rng=random.Random(7))
        queue.set_tracks(songs(10), start=4)
        self.assertEqual(queue.current.title, "Song 4")

    def test_every_track_plays_once_per_cycle(self):
        queue = PlayQueue(
            songs(6), shuffle=True, repeat=RepeatMode.ALL, rng=random.Random(3)
        )
        seen = [queue.current.title]
        for _ in range(5):
            seen.append(queue.next().title)
        self.assertEqual(sorted(seen), sorted(t.title for t in songs(6)))

    def test_toggle_shuffle_keeps_current_track(self):
        queue = PlayQueue(songs(8), rng=random.Random(1))
        current = queue.jump_to(5)
        queue.toggle_shuffle()
        self.assertTrue(queue.shuffle)
        self.assertEqual(queue.current, current)
        queue.toggle_shuffle()
        self.assertFalse(queue.shuffle)
        self.assertEqual(queue.current, current)


class MutationTest(unittest.TestCase):
    def test_remove_before_current_keeps_current(self):
        queue = PlayQueue(songs(4), repeat=RepeatMode.OFF)
        queue.jump_to(2)
        queue.remove_track(0)
        self.assertEqual(queue.current.title, "Song 2")
        self.assertEqual(queue.current_index, 1)

    def test_remove_current_picks_following_track(self):
        queue = PlayQueue(songs(4), repeat=RepeatMode.ALL)
        queue.jump_to(1)
        queue.remove_track(1)
        self.assertEqual(queue.current.title, "Song 2")

    def test_remove_last_track_clamps_cursor(self):
        queue = PlayQueue(songs(2), repeat=RepeatMode.ALL)
        queue.jump_to(1)
        queue.remove_track(1)
        self.assertEqual(len(queue), 1)
        self.assertEqual(queue.current.title, "Song 0")

    def test_remove_out_of_range_is_a_noop(self):
        queue = PlayQueue(songs(2))
        self.assertIsNone(queue.remove_track(9))
        self.assertEqual(len(queue), 2)

    def test_add_track_appends(self):
        queue = PlayQueue(songs(2))
        queue.add_track(Track(id="9", title="New"))
        self.assertEqual(len(queue), 3)
        self.assertEqual(queue.tracks[-1].title, "New")

    def test_clear(self):
        queue = PlayQueue(songs(3))
        queue.set_tracks([])
        self.assertEqual(len(queue), 0)
        self.assertIsNone(queue.current)

