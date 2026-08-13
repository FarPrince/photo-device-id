#!/bin/bash
# Builds the Fedora RPM from an already-built PyInstaller bundle.
#
# Usage (from the repo root):
#   python packaging/fetch_czkawka.py --os linux
#   pyinstaller packaging/linux/gphotos_dedup.spec
#   packaging/rpm/build.sh
#
# Requires rpmbuild (Fedora: `dnf install rpm-build`; Debian/Ubuntu, e.g. to
# cross-build this on a non-Fedora box like this was developed on:
# `apt-get install rpm`).
set -euo pipefail

repo_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
dist_dir="$repo_root/dist/gphotos-dedup"
version="$(python3 -c "import tomllib; print(tomllib.load(open('$repo_root/pyproject.toml', 'rb'))['project']['version'])")"

if [ ! -d "$dist_dir" ]; then
    echo "error: $dist_dir not found -- run pyinstaller packaging/linux/gphotos_dedup.spec first" >&2
    exit 1
fi

rpmbuild_root="$repo_root/build/rpmbuild"
rm -rf "$rpmbuild_root"
mkdir -p "$rpmbuild_root"/{SOURCES,SPECS,BUILD,RPMS,SRPMS,BUILDROOT}

tarball_root="$repo_root/build/rpm-tarball-root"
rm -rf "$tarball_root"
mkdir -p "$tarball_root/gphotos-dedup"
cp -a "$dist_dir"/. "$tarball_root/gphotos-dedup/"

tarball="$rpmbuild_root/SOURCES/gphotos-dedup-${version}-linux-x86_64.tar.gz"
tar -C "$tarball_root" -czf "$tarball" gphotos-dedup

cp "$repo_root/packaging/rpm/gphotos-dedup.desktop" "$rpmbuild_root/SOURCES/"
cp "$repo_root/packaging/rpm/gphotos-dedup-launcher.sh" "$rpmbuild_root/SOURCES/"
cp "$repo_root/packaging/icons/gphotos-dedup.png" "$rpmbuild_root/SOURCES/"

rpmbuild \
    --define "_topdir $rpmbuild_root" \
    --define "app_version $version" \
    -bb "$repo_root/packaging/rpm/gphotos-dedup.spec"

echo
echo "Built:"
find "$rpmbuild_root/RPMS" -name "*.rpm"
