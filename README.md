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

**No bundled browser.** Google's shared-album page server-renders its full
item list into a `<script>AF_initDataCallback(...)</script>` JSON blob
(the same mechanism most Google web apps use), so `downloader/album_scraper.py`
just does one plain HTTP GET and parses that -- confirmed against a real,
working reference scraper (see that file's docstring), not guessed. That
means no Playwright/Chromium dependency (~300MB avoided) and no separate
browser-install step.

**Uploader attribution is best-effort and may not be available at all.** The
item data this lightweight fetch reads doesn't include a contributor field
in the reference shape it was checked against, and it isn't documented or
guaranteed for anonymous viewers of a public album regardless. If the app
can't find it for anything in the album, files go straight into
`Downloads/<Album>/` with no fake "Unknown" folder; if it's found for some
items but not others, the rest land in `Downloads/<Album>/Unknown Uploader/`.
The download screen tells you how many items it actually found a name for.

## Setup (development)

```bash
python3 -m venv .venv
source .venv/bin/activate          # .venv\Scripts\activate on Windows
pip install -e ".[dev]"

# Vendors czkawka_cli so you don't need it installed separately:
python packaging/fetch_czkawka.py       # fetches for your current OS
# or: python packaging/fetch_czkawka.py --all

python -m gphotos_dedup.app
```

Run the tests with `pytest`.

## Building a standalone package

The packaged app bundles its own `czkawka_cli` binary, so end users don't
need to install anything else themselves (no bundled browser either -- the
album downloader is plain HTTP).

```bash
python packaging/fetch_czkawka.py --os linux   # or --os windows, on that OS
pyinstaller packaging/linux/gphotos_dedup.spec     # -> dist/gphotos-dedup/
# on Windows: pyinstaller packaging\windows\gphotos_dedup.spec
```

A Fedora `.rpm` can be built directly from that PyInstaller output --
see `packaging/rpm/README.md`.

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
- **The album-page scraper and uploader detection (`downloader/album_scraper.py`
  and `uploader_detect.py`) HAVE now been run against a real Google Photos
  share link**, a 300-item album: item extraction, album naming, and
  uploader attribution all confirmed working, matching 300/300 items to
  their real uploader (all 5 of the album's contributors correctly
  resolved). Uploader names come from a contributor directory embedded in
  the same page-data block as the album name/id, keyed to each item via a
  back-reference in its raw tuple -- see `uploader_detect.py`'s docstring
  for the confirmed shapes. `tests/test_album_scraper.py` and
  `tests/test_uploader_detect.py` mirror these real shapes, and the
  bracket-matching JSON extractor was specifically written to handle real
  (nested-array) data correctly rather than a simplified test shape. Only
  one real album has been checked, so the contributor/item matching is
  content-based (not hard-coded to the exact indices seen there) to stay
  resilient to layout differences in other albums. What's still unverified:
  whether Google always embeds every item up front or paginates very large
  albums client-side (see the module docstring) -- this album's 300 items
  don't tell us anything about a much larger one.
- **The Fedora RPM has been installed and tested on a real Fedora system as
  of 0.1.1** -- the 0.1.0 RPM failed to install outright there (rpmbuild's
  automatic dependency scanner mishandling PyInstaller's bundled libraries,
  plus the build unnecessarily bundling PySide6's entire Qt6 install
  including WebEngine/Chromium). See `packaging/rpm/README.md` for the
  root cause and fix; `rpm -i --test` now resolves cleanly.
- **The Windows build has not been produced or run** -- everything was
  built and tested on Linux. `packaging/windows/gphotos_dedup.spec` should
  work the same way `pyinstaller` specs normally do cross-platform (i.e.
  it must be *run* on Windows to produce a Windows build), but that step
  itself hasn't been exercised.
- The GUI (splitter, thumbnail selection, pinned largest-file details
  panel, delete-to-trash flow) was exercised end-to-end with synthetic
  image files under Qt's offscreen platform, not manually clicked through
  on a real screen.
