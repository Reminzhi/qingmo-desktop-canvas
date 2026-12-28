"""Application controller connecting canvas, toolbar, tray, settings and hotkeys."""

from __future__ import annotations

import ctypes

from PySide6.QtCore import QObject, QPoint, QTimer, Qt
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from .autostart import is_auto_start_enabled, set_auto_start
from .branding import app_icon
from .hotkeys import HotkeyManager
from .i18n import tr
from .ink_canvas import InkCanvas
from .settings_dialog import SettingsDialog
from .settings_store import SettingsStore
from .shortcuts import HotkeySpec
from .toolbar import ToolbarWindow


class AppController(QObject):
    def __init__(self, app: QApplication, initial_foreground: int = 0) -> None:
        super().__init__(app)
        self.app = app
        self.settings = SettingsStore()
        self._visible = False
        self._drawing = True
        self._settings_dialog: SettingsDialog | None = None
        self._return_handle = initial_foreground
        self._initial_foreground_pending = bool(initial_foreground)
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.GetForegroundWindow.restype = ctypes.c_void_p
        self._user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
        self._user32.SetForegroundWindow.restype = ctypes.c_bool
        self._user32.IsWindow.argtypes = [ctypes.c_void_p]
        self._user32.IsWindow.restype = ctypes.c_bool
        self._user32.SetWindowPos.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
        ]
        self._user32.SetWindowPos.restype = ctypes.c_bool

        self.canvas = InkCanvas()
        self.canvas.set_pen_style(self.settings.pen_color, self.settings.pen_width)
        self.canvas.set_follow_wheel_scroll(self.settings.follow_wheel_scroll)
        self.toolbar = ToolbarWindow(self.settings.pen_color, self.settings.pen_width)
        self.toolbar.set_mode_hotkey(self.settings.mode_hotkey)
        self.toolbar.restore_or_place(self.settings.toolbar_position)

        self.canvas.historyChanged.connect(self.toolbar.update_history)
        self.canvas.browseRequested.connect(lambda: self.set_drawing(False))
        self.toolbar.modeToggleRequested.connect(self.toggle_mode)
        self.toolbar.undoRequested.connect(self.canvas.undo)
        self.toolbar.redoRequested.connect(self.canvas.redo)
        self.toolbar.clearRequested.connect(self.canvas.clear)
        self.toolbar.rectEraseToggled.connect(self.canvas.set_rectangle_erase_mode)
        self.toolbar.colorChanged.connect(self._color_changed)
        self.toolbar.widthChanged.connect(self._width_changed)
        self.toolbar.settingsRequested.connect(self._queue_settings)
        self.toolbar.hideRequested.connect(self.hide_canvas)
        self.toolbar.positionCommitted.connect(self._save_toolbar_position)
        self.toolbar.drag_handle.dragStarted.connect(self._capture_foreground_if_browse)

        self.hotkeys = HotkeyManager(self)
        self.hotkeys.activated.connect(self._hotkey_activated)

        self.tray = QSystemTrayIcon(app_icon(), self)
        self.tray.setToolTip(tr("app.name"))
        self._tray_menu = QMenu()
        self._tray_menu.setStyleSheet(
            "QMenu { background: white; color: #243047; border: 1px solid #D9E0EB; padding: 6px; }"
            "QMenu::item { padding: 8px 30px 8px 14px; border-radius: 6px; }"
            "QMenu::item:selected { background: #EAF3FF; color: #0D63D8; }"
            "QMenu::separator { height: 1px; background: #E7EBF1; margin: 5px 8px; }"
        )
        self._toggle_action = QAction(tr("tray.hide"), self)
        self._toggle_action.triggered.connect(self._toggle_visibility)
        self._mode_action = QAction(tr("tray.mode_browse"), self)
        self._mode_action.triggered.connect(self.toggle_mode)
        settings_action = QAction(tr("tray.settings"), self)
        settings_action.triggered.connect(self._queue_settings)
        quit_action = QAction(tr("tray.quit"), self)
        quit_action.triggered.connect(self.quit_app)
        self._tray_menu.addAction(self._toggle_action)
        self._tray_menu.addAction(self._mode_action)
        self._tray_menu.addSeparator()
        self._tray_menu.addAction(settings_action)
        self._tray_menu.addAction(quit_action)
        self.tray.setContextMenu(self._tray_menu)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _initial_bindings(self) -> dict[str, HotkeySpec]:
        return {
            "canvas": HotkeySpec.parse(self.settings.canvas_hotkey),
            "mode": HotkeySpec.parse(self.settings.mode_hotkey),
        }

    def start(self, startup_hidden: bool = False) -> None:
        ok, error = self.hotkeys.update(self._initial_bindings())
        if not ok:
            self._notify_hotkey_problem(error)
            self.show_canvas(draw=True)
            return
        if not startup_hidden:
            self.show_canvas(draw=True)
        self._update_tray_texts()

    def _notify_hotkey_problem(self, message: str) -> None:
        if self.tray.supportsMessages():
            self.tray.showMessage(tr("message.hotkey_failed"), message, QSystemTrayIcon.MessageIcon.Warning, 7000)
        QMessageBox.warning(
            None,
            tr("message.hotkey_failed"),
            message + "\n\n" + tr("message.hotkey_failed_help"),
        )

    def _hotkey_activated(self, action: str) -> None:
        if action == "canvas":
            self._toggle_visibility()
        elif action == "mode":
            self.toggle_mode()

    def _toggle_visibility(self) -> None:
        if self._visible:
            self.hide_canvas()
        else:
            self.show_canvas(draw=True)

    def _capture_underlying_window(self) -> None:
        if self._initial_foreground_pending:
            self._initial_foreground_pending = False
            return
        handle = int(self._user32.GetForegroundWindow() or 0)
        own_handles = {int(self.canvas.winId()), int(self.toolbar.winId())}
        if self._settings_dialog is not None:
            own_handles.add(int(self._settings_dialog.winId()))
        if handle and handle not in own_handles:
            self._return_handle = handle

    def _restore_underlying_window(self) -> None:
        self._initial_foreground_pending = False
        handle = self._return_handle
        if handle and self._user32.IsWindow(handle) and handle != int(self.canvas.winId()):
            self._user32.SetForegroundWindow(handle)

    def _raise_toolbar_without_activation(self) -> None:
        """Place the palette above the canvas while keeping keyboard focus on it."""
        hwnd_topmost = ctypes.c_void_p(-1 & ((1 << (ctypes.sizeof(ctypes.c_void_p) * 8)) - 1))
        flags = 0x0001 | 0x0002 | 0x0010 | 0x0040  # NOSIZE | NOMOVE | NOACTIVATE | SHOWWINDOW
        self._user32.SetWindowPos(int(self.toolbar.winId()), hwnd_topmost, 0, 0, 0, 0, flags)

    def _capture_foreground_if_browse(self) -> None:
        if self._visible and not self._drawing:
            self._capture_underlying_window()

    def show_canvas(self, draw: bool = True) -> None:
        if not self._visible:
            if draw:
                self._capture_underlying_window()
            self._visible = True
            self._drawing = draw
            self.toolbar.restore_or_place(self.settings.toolbar_position)
            self.toolbar.set_mode(draw)
            self.canvas.show_in_mode(draw)
            self.toolbar.show()
            self._raise_toolbar_without_activation()
            self._update_tray_texts()
            return
        self.set_drawing(draw)

    def hide_canvas(self) -> None:
        if not self._visible:
            return
        self.toolbar.hide()
        self.canvas.hide()
        self._visible = False
        self._restore_underlying_window()
        self._update_tray_texts()

    def set_drawing(self, drawing: bool) -> None:
        if not self._visible:
            self.show_canvas(draw=drawing)
            return
        if drawing == self._drawing:
            if drawing:
                self.canvas.show_in_mode(True)
                self._raise_toolbar_without_activation()
            return
        self._drawing = drawing
        self.toolbar.set_mode(drawing)
        if drawing:
            self._capture_underlying_window()
            self.canvas.show_in_mode(True)
            self._raise_toolbar_without_activation()
        else:
            self.canvas.show_in_mode(False)
            self._restore_underlying_window()
            self.toolbar.show()
            self._raise_toolbar_without_activation()
        self._update_tray_texts()

    def toggle_mode(self) -> None:
        if not self._visible:
            self.show_canvas(draw=True)
        else:
            self.set_drawing(not self._drawing)

    def _update_tray_texts(self) -> None:
        self._toggle_action.setText(tr("tray.hide") if self._visible else tr("tray.show"))
        self._mode_action.setText(tr("tray.mode_browse") if self._drawing else tr("tray.mode_draw"))
        hotkey = self.settings.canvas_hotkey
        self.tray.setToolTip(tr("tray.tooltip", app=tr("app.name"), hotkey=hotkey))

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._toggle_visibility()
        elif reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.show_canvas(draw=True)

    def _color_changed(self, color: QColor) -> None:
        self.canvas.set_pen_style(color, self.settings.pen_width)
        self.settings.pen_color = color
        self.settings.sync()

    def _width_changed(self, width: float) -> None:
        self.canvas.set_pen_style(self.settings.pen_color, width)
        self.settings.pen_width = width
        self.settings.sync()

    def _save_toolbar_position(self, position: QPoint) -> None:
        self.settings.toolbar_position = position
        self.settings.sync()

    def _apply_hotkeys(self, bindings: dict[str, HotkeySpec]) -> tuple[bool, str]:
        ok, message = self.hotkeys.update(bindings)
        if not ok:
            return False, message
        self.settings.canvas_hotkey = bindings["canvas"].text()
        self.settings.mode_hotkey = bindings["mode"].text()
        self.settings.sync()
        self.toolbar.set_mode_hotkey(bindings["mode"].text())
        self._update_tray_texts()
        return True, ""

    def _queue_settings(self) -> None:
        # Defer modal windows until the originating mouse release has finished;
        # this keeps the dialog visible when launched from the floating palette.
        QTimer.singleShot(120, self.open_settings)

    def open_settings(self) -> None:
        if self._settings_dialog is not None:
            self._settings_dialog.show()
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
            return
        dialog = SettingsDialog(
            self.settings.canvas_hotkey,
            self.settings.mode_hotkey,
            is_auto_start_enabled(),
            self.settings.language,
            self.settings.follow_wheel_scroll,
            self._apply_hotkeys,
            self.toolbar,
        )
        self._settings_dialog = dialog
        dialog.finished.connect(self._settings_finished)
        dialog.show()

    def _settings_finished(self, result: int) -> None:
        dialog = self._settings_dialog
        if dialog is None:
            return
        accepted = result == SettingsDialog.DialogCode.Accepted
        values = dialog.values() if accepted else None
        self._settings_dialog = None
        dialog.deleteLater()
        if values is not None:
            _canvas, _mode, auto_start, language, follow_wheel_scroll = values
            old_language = self.settings.language
            self.settings.language = language
            self.settings.follow_wheel_scroll = follow_wheel_scroll
            self.settings.sync()
            self.canvas.set_follow_wheel_scroll(follow_wheel_scroll)
            ok, message = set_auto_start(auto_start)
            if not ok:
                QTimer.singleShot(
                    0,
                    lambda: QMessageBox.warning(None, tr("message.autostart_failed"), message),
                )
            if language != old_language:
                QTimer.singleShot(
                    0,
                    lambda: QMessageBox.information(
                        None,
                        tr("app.settings_title"),
                        tr("settings.language_saved"),
                    ),
                )

    def quit_app(self) -> None:
        self.hotkeys.close()
        self.toolbar.hide()
        self.canvas.hide()
        self.tray.hide()
        self.app.quit()

