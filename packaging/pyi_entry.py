# PyInstaller entry point.
#
# app.py uses relative imports (it's a normal package module, run elsewhere
# via `python -m gphotos_dedup.app`), but PyInstaller's Analysis script is
# executed as `__main__` directly, which breaks relative imports. This tiny
# script is the Analysis entry point instead, importing gphotos_dedup as a
# real package (src/ is on pathex) so app.py's relative imports work.
import sys

from gphotos_dedup.app import main

if __name__ == "__main__":
    sys.exit(main())
