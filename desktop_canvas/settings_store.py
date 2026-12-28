"""Persistent user preferences."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QSettings
from PySide6.QtGui import QColor

from .i18n import DEFAULT_LANGUAGE, normalize_language
from .shortcuts import DEFAULT_CANVAS_HOTKEY, DEFAULT_MODE_HOTKEY, HotkeySpec


class SettingsStore:
    def __init__(self, settings: QSettings | None = None) -> None:
        self._settings = settings or QSettings("HEGE", "QingMoDesktopCanvas")

    @property
    def canvas_hotkey(self) -> str:
        value = str(self._settings.value("hotkeys/canvas", DEFAULT_CANVAS_HOTKEY))
        try:
            return HotkeySpec.parse(value).text()
        except ValueError:
            return DEFAULT_CANVAS_HOTKEY

    @canvas_hotkey.setter
    def canvas_hotkey(self, value: str) -> None:
        self._settings.setValue("hotkeys/canvas", HotkeySpec.parse(value).text())

    @property
    def mode_hotkey(self) -> str:
        value = str(self._settings.value("hotkeys/mode", DEFAULT_MODE_HOTKEY))
        try:
            return HotkeySpec.parse(value).text()
        except ValueError:
            return DEFAULT_MODE_HOTKEY

    @mode_hotkey.setter
    def mode_hotkey(self, value: str) -> None:
        self._settings.setValue("hotkeys/mode", HotkeySpec.parse(value).text())

    @property
    def pen_color(self) -> QColor:
        color = QColor(str(self._settings.value("pen/color", "#1677FF")))
        if not color.isValid():
            color = QColor("#1677FF")
        color.setAlpha(255)
        return color

    @pen_color.setter
    def pen_color(self, color: QColor) -> None:
        color = QColor(color)
        color.setAlpha(255)
        self._settings.setValue("pen/color", color.name(QColor.NameFormat.HexRgb))

    @property
    def pen_width(self) -> float:
        try:
            width = float(self._settings.value("pen/width_v2", 3.0))
        except (TypeError, ValueError):
            width = 3.0
        return max(1.2, min(12.0, width))

    @pen_width.setter
    def pen_width(self, width: float) -> None:
        self._settings.setValue("pen/width_v2", max(1.2, min(12.0, float(width))))

    @property
    def toolbar_position(self) -> QPoint | None:
        value = self._settings.value("toolbar/position")
        if isinstance(value, QPoint):
            return value
        return None

    @toolbar_position.setter
    def toolbar_position(self, position: QPoint) -> None:
        self._settings.setValue("toolbar/position", position)

    @property
    def language(self) -> str:
        return normalize_language(str(self._settings.value("ui/language", DEFAULT_LANGUAGE)))

    @language.setter
    def language(self, value: str) -> None:
        self._settings.setValue("ui/language", normalize_language(value))

    @property
    def follow_wheel_scroll(self) -> bool:
        value = self._settings.value("canvas/follow_wheel_scroll", False)
        if isinstance(value, bool):
            return value
        return str(value).strip().lower() in {"1", "true", "yes", "on"}

    @follow_wheel_scroll.setter
    def follow_wheel_scroll(self, value: bool) -> None:
        self._settings.setValue("canvas/follow_wheel_scroll", bool(value))

    def sync(self) -> None:
        self._settings.sync()

