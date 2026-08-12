# Shared Album Downloader + Dedup

A desktop app (Fedora + Windows) that:

1. Downloads every photo/video from a **public** Google Photos shared-album
   link at original quality, with as much metadata as possible, into
   `Downloads/<Album Name>/<Uploader Name>/...`.
2. Runs a bundled copy of [czkawka](https://github.com/qarmin/czkawka) --
   first to find exact duplicate files, then similar images, then similar
   videos -- letting you tune each scan's settings before it runs.
3. Shows every duplicate/similarity group in a GUI: the largest file in the
   group on the left, its matches on the right (drag the splitter handle to
   resize), and a details panel that always shows the largest file's info
   plus whatever file you currently have selected. Delete goes to the OS
   trash, never a permanent delete, and always asks for confirmation first.

## Why no Google sign-in

Google shut down third-party shared-album access in the old Photos Library
API in March 2025; the replacement (Picker API) is a manual per-run picker
and doesn't expose who-uploaded-what at all. This app instead reads a
**public** share link the same way a browser would -- no Google account or
OAuth needed, but only link-shared albums (viewable by anyone with the
link) are supported, not private/invite-only ones.

**Uploader attribution is best-effort and may not be available at all.** It
isn't documented or guaranteed for anonymous viewers of a public album, and
existing open-source album scrapers don't capture it either. If the app
can't find it for anything in the album, files go straight into
`Downloads/<Album>/` with no fake "Unknown" folder; if it's found for some
items but not others, the rest land in `Downloads/<Album>/Unknown Uploader/`.
The download screen tells you how many items it actually found a name for.

## Setup (development)

```bash
python3 -m venv .venv
source .venv/bin/activate          # .venv\Scripts\activate on Windows
pip install -e ".[dev]"

python -m playwright install chromium   # needed to read the album page

# Vendors czkawka_cli so you don't need it installed separately:
python packaging/fetch_czkawka.py       # fetches for your current OS
# or: python packaging/fetch_czkawka.py --all

python -m gphotos_dedup.app
```

Run the tests with `pytest`.

## Building a standalone package

The packaged app bundles its own Chromium (via Playwright) and its own
`czkawka_cli` binary, so end users don't install anything else themselves.
That does mean the installer is large (Chromium alone is roughly 300MB).

```bash
python packaging/fetch_czkawka.py --os linux   # or --os windows, on that OS
python -m playwright install chromium
pyinstaller packaging/linux/gphotos_dedup.spec     # -> dist/gphotos-dedup/
# on Windows: pyinstaller packaging\windows\gphotos_dedup.spec
```

`czkawka_cli`'s `video` scan additionally needs `ffmpeg`/`ffprobe` on the
end user's PATH (`dnf install ffmpeg` / `winget install ffmpeg`) -- it's not
bundled since it's large and OS-specific, and both Fedora and Windows have a
simple standard install path for it.

## What's verified vs. what needs a real-world check

Built and tested in a sandboxed Linux dev environment without access to a
real Google Photos share link or a Windows machine. Before relying on this:

- **czkawka integration is verified against the real thing**: the
  `dup`/`image`/`video` CLI flags in `dedup/options.py` and the JSON parsing
  in `dedup/parser.py` were checked against an actual downloaded
  `czkawka_cli` 12.0.1 binary run against local test files (see
  `dedup/parser.py`'s docstring for the confirmed JSON shapes). If a future
  czkawka release renames a field, parsing raises `CzkawkaOutputFormatError`
  with the offending JSON fragment rather than silently returning wrong
  results.
- **The album-page scraper (`downloader/album_scraper.py` and
  `uploader_detect.py`) has NOT been run against a real Google Photos share
  link** -- there's no network path to photos.google.com from the sandbox
  this was built in. It's written defensively (multiple fallback selectors,
  a debug-friendly structure), but Google's page markup is exactly the kind
  of thing that needs a real link to confirm. Try it against a real shared
  album and adjust the CSS/ARIA selectors in those two files if items or
  uploader names aren't being found.
- **The Windows build has not been produced or run** -- everything was
  built and tested on Linux. `packaging/windows/gphotos_dedup.spec` should
  work the same way `pyinstaller` specs normally do cross-platform (i.e.
  it must be *run* on Windows to produce a Windows build), but that step
  itself hasn't been exercised.
- The GUI (splitter, thumbnail selection, pinned largest-file details
  panel, delete-to-trash flow) was exercised end-to-end with synthetic
  image files under Qt's offscreen platform, not manually clicked through
  on a real screen.
