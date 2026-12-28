"""Re-inject wheel input so Windows scrolls the real window underneath."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtGui import QWheelEvent


MOUSEEVENTF_WHEEL = 0x0800
MOUSEEVENTF_HWHEEL = 0x01000


class _Win32WheelBackend:
    def __init__(self) -> None:
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.user32.mouse_event.argtypes = [
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            wintypes.DWORD,
            ctypes.c_size_t,
        ]
        self.user32.mouse_event.restype = None

    def inject_wheel(self, vertical_delta: int, horizontal_delta: int) -> bool:
        if vertical_delta:
            self.user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, int(vertical_delta) & 0xFFFFFFFF, 0)
        if horizontal_delta:
            self.user32.mouse_event(MOUSEEVENTF_HWHEEL, 0, 0, int(horizontal_delta) & 0xFFFFFFFF, 0)
        return True


class WheelRouter:
    def __init__(self, backend=None) -> None:
        self._backend = backend or _Win32WheelBackend()

    def forward(self, vertical_delta: int, horizontal_delta: int = 0) -> bool:
        vertical_delta = max(-32640, min(32640, int(vertical_delta)))
        horizontal_delta = max(-32640, min(32640, int(horizontal_delta)))
        if not vertical_delta and not horizontal_delta:
            return False
        return bool(self._backend.inject_wheel(vertical_delta, horizontal_delta))


def wheel_event_values(event: QWheelEvent) -> tuple[int, int, int, int]:
    angle = event.angleDelta()
    vertical = int(angle.y())
    horizontal = int(angle.x())
    pixel = event.pixelDelta()
    pixel_y = int(pixel.y())
    pixel_x = int(pixel.x())
    if not vertical and not horizontal and not event.pixelDelta().isNull():
        vertical = 120 if pixel_y > 0 else (-120 if pixel_y < 0 else 0)
        horizontal = 120 if pixel_x > 0 else (-120 if pixel_x < 0 else 0)
    return vertical, horizontal, pixel_y, pixel_x


def forward_qt_wheel(router: WheelRouter, event: QWheelEvent) -> bool:
    vertical, horizontal, _pixel_y, _pixel_x = wheel_event_values(event)
    return router.forward(vertical, horizontal)

