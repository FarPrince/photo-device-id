%global _build_id_links none

Name:           gphotos-dedup
Version:        %{?app_version}%{!?app_version:0.1.0}
Release:        1%{?dist}
Summary:        Download a public Google Photos shared album and de-duplicate it with czkawka

License:        MIT AND LGPL-3.0-only
URL:            https://github.com/FarPrince/Shared-Albums-Downloader-GPhotos-
Source0:        gphotos-dedup-%{version}-linux-x86_64.tar.gz
Source1:        gphotos-dedup.desktop
Source2:        gphotos-dedup-launcher.sh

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
Requires:       libtiff
# ffmpeg isn't in Fedora's official repos (patent-encumbered codecs), so
# this is a soft dependency rather than a hard Requires that would break
# `dnf install` on a stock system without RPM Fusion enabled. It's needed
# for this app's own video preview AND for czkawka's similar-videos scan --
# see README.md.
Recommends:     ffmpeg-free

%description
Downloads every photo/video from a public Google Photos shared-album link
at original quality into Downloads/<Album>/<Uploader>/, then runs a bundled
czkawka_cli through duplicate/similar-image/similar-video scans with a GUI
to review and confirm matches before deleting anything (always to the OS
trash). See the project README for details and known limitations.

This package bundles czkawka_cli (MIT-licensed, see
/usr/lib/gphotos-dedup/_internal/licenses/czkawka_cli/LICENSE_MIT) and
PySide6's private Qt6 build (LGPL-3.0-only). This project's own license is
at /usr/lib/gphotos-dedup/_internal/LICENSE once packaged, and in the
source repository's top-level LICENSE file.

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

%files
/usr/lib/gphotos-dedup/
/usr/bin/gphotos-dedup
/usr/share/applications/gphotos-dedup.desktop

%changelog
* Wed Aug 12 2026 gphotos-dedup maintainers <noreply@example.invalid> - 0.1.0-1
- Initial packaging.
