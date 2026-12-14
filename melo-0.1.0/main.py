"""Melo - entry point.

buildozer expects ``main.py`` in the project root, and the same file runs the
app on a desktop (``pip install kivy`` first).
"""

from __future__ import annotations

import logging

from melo.app import MeloApp

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    MeloApp().run()
