"""Transparent, always-on-top drawing surface."""

from __future__ import annotations

import ctypes
import math
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QCursor,
    QGuiApplication,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPixmap,
    QPolygonF,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from .i18n import tr
from .wheel_router import WheelRouter, forward_qt_wheel


GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020


@dataclass
class Stroke:
    color: QColor
    width: float
    points: list[QPointF] = field(default_factory=list)
    widths: list[float] = field(default_factory=list)
    path: QPainterPath = field(default_factory=QPainterPath)
    live_path: QPainterPath = field(default_factory=QPainterPath)
    erased: bool = False

    def rebuild_path(self) -> None:
        self.path = build_ribbon_path(self.points, self.widths)

    def rebuild_live_path(self) -> None:
        if self.points:
            control_points, _control_widths = centered_smooth_stroke(self.points, self.widths)
            self.live_path = build_smooth_path(control_points)
        else:
            self.live_path = QPainterPath()

    def copy(self) -> "Stroke":
        return Stroke(
            color=QColor(self.color),
            width=self.width,
            points=[QPointF(point) for point in self.points],
            widths=list(self.widths),
            path=QPainterPath(self.path),
            live_path=QPainterPath(self.live_path),
            erased=self.erased,
        )


def clone_strokes(strokes: list[Stroke]) -> list[Stroke]:
    return [stroke.copy() for stroke in strokes]


class AdaptivePointSmoother:
    """Discard sub-pixel movement without adding causal filter lag.

    Visual stabilization happens later on the complete local curve, so the
    newest sample can always be shown at the mouse position immediately.
    """

    def __init__(self, min_distance: float = 0.9) -> None:
        self._min_distance_squared = min_distance * min_distance
        self._last_emitted: QPointF | None = None

    def reset(self) -> None:
        self._last_emitted = None

    def add(self, point: QPointF, force: bool = False) -> QPointF | None:
        if self._last_emitted is None:
            first = QPointF(point)
            self._last_emitted = QPointF(first)
            return QPointF(first)

        delta = point - self._last_emitted
        if delta.x() * delta.x() + delta.y() * delta.y() < self._min_distance_squared and not force:
            return None

        emitted = QPointF(point)
        self._last_emitted = QPointF(emitted)
        return emitted


def build_smooth_path(points: list[QPointF]) -> QPainterPath:
    """Build a smooth quadratic centerline through sampled points."""
    path = QPainterPath()
    if not points:
        return path
    path.moveTo(points[0])
    count = len(points)
    if count == 1:
        return path
    if count == 2:
        path.lineTo(points[1])
        return path

    for index in range(1, count - 2):
        current = points[index]
        following = points[index + 1]
        midpoint = QPointF((current.x() + following.x()) / 2.0, (current.y() + following.y()) / 2.0)
        path.quadTo(current, midpoint)
    path.quadTo(points[-2], points[-1])
    return path


def centered_smooth_stroke(points: list[QPointF], widths: list[float]) -> tuple[list[QPointF], list[float]]:
    """Damp local jitter with a centered 1-2-1 kernel while preserving the live tip."""
    count = len(points)
    if count < 3:
        return [QPointF(point) for point in points], list(widths)
    smoothed_points = [QPointF(points[0])]
    smoothed_widths = [widths[0]]
    for index in range(1, count - 1):
        previous = points[index - 1]
        current = points[index]
        following = points[index + 1]
        smoothed_points.append(
            QPointF(
                0.25 * previous.x() + 0.5 * current.x() + 0.25 * following.x(),
                0.25 * previous.y() + 0.5 * current.y() + 0.25 * following.y(),
            )
        )
        smoothed_widths.append(0.25 * widths[index - 1] + 0.5 * widths[index] + 0.25 * widths[index + 1])
    smoothed_points.append(QPointF(points[-1]))
    smoothed_widths.append(widths[-1])
    return smoothed_points, smoothed_widths


def sample_smooth_stroke(points: list[QPointF], widths: list[float], steps: int = 4) -> tuple[list[QPointF], list[float]]:
    """Sample the same quadratic curve used for smoothing, with interpolated width."""
    if len(points) < 3:
        return [QPointF(point) for point in points], list(widths)
    points, widths = centered_smooth_stroke(points, widths)

    def midpoint(first: QPointF, second: QPointF) -> QPointF:
        return QPointF((first.x() + second.x()) / 2.0, (first.y() + second.y()) / 2.0)

    sampled_points: list[QPointF] = []
    sampled_widths: list[float] = []

    def append_segment(
        start: QPointF,
        control: QPointF,
        end: QPointF,
        start_width: float,
        control_width: float,
        end_width: float,
        include_end: bool,
    ) -> None:
        count = steps + 1 if include_end else steps
        for step in range(count):
            t = step / float(steps)
            inverse = 1.0 - t
            sampled_points.append(
                QPointF(
                    inverse * inverse * start.x() + 2.0 * inverse * t * control.x() + t * t * end.x(),
                    inverse * inverse * start.y() + 2.0 * inverse * t * control.y() + t * t * end.y(),
                )
            )
            sampled_widths.append(
                max(0.55, inverse * inverse * start_width + 2.0 * inverse * t * control_width + t * t * end_width)
            )

    count = len(points)
    for index in range(1, count - 2):
        start = points[0] if index == 1 else midpoint(points[index - 1], points[index])
        start_width = widths[0] if index == 1 else (widths[index - 1] + widths[index]) / 2.0
        end = midpoint(points[index], points[index + 1])
        end_width = (widths[index] + widths[index + 1]) / 2.0
        append_segment(start, points[index], end, start_width, widths[index], end_width, False)

    final_start = points[0] if count == 3 else midpoint(points[-3], points[-2])
    final_start_width = widths[0] if count == 3 else (widths[-3] + widths[-2]) / 2.0
    append_segment(
        final_start,
        points[-2],
        points[-1],
        final_start_width,
        widths[-2],
        widths[-1],
        True,
    )
    return sampled_points, sampled_widths


def build_ribbon_path(points: list[QPointF], widths: list[float]) -> QPainterPath:
    """Build a filled variable-width stroke that can be erased geometrically."""
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.WindingFill)
    if not points:
        return path
    if len(widths) != len(points):
        fallback = widths[-1] if widths else 3.0
        widths = [fallback] * len(points)
    points, widths = sample_smooth_stroke(points, widths)

    for point, width in zip(points, widths):
        radius = max(0.35, width / 2.0)
        path.addEllipse(point, radius, radius)

    for index in range(len(points) - 1):
        start = points[index]
        end = points[index + 1]
        dx = end.x() - start.x()
        dy = end.y() - start.y()
        length = math.hypot(dx, dy)
        if length < 0.001:
            continue
        nx = -dy / length
        ny = dx / length
        start_radius = max(0.35, widths[index] / 2.0)
        end_radius = max(0.35, widths[index + 1] / 2.0)
        polygon = QPolygonF(
            [
                QPointF(start.x() + nx * start_radius, start.y() + ny * start_radius),
                QPointF(start.x() - nx * start_radius, start.y() - ny * start_radius),
                QPointF(end.x() - nx * end_radius, end.y() - ny * end_radius),
                QPointF(end.x() + nx * end_radius, end.y() + ny * end_radius),
            ]
        )
        path.addPolygon(polygon)
        path.closeSubpath()
    return path


def _make_brush_cursor() -> QCursor:
    pixmap = QPixmap(22, 22)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(QColor(0, 0, 0, 105), 3.2))
    painter.drawEllipse(QPointF(11, 11), 4.2, 4.2)
    painter.setPen(QPen(QColor(255, 255, 255), 2.2))
    painter.drawEllipse(QPointF(11, 11), 4.2, 4.2)
    painter.setPen(QPen(QColor("#1677FF"), 1.1))
    painter.drawEllipse(QPointF(11, 11), 4.2, 4.2)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor("#1677FF"))
    painter.drawEllipse(QPointF(11, 11), 1.0, 1.0)
    painter.end()
    return QCursor(pixmap, 11, 11)


class InkCanvas(QWidget):
    historyChanged = Signal(bool, bool, bool)
    browseRequested = Signal()

    def __init__(self) -> None:
        super().__init__(None)
        self.setWindowTitle(tr("app.name"))
        self.setObjectName("inkCanvas")
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAutoFillBackground(False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(_make_brush_cursor())

        self._pen_color = QColor("#1677FF")
        self._pen_width = 3.0
        self._strokes: list[Stroke] = []
        self._actions: list[tuple[str, object]] = []
        self._redo_stack: list[tuple[str, object]] = []
        self._current: Stroke | None = None
        self._smoother = AdaptivePointSmoother()
        self._interactive = True
        self._wheel_router = WheelRouter()
        self._wheel_passthrough_token = 0

        self._eraser_radius = 10.0
        self._erasing = False
        self._eraser_start = QPointF()
        self._eraser_points: list[QPointF] = []
        self._eraser_moved = False
        self._eraser_before: list[Stroke] = []
        self._eraser_changed = False
        self._eraser_cursor: QPointF | None = None

        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
        self._user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        self._user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
        self._user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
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

        app = QGuiApplication.instance()
        if app is not None:
            app.screenAdded.connect(self._watch_screen)
            for screen in QGuiApplication.screens():
                self._watch_screen(screen)

    @property
    def pen_color(self) -> QColor:
        return QColor(self._pen_color)

    @property
    def pen_width(self) -> float:
        return self._pen_width

    @property
    def stroke_count(self) -> int:
        return len(self._strokes)

    @property
    def has_ink(self) -> bool:
        return bool(self._strokes or self._current)

    @property
    def interactive(self) -> bool:
        return self._interactive

    def set_pen_style(self, color: QColor, width: float) -> None:
        normalized = QColor(color)
        normalized.setAlpha(255)
        self._pen_color = normalized
        self._pen_width = max(1.2, min(12.0, float(width)))

    def _watch_screen(self, screen) -> None:
        try:
            screen.geometryChanged.connect(self.sync_geometry)
        except RuntimeError:
            pass

    def sync_geometry(self, *_args) -> None:
        screens = QGuiApplication.screens()
        if not screens:
            return
        virtual = QRectF()
        for screen in screens:
            geometry = screen.geometry()
            virtual = QRectF(geometry) if virtual.isNull() else virtual.united(QRectF(geometry))
        self.setGeometry(virtual.toRect())

    def show_in_mode(self, interactive: bool) -> None:
        self._wheel_passthrough_token += 1
        self.sync_geometry()
        self._interactive = interactive
        if not interactive:
            self._current = None
            self._erasing = False
            self._eraser_cursor = None
        self._apply_click_through(not interactive)
        if interactive:
            self.setCursor(_make_brush_cursor())
            self.show()
            self.raise_()
            self.update()
        else:
            self.unsetCursor()
            self.show()
            self._apply_click_through(True)

    def set_interactive(self, interactive: bool) -> None:
        if not self.isVisible():
            self._interactive = interactive
            self._apply_click_through(not interactive)
            return
        self.show_in_mode(interactive)

    def _apply_click_through(self, enabled: bool) -> None:
        handle = int(self.winId())
        style = int(self._user32.GetWindowLongPtrW(handle, GWL_EXSTYLE))
        if enabled:
            style |= WS_EX_TRANSPARENT | WS_EX_LAYERED
        else:
            style &= ~WS_EX_TRANSPARENT
        style |= WS_EX_NOACTIVATE
        self._user32.SetWindowLongPtrW(handle, GWL_EXSTYLE, style)
        self._user32.SetWindowPos(
            handle,
            None,
            0,
            0,
            0,
            0,
            SWP_NOSIZE | SWP_NOMOVE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED,
        )
        if self.isVisible():
            self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        if not self._interactive:
            event.ignore()
            return
        self._wheel_passthrough_token += 1
        token = self._wheel_passthrough_token
        # Temporarily let native wheel input pass to the real window below.
        # The overlay becomes interactive again shortly after scrolling stops.
        self._apply_click_through(True)
        if forward_qt_wheel(self._wheel_router, event):
            QTimer.singleShot(110, lambda current=token: self._restore_after_wheel(current))
            event.accept()
            return
        self._apply_click_through(False)
        event.ignore()

    def _restore_after_wheel(self, token: int) -> None:
        if token == self._wheel_passthrough_token and self._interactive:
            self._apply_click_through(False)

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1))
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        for stroke in self._strokes:
            self._draw_stroke(painter, stroke)
        if self._current is not None:
            self._draw_live_stroke(painter, self._current)
        if self._interactive and self._eraser_cursor is not None:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(0, 0, 0, 110), 4.0))
            painter.drawEllipse(self._eraser_cursor, self._eraser_radius, self._eraser_radius)
            painter.setPen(QPen(QColor(255, 255, 255, 235), 2.4))
            painter.drawEllipse(self._eraser_cursor, self._eraser_radius, self._eraser_radius)

    @staticmethod
    def _draw_stroke(painter: QPainter, stroke: Stroke) -> None:
        if not stroke.path.isEmpty():
            painter.fillPath(stroke.path, stroke.color)

    @staticmethod
    def _draw_live_stroke(painter: QPainter, stroke: Stroke) -> None:
        if not stroke.points:
            return
        live_width = stroke.widths[-1] if stroke.widths else stroke.width
        if len(stroke.points) == 1:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(stroke.color)
            painter.drawEllipse(stroke.points[0], live_width / 2.0, live_width / 2.0)
            return
        pen = QPen(stroke.color, live_width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(stroke.live_path)

    def _dynamic_width(self, start: QPointF, end: QPointF) -> float:
        distance = math.hypot(end.x() - start.x(), end.y() - start.y())
        speed = max(0.0, min(1.0, (distance - 1.4) / 18.0))
        return max(0.75, self._pen_width * (1.07 - 0.42 * speed))

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._interactive:
            event.ignore()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._smoother.reset()
            first = self._smoother.add(event.position(), force=True) or event.position()
            self._current = Stroke(
                QColor(self._pen_color),
                self._pen_width,
                [first],
                [max(0.75, self._pen_width * 0.78)],
            )
            self._current.rebuild_live_path()
            self.update()
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._begin_erase(event.position())
            event.accept()
        else:
            event.ignore()

    def _append_point(self, point: QPointF) -> None:
        if self._current is None:
            return
        emitted = self._smoother.add(point)
        if emitted is None:
            return
        previous = self._current.points[-1]
        self._current.points.append(emitted)
        self._current.widths.append(self._dynamic_width(previous, emitted))
        self._current.rebuild_live_path()
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._erasing and event.buttons() & Qt.MouseButton.RightButton:
            self._update_eraser(event.position())
            event.accept()
            return
        if self._current is not None and event.buttons() & Qt.MouseButton.LeftButton:
            coalesced = event.points()
            positions = [QPointF(point.position()) for point in coalesced] if coalesced else [event.position()]
            for position in positions:
                self._append_point(position)
            event.accept()
            return
        event.ignore()

    def _finish_left_stroke(self, position: QPointF) -> None:
        if self._current is None:
            return
        final_point = self._smoother.add(position, force=True)
        if final_point is not None:
            last_point = self._current.points[-1]
            if math.hypot(final_point.x() - last_point.x(), final_point.y() - last_point.y()) > 0.05:
                final_width = self._dynamic_width(last_point, final_point)
                if len(self._current.widths) >= 2:
                    self._current.widths[-2] *= 0.9
                self._current.points.append(final_point)
                self._current.widths.append(max(0.7, final_width * 0.68))
            elif len(self._current.points) == 1:
                self._current.widths[0] = max(0.75, self._pen_width * 0.82)
            else:
                if len(self._current.widths) >= 2:
                    self._current.widths[-2] *= 0.9
                self._current.widths[-1] *= 0.72
        finished = self._current
        self._current = None
        finished.rebuild_path()
        self._strokes.append(finished)
        self._actions.append(("add", finished))
        self._redo_stack.clear()
        self._emit_history()
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._current is not None:
            self._finish_left_stroke(event.position())
            event.accept()
            return
        if event.button() == Qt.MouseButton.RightButton and self._erasing:
            self._finish_erase(event.position())
            event.accept()
            return
        event.ignore()

    def contextMenuEvent(self, event) -> None:
        event.accept()

    def _begin_erase(self, position: QPointF) -> None:
        self._erasing = True
        self._eraser_start = QPointF(position)
        self._eraser_points = [QPointF(position)]
        self._eraser_moved = False
        self._eraser_before = clone_strokes(self._strokes)
        self._eraser_changed = False
        self._eraser_cursor = QPointF(position)
        self.update()

    def _update_eraser(self, position: QPointF) -> None:
        point = QPointF(position)
        self._eraser_cursor = point
        if not self._eraser_moved:
            if math.hypot(point.x() - self._eraser_start.x(), point.y() - self._eraser_start.y()) < 2.0:
                self.update()
                return
            self._eraser_moved = True
        last = self._eraser_points[-1]
        if math.hypot(point.x() - last.x(), point.y() - last.y()) >= 2.0:
            self._eraser_points.append(point)
            self._apply_eraser_shape(self._eraser_shape([last, point]))
        self.update()

    def _eraser_shape(self, points: list[QPointF]) -> QPainterPath:
        shape = QPainterPath()
        if not points:
            return shape
        if len(points) == 1:
            shape.addEllipse(points[0], self._eraser_radius, self._eraser_radius)
            return shape
        centerline = build_smooth_path(points)
        stroker = QPainterPathStroker()
        stroker.setWidth(self._eraser_radius * 2.0)
        stroker.setCapStyle(Qt.PenCapStyle.RoundCap)
        stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        return stroker.createStroke(centerline)

    def _apply_eraser_shape(self, shape: QPainterPath) -> None:
        updated: list[Stroke] = []
        changed = False
        for stroke in self._strokes:
            if not stroke.path.intersects(shape):
                updated.append(stroke)
                continue
            remaining = stroke.path.subtracted(shape)
            if remaining.isEmpty():
                changed = True
                continue
            if remaining == stroke.path:
                updated.append(stroke)
                continue
            clone = stroke.copy()
            clone.path = remaining
            clone.erased = True
            updated.append(clone)
            changed = True
        if changed:
            self._strokes = updated
            self._eraser_changed = True

    def _erase_whole_stroke_at(self, position: QPointF) -> None:
        hit_shape = QPainterPath()
        hit_shape.addEllipse(position, self._eraser_radius, self._eraser_radius)
        for index in range(len(self._strokes) - 1, -1, -1):
            if self._strokes[index].path.intersects(hit_shape):
                del self._strokes[index]
                self._eraser_changed = True
                return

    def _finish_erase(self, position: QPointF) -> None:
        if self._eraser_moved:
            last = self._eraser_points[-1]
            if math.hypot(position.x() - last.x(), position.y() - last.y()) >= 0.8:
                self._eraser_points.append(QPointF(position))
                self._apply_eraser_shape(self._eraser_shape([last, QPointF(position)]))
        else:
            self._erase_whole_stroke_at(self._eraser_start)

        self._erasing = False
        self._eraser_cursor = None
        if self._eraser_changed:
            after = clone_strokes(self._strokes)
            self._actions.append(("erase", (self._eraser_before, after)))
            self._redo_stack.clear()
            self._emit_history()
        self._eraser_before = []
        self._eraser_points = []
        self.update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.browseRequested.emit()
            event.accept()
        elif event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_Z:
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                self.redo()
            else:
                self.undo()
            event.accept()
        elif event.modifiers() & Qt.KeyboardModifier.ControlModifier and event.key() == Qt.Key.Key_Y:
            self.redo()
            event.accept()
        else:
            super().keyPressEvent(event)

    def undo(self) -> None:
        if not self._actions:
            return
        action = self._actions.pop()
        kind, payload = action
        if kind == "add":
            if self._strokes:
                self._strokes.pop()
        elif kind == "clear":
            self._strokes = clone_strokes(payload)
        elif kind == "erase":
            before, _after = payload
            self._strokes = clone_strokes(before)
        self._redo_stack.append(action)
        self._emit_history()
        self.update()

    def redo(self) -> None:
        if not self._redo_stack:
            return
        action = self._redo_stack.pop()
        kind, payload = action
        if kind == "add":
            self._strokes.append(payload)
        elif kind == "clear":
            self._strokes.clear()
        elif kind == "erase":
            _before, after = payload
            self._strokes = clone_strokes(after)
        self._actions.append(action)
        self._emit_history()
        self.update()

    def clear(self) -> None:
        if not self._strokes:
            return
        self._current = None
        self._actions.append(("clear", clone_strokes(self._strokes)))
        self._redo_stack.clear()
        self._strokes.clear()
        self._emit_history()
        self.update()

    def _emit_history(self) -> None:
        self.historyChanged.emit(bool(self._actions), bool(self._redo_stack), bool(self._strokes))

