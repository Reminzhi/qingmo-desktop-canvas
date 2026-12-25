"""Generate the multi-resolution Windows application icon."""

from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image
from PySide6.QtWidgets import QApplication

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from desktop_canvas.branding import make_icon_pixmap  # noqa: E402


def main() -> None:
    app = QApplication(sys.argv)
    output_dir = ROOT / "assets"
    output_dir.mkdir(parents=True, exist_ok=True)
    source = output_dir / "app_512.png"
    pixmap = make_icon_pixmap(512)
    if not pixmap.save(str(source), "PNG"):
        raise RuntimeError("无法生成应用图标")
    image = Image.open(source).convert("RGBA")
    image.save(
        output_dir / "app.ico",
        format="ICO",
        sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    app.quit()
    print(output_dir / "app.ico")


if __name__ == "__main__":
    main()

