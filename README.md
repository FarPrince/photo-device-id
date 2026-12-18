<h1 align="center">Photo Device ID</h1>

<p align="center">
  <b>Sort a big folder of photos by the camera that took them.</b><br>
  Fedora and Windows desktop app. Your originals are never touched.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/license-GPLv3-blue" alt="GPL-3.0-or-later license">
  <img src="https://img.shields.io/badge/platform-Fedora%20%7C%20Windows-lightgrey" alt="Fedora and Windows">
</p>

<p align="center">
  <img src="docs/images/main.png" width="760" alt="Photo Device ID with photos grouped by camera: iPhone 17 Pro Max, Pixel 10, EOS R6 and an Unknown device group">
</p>

*The screenshot uses generated sample images.*

## What it does

1. **Scan** a folder of photos and videos. The app reads each file's EXIF data and groups files by camera make and model, like "Apple iPhone 17 Pro Max" or "Canon EOS R6". Files without that data go into an "Unknown device" group.
2. **Look** at a sample photo from each group, with its filename and device info. Previous and Next step through the group, in case the first photo isn't recognizable.
3. **Name** the person who owns each device. Matching files are **copied** (never moved) into `<destination>/<Name>/...`.

## Why it exists

Google Photos lets you download a whole shared album with "Download all" while you're signed in. The public share link only exposes the first ~300 items of a large album. So the practical route is to download everything while signed in, then use this app to work out who took what. Google has no grouping feature for that.

## Install

**Fedora:** build the RPM from the PyInstaller output (see [`packaging/rpm/README.md`](packaging/rpm/README.md)).
Video preview needs `ffmpeg` and `ffprobe` on your `PATH` (`dnf install ffmpeg` or `winget install ffmpeg`).

**From source:**

```bash
python3 -m venv .venv
source .venv/bin/activate          # .venv\Scripts\activate on Windows
pip install -e ".[dev]"

python -m gphotos_dedup.app
```

Run the tests with `pytest`.

<details>
<summary><b>Build a standalone package</b></summary>

```bash
pyinstaller packaging/linux/gphotos_dedup.spec     # -> dist/gphotos-dedup/
# on Windows: pyinstaller packaging\windows\gphotos_dedup.spec
```

A Fedora `.rpm` can be built from that output. See `packaging/rpm/README.md`.
ffmpeg isn't bundled because it's large and OS-specific.

</details>

## Good to know

- **Two people with the same phone model can't be told apart.** Google's exported files carry no serial number, owner name or GPS data in EXIF. Apple's `MakerNote` has UUID-like fields, but they're per-photo Live Photo identifiers, not device IDs (every photo from one phone had a different value). Use the preview and the Previous/Next buttons to check by eye.
- **HEIC previews are blank.** Qt has no bundled HEIC decoder. Grouping and the file list still work. Only the thumbnail is missing, so use the filename and device info, or open the file elsewhere.

<details>
<summary><b>What has been tested</b></summary>

- **Device grouping and organizing** ran against a real 637-item album (635 files present at scan time), downloaded with Google's "Download all". `exifread` read every file's EXIF with no errors (it opens HEIC, unlike plain Pillow) and found 5 camera groups plus an "Unknown device" group. Organizing copied all 635 files with no failures, and the source folder was unchanged afterwards.
- **The Fedora RPM** was installed and tested on a real Fedora system as of 0.1.1. The 0.1.0 RPM failed to install; the cause and fix are in `packaging/rpm/README.md`.
- **The Windows build** hasn't been produced or run. Everything was built and tested on Linux.
- **The GUI** (device list, preview, Previous/Next, name entry, organize) was exercised end to end with synthetic and real images under Qt's offscreen platform, not clicked through on a real screen.

</details>

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
