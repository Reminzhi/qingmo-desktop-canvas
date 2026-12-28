"""Settings dialog with shortcut recording."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .i18n import tr
from .shortcuts import HotkeySpec


class ShortcutCaptureButton(QPushButton):
    captured = Signal(object)

    def __init__(self, value: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._spec = HotkeySpec.parse(value)
        self._capturing = False
        self.setObjectName("shortcutButton")
        self.setMinimumWidth(190)
        self.setFixedHeight(38)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._refresh()
        self.clicked.connect(self._begin_capture)

    @property
    def spec(self) -> HotkeySpec:
        return self._spec

    @property
    def is_capturing(self) -> bool:
        return self._capturing

    def _refresh(self) -> None:
        self.setText(tr("settings.capture_prompt") if self._capturing else self._spec.text())
        self.setProperty("capturing", self._capturing)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def _begin_capture(self) -> None:
        self._capturing = True
        self._refresh()
        self.setFocus(Qt.FocusReason.MouseFocusReason)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._capturing:
            super().keyPressEvent(event)
            return
        if event.key() == Qt.Key.Key_Escape:
            self._capturing = False
            self._refresh()
            event.accept()
            return
        if event.key() in {
            Qt.Key.Key_Control,
            Qt.Key.Key_Shift,
            Qt.Key.Key_Alt,
            Qt.Key.Key_Meta,
        }:
            event.accept()
            return
        spec = HotkeySpec.from_qt(event.key(), event.modifiers())
        if spec is None:
            self.setText(tr("settings.capture_invalid"))
            event.accept()
            return
        self._spec = spec
        self._capturing = False
        self._refresh()
        self.captured.emit(spec)
        event.accept()

    def focusOutEvent(self, event) -> None:
        if self._capturing:
            self._capturing = False
            self._refresh()
        super().focusOutEvent(event)


class SettingsDialog(QDialog):
    def __init__(
        self,
        canvas_hotkey: str,
        mode_hotkey: str,
        auto_start: bool,
        language: str,
        follow_wheel_scroll: bool,
        apply_hotkeys: Callable[[dict[str, HotkeySpec]], tuple[bool, str]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._apply_hotkeys = apply_hotkeys
        self.setWindowTitle(tr("app.settings_title"))
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        self.setModal(True)
        self.setFixedWidth(548)
        self.setObjectName("settingsDialog")
        self._build_ui(canvas_hotkey, mode_hotkey, auto_start, language, follow_wheel_scroll)

    def _build_ui(
        self,
        canvas_hotkey: str,
        mode_hotkey: str,
        auto_start: bool,
        language: str,
        follow_wheel_scroll: bool,
    ) -> None:
        self.setStyleSheet(
            "QDialog#settingsDialog { background: #F5F7FB; }"
            "QLabel#eyebrow { color: #1677FF; font-size: 12px; font-weight: 700; }"
            "QLabel#title { color: #162033; font-size: 24px; font-weight: 700; }"
            "QLabel#subtitle { color: #667085; font-size: 13px; }"
            "QFrame#card { background: white; border: 1px solid #E3E8F0; border-radius: 14px; }"
            "QLabel#rowTitle { color: #202B3F; font-size: 14px; font-weight: 600; }"
            "QLabel#rowHelp { color: #7B8596; font-size: 12px; }"
            "QPushButton#shortcutButton { background: #F7F9FC; color: #25324A; border: 1px solid #D5DCE8; "
            "border-radius: 9px; padding: 0 14px; font-size: 14px; font-weight: 600; }"
            "QPushButton#shortcutButton:hover { background: #EEF4FF; border-color: #8DB9FF; }"
            "QPushButton#shortcutButton[capturing=\"true\"] { background: #EAF3FF; color: #1263D6; border: 2px solid #1677FF; }"
            "QCheckBox { color: #29364C; font-size: 14px; spacing: 9px; }"
            "QComboBox { background: #F7F9FC; color: #25324A; border: 1px solid #D5DCE8; border-radius: 8px; "
            "padding: 6px 12px; min-width: 116px; font-size: 13px; }"
            "QComboBox:hover { border-color: #8DB9FF; }"
            "QPushButton#primary { background: #1677FF; color: white; border: none; border-radius: 9px; "
            "padding: 0 22px; font-size: 14px; font-weight: 700; }"
            "QPushButton#primary:hover { background: #0B68EA; }"
            "QPushButton#secondary { background: white; color: #3F4A5E; border: 1px solid #D3DAE6; "
            "border-radius: 9px; padding: 0 20px; font-size: 14px; font-weight: 600; }"
            "QPushButton#secondary:hover { background: #F1F4F9; }"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(12)

        eyebrow = QLabel(tr("settings.eyebrow"), self)
        eyebrow.setObjectName("eyebrow")
        layout.addWidget(eyebrow)

        title = QLabel(tr("settings.title"), self)
        title.setObjectName("title")
        title.setWordWrap(True)
        layout.addWidget(title)

        subtitle = QLabel(tr("settings.subtitle"), self)
        subtitle.setObjectName("subtitle")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        layout.addSpacing(4)

        card = QFrame(self)
        card.setObjectName("card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 14, 18, 14)
        card_layout.setSpacing(12)
        self.canvas_capture = self._add_shortcut_row(
            card_layout,
            tr("settings.canvas_title"),
            tr("settings.canvas_help"),
            canvas_hotkey,
        )
        divider = QFrame(card)
        divider.setFixedHeight(1)
        divider.setStyleSheet("background: #EDF0F5; border: none;")
        card_layout.addWidget(divider)
        self.mode_capture = self._add_shortcut_row(
            card_layout,
            tr("settings.mode_title"),
            tr("settings.mode_help"),
            mode_hotkey,
        )
        layout.addWidget(card)

        option_card = QFrame(self)
        option_card.setObjectName("card")
        option_layout = QVBoxLayout(option_card)
        option_layout.setContentsMargins(18, 14, 18, 14)
        option_layout.setSpacing(9)
        language_row = QHBoxLayout()
        language_row.setSpacing(14)
        language_text = QVBoxLayout()
        language_text.setSpacing(3)
        language_title = QLabel(tr("settings.language_label"), option_card)
        language_title.setObjectName("rowTitle")
        language_help = QLabel(tr("settings.language_help"), option_card)
        language_help.setObjectName("rowHelp")
        language_help.setWordWrap(True)
        language_text.addWidget(language_title)
        language_text.addWidget(language_help)
        self.language_combo = QComboBox(option_card)
        self.language_combo.addItem("简体中文", "zh_CN")
        self.language_combo.addItem("English", "en_US")
        self.language_combo.setCurrentIndex(max(0, self.language_combo.findData(language)))
        language_row.addLayout(language_text, 1)
        language_row.addWidget(self.language_combo, 0, Qt.AlignmentFlag.AlignVCenter)
        option_layout.addLayout(language_row)

        self.follow_wheel_checkbox = QCheckBox(tr("settings.follow_wheel"), option_card)
        self.follow_wheel_checkbox.setChecked(follow_wheel_scroll)
        self.follow_wheel_checkbox.setToolTip(tr("settings.follow_wheel_help"))
        option_layout.addWidget(self.follow_wheel_checkbox)

        self.auto_start_checkbox = QCheckBox(tr("settings.auto_start"), option_card)
        self.auto_start_checkbox.setChecked(auto_start)
        self.auto_start_checkbox.setToolTip(tr("settings.auto_start_tip"))
        option_layout.addWidget(self.auto_start_checkbox)
        hint = QLabel(tr("settings.shortcut_hint"), option_card)
        hint.setObjectName("rowHelp")
        hint.setWordWrap(True)
        option_layout.addWidget(hint)
        layout.addWidget(option_card)

        self.error_label = QLabel("", self)
        self.error_label.setStyleSheet("color: #D92D20; font-size: 12px;")
        self.error_label.setWordWrap(True)
        self.error_label.setMinimumHeight(18)
        layout.addWidget(self.error_label)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = QPushButton(tr("settings.cancel"), self)
        cancel.setObjectName("secondary")
        cancel.setFixedSize(88, 38)
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        save = QPushButton(tr("settings.save"), self)
        save.setObjectName("primary")
        save.setFixedSize(136, 38)
        save.setCursor(Qt.CursorShape.PointingHandCursor)
        save.setDefault(True)
        save.clicked.connect(self._save)
        buttons.addWidget(cancel)
        buttons.addWidget(save)
        layout.addLayout(buttons)

    @staticmethod
    def _add_shortcut_row(
        layout: QVBoxLayout,
        title_text: str,
        help_text: str,
        value: str,
    ) -> ShortcutCaptureButton:
        row = QHBoxLayout()
        row.setSpacing(18)
        text_column = QVBoxLayout()
        text_column.setSpacing(3)
        title = QLabel(title_text)
        title.setObjectName("rowTitle")
        help_label = QLabel(help_text)
        help_label.setObjectName("rowHelp")
        help_label.setWordWrap(True)
        text_column.addWidget(title)
        text_column.addWidget(help_label)
        row.addLayout(text_column, 1)
        button = ShortcutCaptureButton(value)
        row.addWidget(button, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(row)
        return button

    def _save(self) -> None:
        canvas_spec = self.canvas_capture.spec
        mode_spec = self.mode_capture.spec
        if canvas_spec == mode_spec:
            self.error_label.setText(tr("settings.duplicate"))
            return
        ok, message = self._apply_hotkeys({"canvas": canvas_spec, "mode": mode_spec})
        if not ok:
            self.error_label.setText(message)
            return
        self.error_label.clear()
        self.accept()

    def values(self) -> tuple[str, str, bool, str, bool]:
        return (
            self.canvas_capture.spec.text(),
            self.mode_capture.spec.text(),
            self.auto_start_checkbox.isChecked(),
            str(self.language_combo.currentData()),
            self.follow_wheel_checkbox.isChecked(),
        )

