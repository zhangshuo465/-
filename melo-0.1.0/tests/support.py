"""Shared test helpers."""

from __future__ import annotations

import os
import shutil
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRATCH_ROOT = Path(os.environ.get("MELO_TEST_TMP", PROJECT_ROOT / "_scratch"))


class TempDirTestCase(unittest.TestCase):
    """TestCase with a private scratch directory.

    A directory inside the project is used instead of ``tempfile.mkdtemp()``
    because some locked-down Windows setups make freshly created temp
    directories unwritable for the very process that created them.
    """

    def setUp(self) -> None:
        super().setUp()
        self.tmp_path = SCRATCH_ROOT / f"{type(self).__name__}-{self._testMethodName}"
        shutil.rmtree(self.tmp_path, ignore_errors=True)
        self.tmp_path.mkdir(parents=True, exist_ok=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp_path, ignore_errors=True)
        super().tearDown()
