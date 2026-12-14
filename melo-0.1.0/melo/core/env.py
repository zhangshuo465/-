"""Runtime environment helpers.

Deliberately dependency free: the core package must be importable on a
plain CPython interpreter (CI, unit tests) without Kivy or pyjnius.
"""

from __future__ import annotations

import os


def is_android() -> bool:
    """Return True when running inside a python-for-android APK."""
    return "ANDROID_ARGUMENT" in os.environ or "ANDROID_PRIVATE" in os.environ
