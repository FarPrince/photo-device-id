# Building the Fedora RPM

```bash
python packaging/fetch_czkawka.py --os linux
pyinstaller packaging/linux/gphotos_dedup.spec
packaging/rpm/build.sh
```

The `.rpm` ends up in `build/rpmbuild/RPMS/x86_64/`.

`build.sh` works on Fedora (`dnf install rpm-build`) and, since it was
developed in an Ubuntu sandbox, on Debian/Ubuntu too (`apt-get install rpm`)
-- `rpmbuild` itself is portable, it doesn't need to run on Fedora to
produce a Fedora-compatible package.

## What's in it

- The PyInstaller `dist/gphotos-dedup/` bundle (self-contained Python +
  PySide6's own private Qt6 build + the vendored `czkawka_cli`), installed
  to `/usr/lib/gphotos-dedup/`.
- A launcher script at `/usr/bin/gphotos-dedup`.
- A desktop entry at `/usr/share/applications/gphotos-dedup.desktop`.

## Runtime dependencies

`gphotos-dedup.spec`'s `Requires:` list was cross-checked against two
sources: the actual `Library not found` warnings PyInstaller printed while
building the bundle (it couldn't find these to copy in *this* build
environment, meaning the target machine needs to provide them), and
`rpmbuild`'s own automatic ELF dependency scan of every `.so` file in the
package (which additionally lists dependencies of PySide6's *bundled* Qt6
libraries themselves).

The bundled libraries' own SONAMEs are **not** auto-`Provides:`'d reliably
by rpmbuild, despite that being the normal expectation -- this was tried
and found broken against a real install (see below), so
`__requires_exclude_from`/`__provides_exclude_from` now tell rpmbuild to
skip scanning `/usr/lib/gphotos-dedup/` entirely. Everything under there
resolves its own cross-references via RPATH at runtime and doesn't need
(and, as it turns out, can't reliably use) RPM-level dependency tracking.

`ffmpeg` is a `Recommends:`, not a hard `Requires:` -- it isn't in Fedora's
official repos (patent-encumbered codecs), so a hard dependency on it would
break `dnf install` on a stock system without RPM Fusion enabled. It's
needed for both this app's own video preview and for czkawka's
similar-videos scan; Fedora's official `ffmpeg-free` covers a good chunk of
that without needing RPM Fusion at all.

## What's verified vs. not

**Installed and tested on a real Fedora system as of 0.1.1** -- the 0.1.0
RPM failed `dnf install`/`rpm -i` outright there with six unresolved
dependencies. Root-caused by rebuilding locally on that same Fedora
machine and running `rpm -i --test` (a dependency-only dry run, no actual
install) against it:

1. **rpmbuild mis-scans hash-suffixed library filenames.** PyInstaller
   bundles manylinux/auditwheel-repaired wheels' vendored libraries under
   hash-suffixed names (e.g. Pillow's own `libjpeg-31e2ca52.so.62.4.0`).
   rpmbuild's automatic dependency generator produces the *Requires* for a
   versioned symbol using the file's full hashed name, but the matching
   *Provides* using a truncated name -- so five of the six failures were
   false positives: the exact file *was* present and self-consistent, rpm's
   own scanner just couldn't see the match. Fixed via the
   `__requires_exclude_from`/`__provides_exclude_from` globals above.
2. **One real external dependency**: Qt's bundled `imageformats/libqtiff.so`
   plugin needs `libtiff.so.5`, an old soname neither this Fedora machine
   nor the GitHub Actions Ubuntu runner actually has (modern distros ship
   `libtiff.so.6`). Excluding it from dependency scanning like the rest
   means the RPM installs fine, but that specific plugin would silently
   fail to load if a target system doesn't happen to have `libtiff.so.5`
   -- Qt handles a missing image-format plugin gracefully (that format
   just isn't available), and TIFF is not a format Google Photos actually
   serves as photo originals, so this was accepted rather than chased
   further.
3. **Unrelated but also fixed while investigating**: `gphotos_dedup.spec`
   was unconditionally bundling PySide6's *entire* Qt6 install via a
   blanket `collect_data_files("PySide6")` call -- WebEngine/Chromium,
   Qt3D, Quick/QML, Charts, Bluetooth, VirtualKeyboard, none of which this
   QtWidgets-only app uses. Removing that call dropped installed size from
   ~673 MiB to ~254 MiB with no loss of functionality (confirmed via the
   same offscreen smoke test CI runs, plus a direct `QPixmap` JPEG-decode
   check).

`rpm -i --test` against the rebuilt 0.1.1 package resolves cleanly with no
unmet dependencies.

## Automated releases

`.github/workflows/release.yml` builds this RPM (and a Windows zip) and
attaches them to a GitHub Release automatically when a `v*` tag is pushed:

```bash
git tag v0.1.0
git push origin v0.1.0
```
