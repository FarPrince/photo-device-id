#!/bin/sh
# Thin wrapper so /usr/bin/gphotos-dedup is a plain executable script (not a
# symlink) pointing at the real PyInstaller onedir bundle, which needs its
# _internal/ directory alongside the real binary to find its bundled
# libraries -- a wrapper avoids any ambiguity a symlink could introduce.
exec /usr/lib/gphotos-dedup/gphotos-dedup "$@"
