# Melo

A small, open source music player for Android, written in Python with
[Kivy](https://kivy.org) and packaged into an APK with
[python-for-android](https://github.com/kivy/python-for-android) /
[buildozer](https://buildozer.readthedocs.io).

Melo is deliberately modest: it plays the music already on your phone, with a
fast searchable list, a real shuffle/repeat queue and a dark, thumb-friendly
interface. No accounts, no ads, no network access.

```
 +--------------------------+      +--------------------------+
 |  Melo             42 songs|      |  [ Library ]  Now playing |
 |  [ search...          ]  |      |      (album art)         |
 |  Song A          3:41    |      |      Song A              |
 |  Song B          2:58    |      |      Artist . Album      |
 |  Song C          4:20    |      |  [======--------] 1:12   |
 |                          |      |   Prev  [ Pause ]  Next  |
 |  Song A  Artist  [P][>]  |      |  Shuffle   Repeat: All   |
 +--------------------------+      +--------------------------+
```

## Features

- **System library** - reads tracks from Android `MediaStore`, so metadata and
  cover art match every other player on the device.
- **Search** - instant, case-insensitive filtering over title, artist and album.
- **Queue with modes** - shuffle, and repeat off / all / one, including the
  usual "auto-advance repeats, manual next still skips" behaviour.
- **Album art** - loaded through the system album art provider and cached on
  disk, so scrolling and re-opening stay cheap.
- **State that survives a restart** - shuffle and repeat mode are stored in a
  small JSON file, written atomically.
- **List that scales** - `RecycleView` keeps the UI smooth with thousands of
  tracks instead of building a widget per song.
- **Runs on the desktop** - the same code runs under CPython for development,
  with a `SoundLoader`-based audio backend.

## Requirements

| Target | Needs |
| --- | --- |
| Android build | Linux or WSL2 (buildozer does not run natively on Windows), ~8 GB disk for SDK/NDK, a phone with USB debugging |
| Desktop run | Python 3.9+, `pip install kivy` |
| Tests | Python 3.9+ only, no third-party packages |

## Run on the desktop

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install kivy
python main.py
```

On Linux you may also need the SDL2 runtime (`sudo apt install libsdl2-2.0-0`
or your distribution's equivalent). Melo scans `~/Music` and `./music` on
desktop; drop a few audio files there. The desktop backend is for development:
it cannot seek, and format support depends on SDL_mixer.

## Build an APK

```bash
pip install buildozer cython
buildozer -v android debug
```

The result is `bin/melo-0.1.0-arm64-v8a_armeabi-v7a-debug.apk`. Install it with
`adb install -r bin/*.apk`.

Shortcut: `bash scripts/build_apk.sh` on Linux/WSL installs the toolchain and
builds in one step, and `scripts\build_apk.ps1` does the same from Windows by
delegating to WSL. See [QUICKSTART.zh.md](QUICKSTART.zh.md) for the three
supported routes (GitHub Actions, WSL2, Termux) in Chinese.

Notes:

- On Android 13+ the app asks for `READ_MEDIA_AUDIO`; on older versions it asks
  for `READ_EXTERNAL_STORAGE`. Both are declared in `buildozer.spec`.
- The first build downloads the Android SDK/NDK and takes a while. Subsequent
  builds are incremental.
- `buildozer android clean` is the escape hatch when the toolchain misbehaves.

### No Linux machine? Build it in the cloud

`.github/workflows/build-apk.yml` builds a debug APK on GitHub's runners, which
is the quickest route if you only have Windows:

1. Push this repository to GitHub.
2. Open **Actions -> build-apk -> Run workflow**.
3. Download the `melo-debug-apk` artifact from the finished run.
4. Install it either way:
   - USB with the phone in **File transfer / MTP** mode: copy the APK to
     `Download/`, tap it on the phone and allow "install from unknown sources".
   - USB with **USB debugging** enabled and
     [platform-tools](https://developer.android.com/tools/releases/platform-tools)
     installed: `adb install -r melo-0.1.0-arm64-v8a_armeabi-v7a-debug.apk`.

The first run takes 20-40 minutes because the runner downloads the Android
SDK/NDK; later runs reuse the cache.

## Project layout

```
main.py                 entry point (buildozer requires it at the root)
melo/
  app.py                Kivy App: screen wiring, playback orchestration
  core/
    models.py           Track, duration formatting
    queue.py            PlayQueue: cursor, shuffle, repeat, removal
    library.py          MediaStore (Android) / directory walking (desktop)
    player.py           AndroidPlayer (pyjnius), KivyPlayer, SilentPlayer
    artwork.py          album art lookup + on-disk cache
    env.py              platform detection without third-party imports
  storage/store.py      atomic JSON state file
  ui/
    screens.py          widgets + the KV rules (loaded at import)
    theme.py            colour palette
tests/                  unittest suite, pure Python, no Kivy needed
buildozer.spec          APK build recipe
```

Design rule: `melo/core` is plain Python. Kivy and pyjnius are imported lazily
inside the two functions that need them, which keeps the unit tests fast and
runnable on any machine.

## Tests

```bash
python -m unittest discover -s tests -t . -v
```

58 tests cover the queue semantics (shuffle, wrap-around, repeat-one, removing
the playing track), library scanning, filename parsing, search, the player
state machine and the atomic JSON store. CI runs them on Linux and Windows for
Python 3.9 and 3.12.

Tests write into `_scratch/` inside the repository rather than the system temp
directory, because some locked-down Windows setups make freshly created temp
directories unwritable for the process that created them.

## Status and honest limitations

- The core logic is unit tested; the UI is exercised by hand on a device.
  This repository has not been through a device test matrix, so treat the
  first APK as a pre-release.
- There is no `MediaSession` / notification / lock-screen control yet, and no
  foreground service. Android may stop playback when it reclaims the process
  in the background.
- The desktop backend cannot seek and is not intended as a product.
- No tag editing, no playlists on disk yet, no scrobbling, no network features.

## Roadmap

- [ ] Foreground playback service + notification controls (`MediaSession`)
- [ ] Bluetooth / headset button handling
- [ ] Persistent playlists and favourites
- [ ] Sleep timer
- [ ] Album / artist grid views
- [ ] Background playback hardening (audio focus, call interruption)

## Contributing

1. Open an issue describing the bug or feature.
2. Fork, branch from `main`, keep `melo/core` free of Kivy imports.
3. Add or update tests; run the suite.
4. Send a pull request that explains the change and how you verified it.

Style: PEP 8, 4-space indents, 88 columns, type hints on public functions.

## License

MIT, see [LICENSE](LICENSE).
