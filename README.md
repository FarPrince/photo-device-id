# Photo Device ID

A desktop app (Fedora + Windows) that groups a folder of photos/videos by
the camera that took them, and lets you sort them into per-person folders.

Point it at a folder of already-downloaded photos/videos and it:

1. Scans every file's EXIF data (via `exifread`) and groups them by camera
   make/model (e.g. "Apple iPhone 17 Pro Max", "Canon EOS R6"). Files with
   no EXIF, or no Make/Model tags, land in an "Unknown device" group.
2. Shows you the first photo from each device group, its filename, and the
   device info read from it -- with Previous/Next buttons to step through
   the rest of that group's files, in case the first one shown isn't
   recognizable.
3. Lets you type in who the device belongs to. Matching files then get
   **copied** (never moved) into `<destination>/<Name>/...` -- your
   original folder is never modified.

## Why this exists

Google's own Photos app lets you download every photo in a shared album
via "Download all" while signed in -- but the **public, anonymous** share
link (the kind you'd forward to someone without a Google account) only
exposes the first ~300 items server-side for larger albums, with no
supported way to get the rest without signing in. So the practical
workflow for a large shared album is: open it while signed in, use
Google's own "Download all" to get everything into one folder, then use
this app to figure out who took what and sort it into per-person folders
-- Google's own UI has no such grouping feature.

## Can devices of the same model be told apart?

If two people in the same album both shoot on an iPhone 17, can EXIF tell
their photos apart? Checked directly against real downloaded photos: no.
Google's exported files carry no serial number, camera-owner name, or GPS
data in EXIF. Apple's proprietary `MakerNote` block does contain
UUID-like fields, but they turned out to be per-photo Live Photo pairing
identifiers, not persistent per-device IDs -- confirmed by finding a
different value on every photo from the same physical device. In short,
there's no reliable data point to auto-split a "same model, different
owner" group; the Previous/Next preview buttons exist so you can eyeball
the actual photos in a device group instead.

## Known limitation: HEIC preview

Qt has no bundled HEIC image-decoder plugin, so the photo preview stays
blank for `.HEIC` files (the format Google exports iPhone photos in) --
EXIF-based grouping and the file list are unaffected, only the on-screen
thumbnail. Fixing this would mean adding a native HEIC-decode dependency
(e.g. `pillow-heif`/`libheif`), which hasn't been done. Use the filename
and device info shown alongside the preview, or open the file in another
viewer, to identify it instead.

## Setup (development)

```bash
python3 -m venv .venv
source .venv/bin/activate          # .venv\Scripts\activate on Windows
pip install -e ".[dev]"

python -m gphotos_dedup.app
```

Run the tests with `pytest`.

## Building a standalone package

```bash
pyinstaller packaging/linux/gphotos_dedup.spec     # -> dist/gphotos-dedup/
# on Windows: pyinstaller packaging\windows\gphotos_dedup.spec
```

A Fedora `.rpm` can be built directly from that PyInstaller output --
see `packaging/rpm/README.md`.

Video preview uses Qt Multimedia's FFmpeg backend, so end users need
`ffmpeg`/`ffprobe` on their PATH (`dnf install ffmpeg` / `winget install
ffmpeg`) for that to work -- it's not bundled since it's large and
OS-specific.

## What's verified vs. what needs a real-world check

- **The device-organize flow has been run against a real 637-item album**
  (635 files actually present at scan time), downloaded in full via
  Google's own "Download all": `scan_devices` read every file's EXIF with
  `exifread` (which, unlike plain Pillow, correctly opens HEIC) with zero
  read errors, cleanly grouping them into 5 real camera clusters plus an
  "Unknown device" bucket for files with no EXIF. `organize_by_device`
  then copied all 635 files into per-person folders with zero failures,
  and the original source folder was confirmed untouched afterward.
- **The Fedora RPM has been installed and tested on a real Fedora system as
  of 0.1.1** -- the 0.1.0 RPM failed to install outright there (rpmbuild's
  automatic dependency scanner mishandling PyInstaller's bundled
  libraries, plus the build unnecessarily bundling PySide6's entire Qt6
  install including WebEngine/Chromium). See `packaging/rpm/README.md`
  for the root cause and fix; `rpm -i --test` now resolves cleanly.
- **The Windows build has not been produced or run** -- everything was
  built and tested on Linux. `packaging/windows/gphotos_dedup.spec` should
  work the same way `pyinstaller` specs normally do cross-platform (i.e.
  it must be *run* on Windows to produce a Windows build), but that step
  itself hasn't been exercised.
- The GUI (device list, preview pane, Previous/Next, name entry, organize
  flow) was exercised end-to-end with synthetic and real image files
  under Qt's offscreen platform, not manually clicked through on a real
  screen.
