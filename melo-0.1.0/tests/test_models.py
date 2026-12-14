import unittest

from melo.core.models import Track, format_time


class FormatTimeTest(unittest.TestCase):
    def test_zero_and_invalid(self):
        for value in (0, None, -500):
            self.assertEqual(format_time(value), "0:00")

    def test_minutes(self):
        self.assertEqual(format_time(61_000), "1:01")
        self.assertEqual(format_time(3_000), "0:03")

    def test_hours(self):
        self.assertEqual(format_time(3_661_000), "1:01:01")

    def test_sub_second(self):
        self.assertEqual(format_time(999), "0:00")


class TrackTest(unittest.TestCase):
    def test_duration_text(self):
        track = Track(id="1", title="Song", duration_ms=125_000)
        self.assertEqual(track.duration_text, "2:05")

    def test_subtitle_joins_artist_and_album(self):
        track = Track(id="1", title="Song", artist="Ann", album="First")
        self.assertEqual(track.subtitle, "Ann \u00b7 First")

    def test_subtitle_falls_back(self):
        self.assertEqual(Track(id="1", title="Song").subtitle, "Unknown artist")

    def test_is_local_file(self):
        self.assertTrue(Track(id="1", title="s", uri="/music/a.mp3").is_local_file)
        self.assertFalse(
            Track(id="2", title="s", uri="content://media/external/audio/media/2")
            .is_local_file
        )

