"""Give the finished executable its proper localized filename."""

from __future__ import annotations

import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from desktop_canvas import __version__  # noqa: E402

DIST = ROOT / "dist"
SOURCE = DIST / "QingMoDesktopCanvas.exe"
TARGET = DIST / f"\u8f7b\u58a8\u684c\u9762\u753b\u5e03-{__version__}.exe"


def main() -> None:
    if not SOURCE.exists():
        raise FileNotFoundError(f"Missing build output: {SOURCE}")
    target = TARGET
    if target.exists():
        target.unlink()
    SOURCE.replace(target)
    print(f"Executable ready: {target.name.encode('unicode_escape').decode()} ({target.stat().st_size} bytes)")


if __name__ == "__main__":
    main()

