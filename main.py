"""Entry point for 轻墨桌面画布."""

from __future__ import annotations

import ctypes
import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QApplication

from desktop_canvas import APP_ID, __version__
from desktop_canvas.branding import app_icon
from desktop_canvas.controller import AppController
from desktop_canvas.i18n import set_language, tr
from desktop_canvas.settings_store import SettingsStore
from desktop_canvas.single_instance import SingleInstance


def _set_windows_app_id() -> None:
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except (AttributeError, OSError):
        pass


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    _set_windows_app_id()
    app = QApplication(sys.argv)
    set_language(SettingsStore().language)
    app.setApplicationName(tr("app.name"))
    app.setApplicationVersion(__version__)
    app.setOrganizationName("HEGE")
    app.setWindowIcon(app_icon())
    app.setQuitOnLastWindowClosed(False)
    app.setStyle("Fusion")
    app.setFont(QFont("Microsoft YaHei UI", 10))

    instance = SingleInstance("QingMoDesktopCanvas-Session")
    controller: AppController | None = None
    if not instance.acquire():
        return 0

    # Capture the user's real foreground window before creating any tray or
    # overlay windows; it is restored when the canvas switches to pass-through.
    initial_foreground = int(ctypes.windll.user32.GetForegroundWindow() or 0)
    controller = AppController(app, initial_foreground=initial_foreground)
    instance.showRequested.connect(lambda: controller.show_canvas(draw=True))
    controller.start(startup_hidden="--startup" in sys.argv)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())

