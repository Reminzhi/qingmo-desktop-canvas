"""Floating tool palette for the transparent canvas."""

from __future__ import annotations

import ctypes
import math
from ctypes import wintypes

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, QTimer, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QFont,
    QGuiApplication,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QColorDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QVBoxLayout,
    QWidget,
)

from .wheel_router import WheelRouter, forward_qt_wheel
from .i18n import get_language, tr


PALETTE = ("#1677FF", "#F04438", "#12B76A", "#F79009", "#1D2939")
PEN_WIDTHS = (1.8, 3.0, 5.0, 8.0)
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
SWP_FLAGS = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020


def _draw_pen_icon(painter: QPainter, color: QColor, x: float, y: float) -> None:
    painter.save()
    painter.translate(x, y)
    pen = QPen(color, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    path = QPainterPath()
    path.moveTo(4.0, 16.0)
    path.lineTo(13.4, 6.6)
    path.lineTo(16.2, 9.4)
    path.lineTo(6.8, 18.8)
    path.lineTo(3.0, 19.8)
    path.closeSubpath()
    painter.drawPath(path)
    painter.drawLine(QPointF(11.5, 8.5), QPointF(14.3, 11.3))
    painter.restore()


class IconButton(QAbstractButton):
    def __init__(self, kind: str, tooltip: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._kind = kind
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(36, 36)
        self.setCheckable(False)

    def enterEvent(self, event) -> None:
        super().enterEvent(event)
        self.update()

    def leaveEvent(self, event) -> None:
        super().leaveEvent(event)
        self.update()

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        if self.isDown():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#D8E8FF"))
            painter.drawRoundedRect(rect, 10, 10)
        if self.isChecked():
            painter.setPen(QPen(QColor("#F04438"), 1.2))
            painter.setBrush(QColor("#FFF0EE"))
            painter.drawRoundedRect(rect, 10, 10)
        elif self.underMouse() and self.isEnabled():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#EEF4FF"))
            painter.drawRoundedRect(rect, 10, 10)

        alpha = 255 if self.isEnabled() else 95
        color = QColor("#D92D20", alpha) if self.isChecked() else QColor(58, 67, 82, alpha)
        painter.translate(self.width() / 2.0 - 12.0, self.height() / 2.0 - 12.0)
        pen = QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        self._paint_icon(painter, color)

    def _paint_icon(self, painter: QPainter, color: QColor) -> None:
        if self._kind == "undo":
            path = QPainterPath()
            path.moveTo(9, 6)
            path.cubicTo(16, 5, 21, 9, 20, 15)
            path.cubicTo(19, 21, 12, 22, 6, 18)
            painter.drawPath(path)
            painter.drawLine(QPointF(9, 6), QPointF(4, 6))
            painter.drawLine(QPointF(9, 6), QPointF(7, 3.5))
        elif self._kind == "redo":
            painter.translate(24, 0)
            painter.scale(-1, 1)
            path = QPainterPath()
            path.moveTo(9, 6)
            path.cubicTo(16, 5, 21, 9, 20, 15)
            path.cubicTo(19, 21, 12, 22, 6, 18)
            painter.drawPath(path)
            painter.drawLine(QPointF(9, 6), QPointF(4, 6))
            painter.drawLine(QPointF(9, 6), QPointF(7, 3.5))
        elif self._kind == "clear":
            painter.drawLine(QPointF(5, 7), QPointF(19, 7))
            painter.drawLine(QPointF(9.5, 4.2), QPointF(14.5, 4.2))
            path = QPainterPath()
            path.moveTo(7, 7)
            path.lineTo(8.2, 20)
            path.quadTo(8.5, 21, 9.8, 21)
            path.lineTo(14.2, 21)
            path.quadTo(15.5, 21, 15.8, 20)
            path.lineTo(17, 7)
            painter.drawPath(path)
            painter.drawLine(QPointF(10.5, 10), QPointF(10.8, 17.5))
            painter.drawLine(QPointF(13.5, 10), QPointF(13.2, 17.5))
        elif self._kind == "settings":
            gear = QPainterPath()
            for index in range(16):
                angle = -math.pi / 2.0 + index * math.pi / 8.0
                radius = 10.6 if index % 2 == 0 else 8.2
                point = QPointF(12 + radius * math.cos(angle), 12 + radius * math.sin(angle))
                if index == 0:
                    gear.moveTo(point)
                else:
                    gear.lineTo(point)
            gear.closeSubpath()
            painter.drawPath(gear)
            painter.drawEllipse(QPointF(12, 12), 3.0, 3.0)
        elif self._kind == "hide":
            painter.drawLine(QPointF(5, 8), QPointF(19, 8))
            painter.drawLine(QPointF(7.5, 11), QPointF(12, 15.5))
            painter.drawLine(QPointF(16.5, 11), QPointF(12, 15.5))
            painter.drawLine(QPointF(5, 20), QPointF(19, 20))
        elif self._kind == "rect_erase":
            erase_pen = QPen(color, 1.8, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            painter.setPen(erase_pen)
            painter.drawRect(QRectF(4, 5, 16, 14))
            painter.setPen(QPen(color, 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            painter.drawLine(QPointF(9, 10), QPointF(15, 15))
            painter.drawLine(QPointF(15, 10), QPointF(9, 15))


class ColorButton(QAbstractButton):
    def __init__(self, color: str, tooltip: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.color = QColor(color)
        self.setToolTip(tooltip)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(31, 36)

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        if self.isChecked():
            painter.setPen(QPen(QColor("#1677FF"), 1.8))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(center, 12.5, 12.5)
            radius = 8.7
        else:
            if self.underMouse():
                painter.setPen(Qt.PenStyle.NoPen)
                painter.setBrush(QColor(22, 119, 255, 22))
                painter.drawEllipse(center, 13.0, 13.0)
            radius = 9.5
        painter.setPen(QPen(QColor(255, 255, 255, 220), 1.4))
        painter.setBrush(self.color)
        painter.drawEllipse(center, radius, radius)


class CustomColorButton(QAbstractButton):
    clickedCustom = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setToolTip(tr("toolbar.custom_color"))
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(33, 36)
        self.clicked.connect(self.clickedCustom.emit)

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        if self.underMouse():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(22, 119, 255, 22))
            painter.drawEllipse(center, 13.0, 13.0)
        gradient = QConicalGradient(center, 30)
        for position, color in (
            (0.0, "#F04438"),
            (0.17, "#F79009"),
            (0.34, "#12B76A"),
            (0.51, "#06A7D8"),
            (0.68, "#1677FF"),
            (0.84, "#9B51E0"),
            (1.0, "#F04438"),
        ):
            gradient.setColorAt(position, QColor(color))
        ring_pen = QPen(gradient, 3.2)
        ring_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(ring_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(center, 9.0, 9.0)
        painter.setPen(QPen(QColor("#5B6678"), 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(QPointF(center.x() - 3, center.y()), QPointF(center.x() + 3, center.y()))
        painter.drawLine(QPointF(center.x(), center.y() - 3), QPointF(center.x(), center.y() + 3))


class WidthButton(QAbstractButton):
    def __init__(self, width: float, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.pen_width = width
        self._color = QColor("#1677FF")
        self.setToolTip(tr("toolbar.pen_width", width=width))
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFixedSize(31, 36)

    def set_pen_color(self, color: QColor) -> None:
        self._color = QColor(color)
        self.update()

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        center = QPointF(self.width() / 2.0, self.height() / 2.0)
        if self.isChecked():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#E7F1FF"))
            painter.drawRoundedRect(QRectF(1, 3, 29, 30), 9, 9)
            painter.setPen(QPen(QColor("#1677FF"), 1.2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(QRectF(1.5, 3.5, 28, 29), 8.5, 8.5)
        elif self.underMouse():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(22, 119, 255, 18))
            painter.drawRoundedRect(QRectF(1, 3, 29, 30), 9, 9)
        diameter = max(3.5, min(11.0, self.pen_width * 1.25))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(self._color)
        painter.drawEllipse(center, diameter / 2.0, diameter / 2.0)


class ModeButton(QAbstractButton):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._drawing = True
        self.setFixedSize(238 if get_language() == "en_US" else 174, 38)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip(tr("toolbar.mode_tip"))

    def set_drawing(self, drawing: bool) -> None:
        self._drawing = drawing
        self.update()

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._drawing:
            background = QColor("#1677FF")
            foreground = QColor("#FFFFFF")
            label = tr("toolbar.mode_draw")
        else:
            background = QColor("#FFF2CC")
            foreground = QColor("#704A00")
            label = tr("toolbar.mode_browse")
            painter.setPen(QPen(QColor("#F2C04D"), 1.0))
        if not self.isDown() or not self._drawing:
            painter.setPen(Qt.PenStyle.NoPen) if self._drawing else None
            painter.setBrush(background)
            painter.drawRoundedRect(rect, 12, 12)
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#0D62D8"))
            painter.drawRoundedRect(rect, 12, 12)
        _draw_pen_icon(painter, foreground, 12, 10)
        font = QFont("Microsoft YaHei UI", 9)
        font.setWeight(QFont.Weight.DemiBold)
        painter.setFont(font)
        painter.setPen(foreground)
        painter.drawText(QRectF(38, 0, self.width() - 46, self.height()), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, label)


class DragHandle(QWidget):
    dragStarted = Signal()
    dragFinished = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(22, 38)
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.setToolTip(tr("toolbar.drag"))
        self._pressed_global: QPoint | None = None
        self._window_start: QPoint | None = None

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#B7C0CC"))
        for x in (7.5, 14.5):
            for y in (11.5, 18.5, 25.5):
                painter.drawEllipse(QPointF(x, y), 1.55, 1.55)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed_global = event.globalPosition().toPoint()
            self._window_start = self.window().pos()
            self.dragStarted.emit()
            event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._pressed_global is not None and self._window_start is not None:
            delta = event.globalPosition().toPoint() - self._pressed_global
            self.window().move(self._window_start + delta)
            event.accept()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._pressed_global is not None:
            self._pressed_global = None
            self._window_start = None
            self.dragFinished.emit()
            event.accept()


class Separator(QWidget):
    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(13, 34)

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setPen(QPen(QColor("#E3E8EF"), 1))
        painter.drawLine(self.width() // 2, 6, self.width() // 2, self.height() - 6)


class ToolbarWindow(QWidget):
    modeToggleRequested = Signal()
    undoRequested = Signal()
    redoRequested = Signal()
    clearRequested = Signal()
    rectEraseToggled = Signal(bool)
    colorChanged = Signal(QColor)
    widthChanged = Signal(float)
    settingsRequested = Signal()
    hideRequested = Signal()
    positionCommitted = Signal(QPoint)

    def __init__(self, color: QColor, width: float) -> None:
        super().__init__(None)
        self.setWindowTitle(tr("app.toolbar_title"))
        self.setObjectName("toolbarWindow")
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._color = QColor(color)
        self._color.setAlpha(255)
        self._width = float(width)
        self._mode_drawing = True
        self._rectangle_erase_mode = False
        self._wheel_router = WheelRouter()
        self._wheel_passthrough_token = 0
        self._wheel_user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._wheel_user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self._wheel_user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        self._wheel_user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        self._wheel_user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        self._wheel_user32.SetWindowPos.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_uint,
        ]
        self._wheel_user32.SetWindowPos.restype = ctypes.c_bool
        self._build_ui()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 10, 14, 18)
        outer.setSpacing(0)

        panel = QFrame(self)
        panel.setObjectName("toolbarPanel")
        panel.setStyleSheet(
            "QFrame#toolbarPanel {"
            "background: rgba(255, 255, 255, 249);"
            "border: 1px solid rgba(35, 52, 78, 32);"
            "border-radius: 17px;"
            "}"
        )
        shadow = QGraphicsDropShadowEffect(panel)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 7)
        shadow.setColor(QColor(21, 39, 68, 55))
        panel.setGraphicsEffect(shadow)
        outer.addWidget(panel)

        row = QHBoxLayout(panel)
        row.setContentsMargins(9, 8, 11, 8)
        row.setSpacing(3)

        self.drag_handle = DragHandle(panel)
        self.drag_handle.dragFinished.connect(self._finish_drag)
        row.addWidget(self.drag_handle)

        self.mode_button = ModeButton(panel)
        self.mode_button.clicked.connect(lambda _checked=False: self.modeToggleRequested.emit())
        row.addWidget(self.mode_button)
        row.addWidget(Separator(panel))

        self.color_buttons: list[ColorButton] = []
        color_tips = tuple(
            tr(key)
            for key in (
                "toolbar.color_blue",
                "toolbar.color_red",
                "toolbar.color_green",
                "toolbar.color_orange",
                "toolbar.color_black",
            )
        )
        for color, tip in zip(PALETTE, color_tips):
            button = ColorButton(color, tip, panel)
            button.clicked.connect(lambda checked=False, value=color: self._choose_palette_color(value))
            self.color_buttons.append(button)
            row.addWidget(button)

        self.custom_color_button = CustomColorButton(panel)
        self.custom_color_button.clickedCustom.connect(self._pick_custom_color)
        row.addWidget(self.custom_color_button)
        row.addWidget(Separator(panel))

        self.width_buttons: list[WidthButton] = []
        for pen_width in PEN_WIDTHS:
            button = WidthButton(pen_width, panel)
            button.clicked.connect(lambda checked=False, value=pen_width: self._choose_width(value))
            self.width_buttons.append(button)
            row.addWidget(button)
        row.addWidget(Separator(panel))

        self.undo_button = IconButton("undo", tr("toolbar.undo"), panel)
        self.redo_button = IconButton("redo", tr("toolbar.redo"), panel)
        self.clear_button = IconButton("clear", tr("toolbar.clear"), panel)
        self.rect_erase_button = IconButton("rect_erase", tr("toolbar.rect_erase"), panel)
        self.rect_erase_button.setCheckable(True)
        self.undo_button.clicked.connect(lambda _checked=False: self.undoRequested.emit())
        self.redo_button.clicked.connect(lambda _checked=False: self.redoRequested.emit())
        self.clear_button.clicked.connect(lambda _checked=False: self.clearRequested.emit())
        self.rect_erase_button.toggled.connect(lambda checked: self.rectEraseToggled.emit(bool(checked)))
        row.addWidget(self.undo_button)
        row.addWidget(self.redo_button)
        row.addWidget(self.clear_button)
        row.addWidget(self.rect_erase_button)
        row.addWidget(Separator(panel))

        self.settings_button = IconButton("settings", tr("toolbar.settings"), panel)
        self.hide_button = IconButton("hide", tr("toolbar.hide"), panel)
        self.settings_button.clicked.connect(lambda _checked=False: self.settingsRequested.emit())
        self.hide_button.clicked.connect(lambda _checked=False: self.hideRequested.emit())
        row.addWidget(self.settings_button)
        row.addWidget(self.hide_button)

        self.set_pen_style(self._color, self._width)
        self.update_history(False, False, False)
        self.adjustSize()
        self.setFixedSize(self.sizeHint())

    def _choose_palette_color(self, value: str) -> None:
        color = QColor(value)
        color.setAlpha(255)
        self.set_pen_style(color, self._width)
        self.colorChanged.emit(color)

    def _pick_custom_color(self) -> None:
        QTimer.singleShot(120, self._show_custom_color_dialog)

    def _show_custom_color_dialog(self) -> None:
        color = QColorDialog.getColor(
            self._color,
            self,
            tr("toolbar.color_dialog"),
            QColorDialog.ColorDialogOption.DontUseNativeDialog,
        )
        if color.isValid():
            color.setAlpha(255)
            self.set_pen_style(color, self._width)
            self.colorChanged.emit(color)

    def _choose_width(self, value: float) -> None:
        self.set_pen_style(self._color, value)
        self.widthChanged.emit(value)

    def set_pen_style(self, color: QColor, width: float) -> None:
        self._color = QColor(color)
        self._color.setAlpha(255)
        self._width = float(width)
        selected_palette = None
        for index, button in enumerate(self.color_buttons):
            palette_color = QColor(PALETTE[index])
            selected = palette_color.name().lower() == self._color.name().lower()
            button.setChecked(selected)
            if selected:
                selected_palette = index
            button.update()
        self.custom_color_button.setProperty("customSelected", selected_palette is None)
        self.custom_color_button.update()
        closest = min(self.width_buttons, key=lambda candidate: abs(candidate.pen_width - self._width))
        for button in self.width_buttons:
            button.setChecked(button is closest)
            button.set_pen_color(self._color)
            button.update()

    def set_mode(self, drawing: bool) -> None:
        self._mode_drawing = drawing
        self.mode_button.set_drawing(drawing)

    def set_mode_hotkey(self, hotkey: str) -> None:
        self.mode_button.setToolTip(tr("toolbar.mode_hotkey", hotkey=hotkey))

    def update_history(self, can_undo: bool, can_redo: bool, has_ink: bool) -> None:
        self.undo_button.setEnabled(can_undo)
        self.redo_button.setEnabled(can_redo)
        self.clear_button.setEnabled(has_ink)

    def default_position(self) -> QPoint:
        screen = QGuiApplication.primaryScreen()
        available = screen.availableGeometry() if screen else self.screen().availableGeometry()
        x = available.x() + (available.width() - self.width()) // 2
        y = available.y() + 15
        return QPoint(x, y)

    def restore_or_place(self, saved: QPoint | None) -> None:
        self.ensurePolished()
        target = self.default_position() if saved is None else saved
        self.move(self._clamp_position(target))

    def _screen_for(self, position: QPoint):
        screens = QGuiApplication.screens()
        if not screens:
            return None
        center = position + QPoint(self.width() // 2, self.height() // 2)
        for screen in screens:
            if screen.geometry().contains(center):
                return screen
        primary = QGuiApplication.primaryScreen()
        if primary is not None:
            return primary
        return screens[0]

    def _clamp_position(self, position: QPoint) -> QPoint:
        screen = self._screen_for(position)
        if screen is None:
            return position
        area = screen.availableGeometry()
        x = max(area.left(), min(position.x(), area.right() - self.width() + 1))
        y = max(area.top(), min(position.y(), area.bottom() - self.height() + 1))
        return QPoint(x, y)

    def _finish_drag(self) -> None:
        self.move(self._clamp_position(self.pos()))
        self.positionCommitted.emit(self.pos())

    def wheelEvent(self, event: QWheelEvent) -> None:
        self._wheel_passthrough_token += 1
        token = self._wheel_passthrough_token
        self._set_wheel_passthrough(True)
        if forward_qt_wheel(self._wheel_router, event):
            QTimer.singleShot(110, lambda current=token: self._restore_after_wheel(current))
            event.accept()
        else:
            self._set_wheel_passthrough(False)
            event.ignore()

    def _set_wheel_passthrough(self, enabled: bool) -> None:
        handle = int(self.winId())
        style = int(self._wheel_user32.GetWindowLongPtrW(handle, GWL_EXSTYLE))
        if enabled:
            style |= WS_EX_TRANSPARENT
        else:
            style &= ~WS_EX_TRANSPARENT
        self._wheel_user32.SetWindowLongPtrW(handle, GWL_EXSTYLE, style)
        self._wheel_user32.SetWindowPos(handle, None, 0, 0, 0, 0, SWP_FLAGS)

    def _restore_after_wheel(self, token: int) -> None:
        if token == self._wheel_passthrough_token:
            self._set_wheel_passthrough(False)

    def keyPressEvent(self, event) -> None:
        # The toolbar deliberately does not take focus; this prevents space/enter
        # from unexpectedly activating its last button.
        event.ignore()

