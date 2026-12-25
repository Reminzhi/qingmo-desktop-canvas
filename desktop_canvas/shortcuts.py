"""Keyboard shortcut parsing and Qt-to-Windows key conversion."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt

from .i18n import tr


MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008


_SPECIAL_KEYS: tuple[tuple[Qt.Key, str, int], ...] = (
    (Qt.Key.Key_Space, "Space", 0x20),
    (Qt.Key.Key_Tab, "Tab", 0x09),
    (Qt.Key.Key_Insert, "Insert", 0x2D),
    (Qt.Key.Key_Delete, "Delete", 0x2E),
    (Qt.Key.Key_Home, "Home", 0x24),
    (Qt.Key.Key_End, "End", 0x23),
    (Qt.Key.Key_PageUp, "PageUp", 0x21),
    (Qt.Key.Key_PageDown, "PageDown", 0x22),
    (Qt.Key.Key_Up, "Up", 0x26),
    (Qt.Key.Key_Down, "Down", 0x28),
    (Qt.Key.Key_Left, "Left", 0x25),
    (Qt.Key.Key_Right, "Right", 0x27),
    (Qt.Key.Key_Print, "Print", 0x2C),
    (Qt.Key.Key_Pause, "Pause", 0x13),
)

_NAME_TO_VK: dict[str, int] = {
    **{chr(code): code for code in range(ord("A"), ord("Z") + 1)},
    **{str(number): 0x30 + number for number in range(10)},
    **{f"F{number}": 0x6F + number for number in range(1, 25)},
}
_NAME_TO_VK.update({name: vk for _, name, vk in _SPECIAL_KEYS})


@dataclass(frozen=True)
class HotkeySpec:
    modifiers: int
    key_name: str
    virtual_key: int

    def text(self) -> str:
        parts: list[str] = []
        if self.modifiers & MOD_CONTROL:
            parts.append("Ctrl")
        if self.modifiers & MOD_ALT:
            parts.append("Alt")
        if self.modifiers & MOD_SHIFT:
            parts.append("Shift")
        if self.modifiers & MOD_WIN:
            parts.append("Win")
        parts.append(self.key_name)
        return "+".join(parts)

    @property
    def windows_modifiers(self) -> int:
        return self.modifiers

    @classmethod
    def parse(cls, value: str) -> "HotkeySpec":
        tokens = [token.strip() for token in value.split("+") if token.strip()]
        if not tokens:
            raise ValueError(tr("shortcut.empty"))

        key_name = tokens[-1].upper()
        if key_name in {"LEFT", "RIGHT", "UP", "DOWN", "HOME", "END", "TAB", "SPACE", "DELETE", "INSERT", "PRINT", "PAUSE"}:
            key_name = key_name.title()
        if key_name in {"PAGEUP", "PAGEDOWN"}:
            key_name = "PageUp" if key_name == "PAGEUP" else "PageDown"
        if key_name not in _NAME_TO_VK:
            raise ValueError(tr("shortcut.unsupported_key", key=tokens[-1]))

        modifiers = 0
        for token in tokens[:-1]:
            lower = token.lower()
            if lower in {"ctrl", "control"}:
                modifiers |= MOD_CONTROL
            elif lower == "alt":
                modifiers |= MOD_ALT
            elif lower == "shift":
                modifiers |= MOD_SHIFT
            elif lower in {"win", "meta"}:
                modifiers |= MOD_WIN
            else:
                raise ValueError(tr("shortcut.unsupported_modifier", modifier=token))

        spec = cls(modifiers, key_name, _NAME_TO_VK[key_name])
        if modifiers == 0 and not key_name.startswith("F"):
            raise ValueError(tr("shortcut.standalone"))
        return spec

    @classmethod
    def from_qt(cls, key: int, modifiers: Qt.KeyboardModifier) -> "HotkeySpec | None":
        key_value = int(key)
        key_name: str | None = None
        virtual_key: int | None = None

        if int(Qt.Key.Key_A) <= key_value <= int(Qt.Key.Key_Z):
            key_name = chr(ord("A") + key_value - int(Qt.Key.Key_A))
            virtual_key = key_value
        elif int(Qt.Key.Key_0) <= key_value <= int(Qt.Key.Key_9):
            key_name = str(key_value - int(Qt.Key.Key_0))
            virtual_key = key_value
        elif int(Qt.Key.Key_F1) <= key_value <= int(Qt.Key.Key_F24):
            number = key_value - int(Qt.Key.Key_F1) + 1
            key_name = f"F{number}"
            virtual_key = 0x6F + number
        else:
            for qt_key, candidate_name, candidate_vk in _SPECIAL_KEYS:
                if key_value == int(qt_key):
                    key_name = candidate_name
                    virtual_key = candidate_vk
                    break

        if key_name is None or virtual_key is None:
            return None

        modifier_value = 0
        if modifiers & Qt.KeyboardModifier.ControlModifier:
            modifier_value |= MOD_CONTROL
        if modifiers & Qt.KeyboardModifier.AltModifier:
            modifier_value |= MOD_ALT
        if modifiers & Qt.KeyboardModifier.ShiftModifier:
            modifier_value |= MOD_SHIFT
        if modifiers & Qt.KeyboardModifier.MetaModifier:
            modifier_value |= MOD_WIN

        if modifier_value == 0 and not key_name.startswith("F"):
            return None
        return cls(modifier_value, key_name, virtual_key)


DEFAULT_CANVAS_HOTKEY = "Ctrl+Alt+D"
DEFAULT_MODE_HOTKEY = "Ctrl+Alt+B"

