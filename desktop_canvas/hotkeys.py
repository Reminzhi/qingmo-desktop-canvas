"""Windows global hotkey registration through RegisterHotKey."""

from __future__ import annotations

import ctypes
from ctypes import wintypes
from typing import Callable

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication, QWidget

from .i18n import tr
from .shortcuts import HotkeySpec


WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000


class _HotkeyHost(QWidget):
    """Hidden native window which receives WM_HOTKEY messages."""


class HotkeyManager(QObject):
    activated = Signal(str)

    _HOTKEY_IDS = {"canvas": 0x514D, "mode": 0x514E}

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._host = _HotkeyHost()
        self._host.setWindowFlags(Qt.WindowType.Tool)
        self._host.setObjectName("qingmo-hotkey-host")
        self._host_handle = int(self._host.winId())
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        self._user32.RegisterHotKey.restype = wintypes.BOOL
        self._user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        self._user32.UnregisterHotKey.restype = wintypes.BOOL

        self._filter = _NativeHotkeyFilter(self._on_hotkey)
        app = QApplication.instance()
        if app is not None:
            app.installNativeEventFilter(self._filter)

        self._current: dict[str, HotkeySpec] = {}
        self._registered_ids: set[int] = set()

    def _on_hotkey(self, hotkey_id: int) -> None:
        for action, candidate_id in self._HOTKEY_IDS.items():
            if candidate_id == hotkey_id:
                self.activated.emit(action)
                return

    def update(self, bindings: dict[str, HotkeySpec]) -> tuple[bool, str]:
        unknown = set(bindings) - set(self._HOTKEY_IDS)
        if unknown:
            return False, tr("hotkey.unknown", actions=", ".join(sorted(unknown)))

        normalized = {action: spec for action, spec in bindings.items()}
        texts = [spec.text() for spec in normalized.values()]
        if len(texts) != len(set(texts)):
            return False, tr("hotkey.duplicate")

        old = dict(self._current)
        self._unregister_all()

        registered: set[int] = set()
        for action, spec in normalized.items():
            hotkey_id = self._HOTKEY_IDS[action]
            ok = self._user32.RegisterHotKey(
                self._host_handle,
                hotkey_id,
                spec.windows_modifiers | MOD_NOREPEAT,
                spec.virtual_key,
            )
            if not ok:
                error = ctypes.get_last_error()
                for registered_id in registered:
                    self._user32.UnregisterHotKey(self._host_handle, registered_id)
                rollback_ok = True
                for old_action, old_spec in old.items():
                    if not self._user32.RegisterHotKey(
                        self._host_handle,
                        self._HOTKEY_IDS[old_action],
                        old_spec.windows_modifiers | MOD_NOREPEAT,
                        old_spec.virtual_key,
                    ):
                        rollback_ok = False
                self._current = old if rollback_ok else {}
                self._registered_ids = set(self._HOTKEY_IDS[a] for a in self._current)
                reason = ctypes.FormatError(error).strip() if error else tr("hotkey.occupied")
                return False, tr("hotkey.register_failed", hotkey=spec.text(), reason=reason)
            registered.add(hotkey_id)

        self._current = normalized
        self._registered_ids = registered
        return True, ""

    def _unregister_all(self) -> None:
        for hotkey_id in list(self._registered_ids):
            self._user32.UnregisterHotKey(self._host_handle, hotkey_id)
        self._registered_ids.clear()

    def close(self) -> None:
        self._unregister_all()
        app = QApplication.instance()
        if app is not None:
            app.removeNativeEventFilter(self._filter)
        self._host.deleteLater()


class _NativeHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback: Callable[[int], None]) -> None:
        super().__init__()
        self._callback = callback

    def nativeEventFilter(self, event_type, message):
        try:
            event_bytes = bytes(event_type)
        except (TypeError, ValueError):
            event_bytes = b""
        if event_bytes in (b"windows_generic_MSG", b"windows_dispatcher_MSG"):
            try:
                msg = wintypes.MSG.from_address(int(message))
            except (TypeError, ValueError):
                return False, 0
            if msg.message == WM_HOTKEY:
                hotkey_id = int(msg.wParam)
                QTimer.singleShot(0, lambda: self._callback(hotkey_id))
                return True, 0
        return False, 0

