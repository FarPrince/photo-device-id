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
libraries themselves). The bundled libraries' own SONAMEs are
auto-`Provides:`'d by rpmbuild, so those resolve against files inside this
same package rather than needing anything external.

`ffmpeg` is a `Recommends:`, not a hard `Requires:` -- it isn't in Fedora's
official repos (patent-encumbered codecs), so a hard dependency on it would
break `dnf install` on a stock system without RPM Fusion enabled. It's
needed for both this app's own video preview and for czkawka's
similar-videos scan; Fedora's official `ffmpeg-free` covers a good chunk of
that without needing RPM Fusion at all.

## What's verified vs. not

Built and installed (`rpm -i --root=<fake root>`) successfully in this
project's Ubuntu-based dev sandbox, including running the extracted
`czkawka_cli` binary and confirming the desktop file/launcher/file
permissions land correctly. **Not yet installed on a real Fedora system**
-- if `dnf install` complains about a missing dependency, that's the
authoritative answer over anything guessed here; add it to `Requires:` and
rebuild.

## Automated releases

`.github/workflows/release.yml` builds this RPM (and a Windows zip) and
attaches them to a GitHub Release automatically when a `v*` tag is pushed:

```bash
git tag v0.1.0
git push origin v0.1.0
```
