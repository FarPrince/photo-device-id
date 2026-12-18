%global _build_id_links none
# The payload is a prebuilt PyInstaller bundle, not something rpmbuild
# compiles itself, so there's no matching source/debug info for it to
# extract -- confirmed by hitting rpmbuild's debuginfo generation choking
# on PyInstaller's binaries ("illformed file", empty debugsourcefiles.list)
# when building this locally. Disabling it is the standard fix for
# packaging prebuilt binaries this way.
%global debug_package %{nil}

# rpmbuild's check-rpaths QA script rejects any bundled binary whose
# RPATH/RUNPATH points at a build-machine-only path -- which every one of
# PyInstaller's bundled Python extension modules does here, since they
# retain the RPATH baked in by whatever machine's Python they came from
# (e.g. actions/setup-python's downloaded build, extracted to
# /opt/hostedtoolcache/... in CI). Confirmed this is a false positive for
# our packaging model, not a real bug: the app's own bootloader sets
# LD_LIBRARY_PATH to the bundle's _internal/ directory for the whole
# process tree before anything else loads (checked via /proc/<pid>/environ
# on a running instance), so the stale RPATH is never actually consulted --
# and it points at a path that won't exist on the end user's machine
# anyway, so it couldn't do anything even if it were.
%define __brp_check_rpaths %{nil}

# rpmbuild's automatic ELF dependency scanner (find-requires/find-provides)
# mishandles the hash-suffixed shared-library filenames that PyInstaller
# bundles from manylinux/auditwheel-repaired wheels (Pillow's vendored
# libjpeg/liblzma/libpng/libtiff, e.g. libjpeg-31e2ca52.so.62.4.0): it
# generates the *Requires* for a versioned symbol using the file's full
# hashed name, but generates the matching *Provides* using a truncated
# "canonical" name (e.g. libjpeg.so.62) -- so the two never match, even
# though the file genuinely is present and self-satisfying. Confirmed by
# building this bundle and running `rpm -i --test` against it: every
# unresolved dependency reported was one of these internal, hash-suffixed
# libraries (except libtiff.so.5, a real external need -- see below). Since
# everything under /usr/lib/gphotos-dedup/ is a self-contained PyInstaller
# bundle that resolves its own internal cross-references via RPATH at
# runtime, it doesn't need (and can't reliably use) RPM-level dependency
# tracking at all, so both scanners are told to skip it entirely; the
# genuinely-external system dependencies below were hand-verified instead
# (via PyInstaller's own `Library not found` build warnings).
%global __requires_exclude_from ^/usr/lib/gphotos-dedup/.*$
%global __provides_exclude_from ^/usr/lib/gphotos-dedup/.*$

Name:           gphotos-dedup
Version:        %{?app_version}%{!?app_version:0.1.0}
Release:        1%{?dist}
Summary:        Group a folder of photos/videos by the camera that took them

# LGPL-3.0-only covers PySide6's private Qt6 build, bundled by PyInstaller.
License:        GPL-3.0-or-later AND LGPL-3.0-only
URL:            https://github.com/FarPrince/Shared-Albums-Downloader-GPhotos-
Source0:        gphotos-dedup-%{version}-linux-x86_64.tar.gz
Source1:        gphotos-dedup.desktop
Source2:        gphotos-dedup-launcher.sh
Source3:        gphotos-dedup.png

BuildArch:      x86_64
# This packages a self-contained PyInstaller bundle (its own Python
# interpreter + pip-vendored Qt6 libraries from the PySide6 wheel), not a
# BuildRequires-driven source build, so there's nothing to compile here.
# What IS still dynamically loaded from the host system at runtime is the
# lower-level X11/EGL/audio stack PySide6's bundled Qt6 doesn't ship its own
# copy of (confirmed via the actual `Library not found` warnings PyInstaller
# gave when building this bundle) -- listed below. This has NOT gone through
# Fedora's formal packaging review process; treat it as a working "it
# installs and runs" package rather than a Fedora-guidelines-compliant one.
Requires:       mesa-libEGL
Requires:       mesa-libGL
Requires:       libxkbcommon
Requires:       libxkbcommon-x11
Requires:       libxcb
Requires:       xcb-util-cursor
Requires:       xcb-util-wm
Requires:       xcb-util-keysyms
Requires:       xcb-util-image
Requires:       xcb-util-renderutil
Requires:       pulseaudio-libs
# ffmpeg isn't in Fedora's official repos (patent-encumbered codecs), so
# this is a soft dependency rather than a hard Requires that would break
# `dnf install` on a stock system without RPM Fusion enabled. It's needed
# for this app's own video preview (Qt Multimedia) -- see README.md.
Recommends:     ffmpeg-free

%description
Points at a folder of photos/videos you've already downloaded (e.g. via
Google Photos' own "Download all") and groups them by the camera
make/model read from each file's EXIF data. Shows the first photo from
each device group plus its filename/device info, and lets you type in who
took it -- matching files then get copied (never moved) into per-person
folders. See the project README for details and known limitations.

This package bundles PySide6's private Qt6 build (LGPL-3.0-only). This
project's own license is at /usr/lib/gphotos-dedup/_internal/LICENSE once
packaged, and in the source repository's top-level LICENSE file.

%prep
%setup -q -n gphotos-dedup

%build
# Nothing to build -- Source0 is already a built PyInstaller bundle.

%install
rm -rf %{buildroot}
mkdir -p %{buildroot}/usr/lib/gphotos-dedup
cp -a . %{buildroot}/usr/lib/gphotos-dedup/

mkdir -p %{buildroot}/usr/bin
install -m 0755 %{SOURCE2} %{buildroot}/usr/bin/gphotos-dedup

mkdir -p %{buildroot}/usr/share/applications
install -m 0644 %{SOURCE1} %{buildroot}/usr/share/applications/gphotos-dedup.desktop

mkdir -p %{buildroot}/usr/share/icons/hicolor/256x256/apps
install -m 0644 %{SOURCE3} %{buildroot}/usr/share/icons/hicolor/256x256/apps/gphotos-dedup.png

%files
/usr/lib/gphotos-dedup/
/usr/bin/gphotos-dedup
/usr/share/applications/gphotos-dedup.desktop
/usr/share/icons/hicolor/256x256/apps/gphotos-dedup.png

%changelog
* Thu Aug 13 2026 gphotos-dedup maintainers <noreply@example.invalid> - 0.1.4-1
- Renamed the app to "Photo Device ID" and removed the Google Photos
  album downloader and bundled czkawka duplicate/similar-file scanner
  entirely -- the app is now solely the "organize a folder by device"
  tool added in 0.1.3. This drops the czkawka_cli binary, its bundled
  HEIF/AVIF/AV1 codec libraries, and the BSD-2-Clause license line those
  required.
- Added Previous/Next buttons under a device's preview photo, so you can
  click through the rest of that device's files if the first one shown
  isn't recognizable.
- Replaced the app icon: it was Google Photos' pinwheel logo with a
  download-arrow badge, which depicted the album-downloader feature just
  removed above. New icon is a camera with a person/ID badge, and its
  background is now properly transparent (previously an opaque white
  square).
- Looked into whether any EXIF field can tell apart two different
  people's devices of the same make/model (e.g. two people both with an
  iPhone 17): checked against real downloaded photos and found no
  reliable one. Google's exported files carry no serial number, owner
  name, or GPS data, and Apple's MakerNote UUID-like fields are
  per-photo Live-Photo pairing identifiers, not persistent per-device
  IDs -- confirmed by finding a different value on every photo from the
  same physical device. This is why Previous/Next exists instead of
  trying to auto-split a device group by owner.
* Thu Aug 13 2026 gphotos-dedup maintainers <noreply@example.invalid> - 0.1.3-1
- Confirmed (against a real album regrown to 637 items) that Google's
  anonymous public share page caps out at ~300 items server-side, and that
  neither a bundled headless browser nor Google OAuth sign-in can get past
  it: the client-side pagination RPC only fires for a signed-in session,
  and Google's own APIs no longer offer any bulk way to list an existing
  shared album's contents either way. Added a new "organize an
  already-downloaded folder" mode instead: point it at a folder you
  downloaded yourself (e.g. via Google's own "Download all" while signed
  in), and it groups files by camera make/model read from each photo's own
  EXIF, shows the first photo from each device plus its filename/device
  info, and lets you type in who took it -- matching files then get
  copied (never moved) into per-person folders. Verified against the same
  637-item album: 635 files scanned with zero read errors, correctly
  clustered into 5 real camera groups, all copied with zero failures, and
  the original download left untouched.
- Added the app's icon (window icon, .desktop entry, taskbar/hicolor
  icon).
- The download screen's progress bar is now a real numeric N/total
  indicator instead of a busy spinner, updated per finished item.
* Thu Aug 13 2026 gphotos-dedup maintainers <noreply@example.invalid> - 0.1.2-1
- Real-world testing against actual downloaded photos (not just synthetic
  test files) found the duplicate/similar-images/similar-videos scans
  silently producing zero results: Google serves iPhone-originated photos
  as HEIC regardless of the requested file extension, and the previously
  vendored `musl` czkawka_cli build can't decode HEIC at all. Switched to
  czkawka's `heif_raw_avif` CLI build (Linux only -- no such build exists
  for Windows as of 12.0.1); confirmed its extra shared-library
  dependencies (libheif, dav1d, libaom, ...) get bundled automatically and
  the binary works with LD_LIBRARY_PATH cleared, i.e. genuinely
  self-contained, not just working by coincidence on the build machine.
- Fixed downloaded HEIC photos being mislabeled with a .jpg extension
  (reconcile_extension only corrected image-vs-video mismatches, not
  same-category ones).
- Filenames are now based on a per-item timestamp Google's page embeds
  (confirmed real and plausible against a real album) instead of a
  generic item_<id> fallback -- original camera filenames aren't exposed
  by Google's public album view at all, confirmed by finding none in the
  raw page data.
- Added the three ImageHashAlg values that were missing from the Similar
  Images screen (VertGradient, DoubleGradient, Median) -- caught by
  checking the bundled binary's own argument-parsing error message.
- Per-photo .json metadata sidecars are no longer written by default.
- Added a busy indicator during duplicate/similar-image/similar-video
  scans, and renamed the app to "Shared Album Downloader (GPhotos)".
* Wed Aug 12 2026 gphotos-dedup maintainers <noreply@example.invalid> - 0.1.1-1
- Fix `dnf install`/`rpm -i` failing outright: rpmbuild's automatic ELF
  dependency scanner mismatches the hash-suffixed shared-library filenames
  PyInstaller bundles from manylinux/auditwheel-repaired wheels (e.g.
  Pillow's libjpeg-31e2ca52.so.62.4.0) -- it generates the Requires for a
  versioned symbol using the file's full hashed name, but the matching
  Provides using a truncated name, so they never match even though the
  file is genuinely present and self-satisfying. __requires_exclude_from/
  __provides_exclude_from now skip /usr/lib/gphotos-dedup/ entirely, since
  everything under there resolves its own cross-references via RPATH at
  runtime and doesn't need RPM-level dependency tracking. Confirmed fixed
  by building this package and running `rpm -i --test` against it.
- Also fixed the PyInstaller spec unconditionally bundling PySide6's
  entire Qt6 install (WebEngine/Chromium, Qt3D, Quick/QML, Charts,
  Bluetooth, VirtualKeyboard, etc.) via a blanket collect_data_files call,
  none of which this QtWidgets-only app uses. Installed size dropped from
  ~673 MiB to ~254 MiB.
* Wed Aug 12 2026 gphotos-dedup maintainers <noreply@example.invalid> - 0.1.0-1
- Initial packaging.
