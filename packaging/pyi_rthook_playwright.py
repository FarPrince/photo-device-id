# PyInstaller runtime hook: point Playwright at the Chromium build bundled
# into this package instead of the (nonexistent, on an end-user machine)
# default ~/.cache/ms-playwright.
import sys
from pathlib import Path

if getattr(sys, "frozen", False):
    import os

    bundle_dir = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(bundle_dir / "playwright_browsers")
