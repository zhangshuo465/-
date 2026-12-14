from melo.storage.store import JsonStore

from .support import TempDirTestCase


class JsonStoreTest(TempDirTestCase):
    def setUp(self):
        super().setUp()
        self.path = self.tmp_path / "nested" / "state.json"
        self.store = JsonStore(self.path)

    def test_missing_file_reads_empty(self):
        self.assertEqual(self.store.read(), {})

    def test_round_trip(self):
        payload = {"repeat": "one", "shuffle": True, "favourites": ["1"]}
        self.store.write(payload)
        self.assertEqual(self.store.read(), payload)

    def test_set_merges_existing_keys(self):
        self.store.write({"a": 1})
        self.store.set("b", 2)
        self.assertEqual(self.store.read(), {"a": 1, "b": 2})

    def test_corrupt_json_is_ignored(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.store.read(), {})

    def test_non_dict_json_is_ignored(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("[1, 2, 3]", encoding="utf-8")
        self.assertEqual(self.store.read(), {})

    def test_no_temporary_files_left_behind(self):
        self.store.write({"x": 1})
        self.assertEqual(list(self.path.parent.glob(".melo-*")), [])
