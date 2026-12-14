import unittest
from pathlib import Path

from melo.core.library import Library, parse_filename, scan_directories
from melo.core.models import Track

from .support import TempDirTestCase


def touch(path: Path, size: int = 4096) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x00" * size)
    return path


class ParseFilenameTest(unittest.TestCase):
    def test_artist_and_title(self):
        self.assertEqual(
            parse_filename(Path("Daft Punk - One More Time.mp3")),
            ("Daft Punk", "One More Time"),
        )

    def test_underscores_become_spaces(self):
        self.assertEqual(parse_filename(Path("my_song_name.flac")), ("", "my song name"))

    def test_hyphen_without_spaces_is_kept(self):
        self.assertEqual(parse_filename(Path("a-b.mp3")), ("", "a-b"))


class ScanTest(TempDirTestCase):
    def test_finds_audio_and_ignores_noise(self):
        root = self.tmp_path
        touch(root / "Artist - Song.mp3")
        touch(root / "album" / "track.flac")
        (root / "notes.txt").write_text("hello", encoding="utf-8")
        touch(root / "tiny.mp3", size=10)
        touch(root / ".git" / "hidden.mp3")
        tracks = scan_directories([root])
        self.assertEqual(sorted(track.title for track in tracks), ["Song", "track"])

    def test_artist_title_and_album(self):
        root = self.tmp_path
        touch(root / "Album" / "Band - Track.mp3")
        (track,) = scan_directories([root])
        self.assertEqual(track.artist, "Band")
        self.assertEqual(track.title, "Track")
        self.assertEqual(track.album, "Album")
        self.assertTrue(track.uri.endswith("Track.mp3"))

    def test_explicit_file_path(self):
        path = touch(self.tmp_path / "single.ogg")
        self.assertEqual(len(scan_directories([path])), 1)

    def test_missing_path_is_skipped(self):
        self.assertEqual(scan_directories([self.tmp_path / "nope"]), [])

    def test_duplicate_roots_are_deduplicated(self):
        touch(self.tmp_path / "a.mp3")
        self.assertEqual(len(scan_directories([self.tmp_path, self.tmp_path])), 1)


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.library = Library(
            [
                Track(id="1", title="Beta", artist="Zed", album="First"),
                Track(id="2", title="alpha", artist="Ann", album="Second"),
                Track(id="3", title="Gamma", artist="Ann", album="First"),
            ]
        )

    def test_replace_sorts_case_insensitively(self):
        self.library.replace(
            [Track(id="2", title="alpha"), Track(id="1", title="Beta")]
        )
        self.assertEqual(
            [track.title for track in self.library.tracks], ["alpha", "Beta"]
        )

    def test_search_is_case_insensitive(self):
        self.assertEqual([track.id for track in self.library.search("ANN")], ["2", "3"])

    def test_search_requires_all_terms(self):
        self.assertEqual([track.id for track in self.library.search("ann first")], ["3"])

    def test_blank_query_returns_everything(self):
        self.assertEqual(len(self.library.search("   ")), 3)

    def test_search_misses(self):
        self.assertEqual(self.library.search("nothing"), [])

    def test_find(self):
        self.assertEqual(self.library.find("2").title, "alpha")
        self.assertIsNone(self.library.find("404"))
