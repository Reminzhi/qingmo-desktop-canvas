"""Give the finished executable its proper localized filename."""

from __future__ import annotations

import sys
import hashlib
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
    locked: list[Path] = []
    for old_executable in DIST.glob("*.exe"):
        if old_executable == target:
            continue
        try:
            old_executable.unlink()
            print(f"Removed old executable: {old_executable.name.encode('unicode_escape').decode()}")
        except PermissionError:
            locked.append(old_executable)
    if locked:
        names = ", ".join(item.name.encode("unicode_escape").decode() for item in locked)
        print(f"Skipped running executables: {names}")
    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    (DIST / "SHA256SUMS.txt").write_text(f"{digest}  {target.name}\n", encoding="utf-8")


if __name__ == "__main__":
    main()

