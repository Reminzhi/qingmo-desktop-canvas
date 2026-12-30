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
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from .i18n import tr
from .wheel_router import WheelRouter, forward_qt_wheel, wheel_event_values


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
    ribbon_path: QPainterPath = field(default_factory=QPainterPath)
    live_path: QPainterPath = field(default_factory=QPainterPath)
    erased: bool = False
    serial: int = 0

    def rebuild_path(self) -> None:
        if self.points:
            points, widths = trim_tail_hooks(self.points, self.widths)
            control_points, _control_widths = centered_smooth_stroke(points, widths)
            self.path = build_smooth_path(control_points)
            self.ribbon_path = build_ribbon_path(points, widths)
        else:
            self.path = QPainterPath()
            self.ribbon_path = QPainterPath()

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
            ribbon_path=QPainterPath(self.ribbon_path),
            live_path=QPainterPath(self.live_path),
            erased=self.erased,
            serial=self.serial,
        )


def clone_strokes(strokes: list[Stroke]) -> list[Stroke]:
    return [stroke.copy() for stroke in strokes]


def clone_erase_masks(masks: list[tuple[int, QPainterPath]]) -> list[tuple[int, QPainterPath]]:
    return [(serial, QPainterPath(mask)) for serial, mask in masks]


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
    """Damp small handwriting jitter with two centered passes and no tip lag."""
    count = len(points)
    if count < 3:
        return [QPointF(point) for point in points], list(widths)
    smoothed_points = [QPointF(point) for point in points]
    smoothed_widths = list(widths)
    for _pass in range(2):
        previous_points = smoothed_points
        previous_widths = smoothed_widths
        smoothed_points = [QPointF(previous_points[0])]
        smoothed_widths = [previous_widths[0]]
        for index in range(1, count - 1):
            before = previous_points[index - 1]
            current = previous_points[index]
            after = previous_points[index + 1]
            smoothed_points.append(
                QPointF(
                    0.25 * before.x() + 0.5 * current.x() + 0.25 * after.x(),
                    0.25 * before.y() + 0.5 * current.y() + 0.25 * after.y(),
                )
            )
            smoothed_widths.append(
                0.25 * previous_widths[index - 1]
                + 0.5 * previous_widths[index]
                + 0.25 * previous_widths[index + 1]
            )
        smoothed_points.append(QPointF(previous_points[-1]))
        smoothed_widths.append(previous_widths[-1])
    return smoothed_points, smoothed_widths


def trim_tail_hooks(
    points: list[QPointF],
    widths: list[float],
    max_hook_length: float = 6.0,
    min_direction_cosine: float = 0.55,
) -> tuple[list[QPointF], list[float]]:
    """Drop tiny mouse-lift reversals that otherwise look like a terminal hook."""
    kept_points = [QPointF(point) for point in points]
    kept_widths = list(widths)
    while len(kept_points) >= 3:
        first, corner, last = kept_points[-3], kept_points[-2], kept_points[-1]
        incoming_x = corner.x() - first.x()
        incoming_y = corner.y() - first.y()
        outgoing_x = last.x() - corner.x()
        outgoing_y = last.y() - corner.y()
        incoming_length = math.hypot(incoming_x, incoming_y)
        outgoing_length = math.hypot(outgoing_x, outgoing_y)
        if outgoing_length > max_hook_length or incoming_length < 0.01 or outgoing_length < 0.01:
            break
        cosine = (incoming_x * outgoing_x + incoming_y * outgoing_y) / (incoming_length * outgoing_length)
        if cosine >= min_direction_cosine:
            break
        kept_points.pop()
        kept_widths.pop()
    return kept_points, kept_widths


def sample_smooth_stroke(points: list[QPointF], widths: list[float], steps: int = 6) -> tuple[list[QPointF], list[float]]:
    """Sample the same quadratic curve used for smoothing, with interpolated width."""
    points, widths = trim_tail_hooks(points, widths)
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
    radii = [max(0.35, width / 2.0) for width in widths]
    if len(points) == 1:
        path.addEllipse(points[0], radii[0], radii[0])
        return path

    left_edge: list[QPointF] = []
    right_edge: list[QPointF] = []
    count = len(points)
    for index, point in enumerate(points):
        if index == 0:
            dx = points[1].x() - point.x()
            dy = points[1].y() - point.y()
        elif index == count - 1:
            dx = point.x() - points[index - 1].x()
            dy = point.y() - points[index - 1].y()
        else:
            dx = points[index + 1].x() - points[index - 1].x()
            dy = points[index + 1].y() - points[index - 1].y()
        length = math.hypot(dx, dy)
        if length < 0.001:
            nx, ny = 0.0, 1.0
        else:
            nx, ny = -dy / length, dx / length
        radius = radii[index]
        left_edge.append(QPointF(point.x() + nx * radius, point.y() + ny * radius))
        right_edge.append(QPointF(point.x() - nx * radius, point.y() - ny * radius))

    path.moveTo(right_edge[0])
    for point in right_edge[1:]:
        path.lineTo(point)
    for point in reversed(left_edge):
        path.lineTo(point)
    path.closeSubpath()
    path.addEllipse(points[0], radii[0], radii[0])
    path.addEllipse(points[-1], radii[-1], radii[-1])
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
        self._erase_masks: list[tuple[int, QPainterPath]] = []
        self._stroke_serial = 0
        self._actions: list[tuple[str, object]] = []
        self._redo_stack: list[tuple[str, object]] = []
        self._current: Stroke | None = None
        self._smoother = AdaptivePointSmoother()
        self._interactive = True
        self._wheel_router = WheelRouter()
        self._wheel_passthrough_token = 0
        self._follow_wheel_scroll = False
        self._ink_offset_x = 0
        self._ink_offset_y = 0

        self._eraser_radius = 10.0
        self._erasing = False
        self._eraser_start = QPointF()
        self._eraser_points: list[QPointF] = []
        self._eraser_moved = False
        self._eraser_before: list[Stroke] = []
        self._eraser_masks_before: list[QPainterPath] = []
        self._eraser_changed = False
        self._eraser_cursor: QPointF | None = None
        self._rectangle_erase_mode = False
        self._rectangle_selecting = False
        self._rectangle_start = QPointF()
        self._rectangle_current = QPointF()
        self._rectangle_before: list[Stroke] = []
        self._rectangle_masks_before: list[QPainterPath] = []
        self._stroke_cache: QImage | None = None
        self._stroke_cache_dirty = True
        self._cache_rebuild_count = 0
        self._cache_origin_x = 0.0
        self._cache_origin_y = 0.0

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
        self._user32.SystemParametersInfoW.argtypes = [
            ctypes.c_uint,
            ctypes.c_uint,
            ctypes.c_void_p,
            ctypes.c_uint,
        ]
        self._user32.SystemParametersInfoW.restype = ctypes.c_bool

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

    @property
    def rectangle_erase_mode(self) -> bool:
        return self._rectangle_erase_mode

    @property
    def follow_wheel_scroll(self) -> bool:
        return self._follow_wheel_scroll

    def set_pen_style(self, color: QColor, width: float) -> None:
        normalized = QColor(color)
        normalized.setAlpha(255)
        self._pen_color = normalized
        self._pen_width = max(1.2, min(12.0, float(width)))

    def set_follow_wheel_scroll(self, enabled: bool) -> None:
        self._follow_wheel_scroll = bool(enabled)

    def _screen_to_world(self, point: QPointF) -> QPointF:
        return QPointF(point.x() - self._ink_offset_x, point.y() - self._ink_offset_y)

    def _update_world_rect(self, rect) -> None:
        self.update(rect.translated(self._ink_offset_x, self._ink_offset_y))

    def set_rectangle_erase_mode(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled == self._rectangle_erase_mode:
            return
        self._rectangle_erase_mode = enabled
        self._rectangle_selecting = False
        self._current = None
        if self._interactive and self.isVisible():
            self.setCursor(Qt.CursorShape.CrossCursor if enabled else _make_brush_cursor())
        self.update()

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

    def resizeEvent(self, event) -> None:
        self._invalidate_stroke_cache()
        super().resizeEvent(event)

    def show_in_mode(self, interactive: bool) -> None:
        self._wheel_passthrough_token += 1
        self.sync_geometry()
        self._interactive = interactive
        if not interactive:
            self._current = None
            self._erasing = False
            self._eraser_cursor = None
            self._rectangle_selecting = False
        self._apply_click_through(not interactive)
        if interactive:
            self.setCursor(Qt.CursorShape.CrossCursor if self._rectangle_erase_mode else _make_brush_cursor())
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
        vertical, horizontal, pixel_y, pixel_x = wheel_event_values(event)
        if self._follow_wheel_scroll:
            self._shift_ink_with_wheel(vertical, horizontal, pixel_y, pixel_x)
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

    def _cache_dimensions_match(self) -> bool:
        if self._stroke_cache is None:
            return False
        ratio = max(1.0, float(self.devicePixelRatioF()))
        return abs(self._stroke_cache.devicePixelRatio() - ratio) < 0.01

    def _invalidate_stroke_cache(self) -> None:
        self._stroke_cache_dirty = True
        self._stroke_cache = None
        self._cache_origin_x = 0.0
        self._cache_origin_y = 0.0

    def _stroke_cache_bounds(self) -> QRectF:
        bounds = QRectF(0.0, 0.0, float(self.width()), float(self.height()))
        for stroke in self._strokes:
            stroke_bounds = stroke.ribbon_path.boundingRect()
            if stroke_bounds.isEmpty():
                stroke_bounds = stroke.path.boundingRect()
            if not stroke_bounds.isEmpty():
                bounds = bounds.united(stroke_bounds.adjusted(-12.0, -12.0, 12.0, 12.0))
        for _serial, mask in self._erase_masks:
            mask_bounds = mask.boundingRect()
            if not mask_bounds.isEmpty():
                bounds = bounds.united(mask_bounds.adjusted(-8.0, -8.0, 8.0, 8.0))
        left = math.floor((bounds.left() - 32.0) / 32.0) * 32.0
        top = math.floor((bounds.top() - 32.0) / 32.0) * 32.0
        right = math.ceil((bounds.right() + 32.0) / 32.0) * 32.0
        bottom = math.ceil((bounds.bottom() + 32.0) / 32.0) * 32.0
        return QRectF(left, top, max(32.0, right - left), max(32.0, bottom - top))

    def _ensure_stroke_cache(self) -> QImage:
        if not self._stroke_cache_dirty and self._cache_dimensions_match():
            return self._stroke_cache
        bounds = self._stroke_cache_bounds()
        self._cache_origin_x = bounds.left()
        self._cache_origin_y = bounds.top()
        ratio = max(1.0, float(self.devicePixelRatioF()))
        cache = QImage(
            max(1, round(bounds.width() * ratio)),
            max(1, round(bounds.height() * ratio)),
            QImage.Format.Format_ARGB32_Premultiplied,
        )
        cache.setDevicePixelRatio(ratio)
        cache.fill(Qt.GlobalColor.transparent)
        cache_painter = QPainter(cache)
        cache_painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cache_painter.translate(-bounds.left(), -bounds.top())
        self._paint_strokes_with_masks(cache_painter)
        cache_painter.end()
        self._stroke_cache = cache
        self._stroke_cache_dirty = False
        self._cache_rebuild_count += 1
        return cache

    def _ensure_cache_covers(self, required: QRectF) -> None:
        if self._stroke_cache is None or self._stroke_cache_dirty:
            return
        ratio = max(1.0, float(self.devicePixelRatioF()))
        current = QRectF(
            self._cache_origin_x,
            self._cache_origin_y,
            self._stroke_cache.width() / ratio,
            self._stroke_cache.height() / ratio,
        )
        if current.contains(required):
            return
        expanded = current.united(required.adjusted(-48.0, -48.0, 48.0, 48.0))
        left = math.floor((expanded.left() - 32.0) / 32.0) * 32.0
        top = math.floor((expanded.top() - 32.0) / 32.0) * 32.0
        right = math.ceil((expanded.right() + 32.0) / 32.0) * 32.0
        bottom = math.ceil((expanded.bottom() + 32.0) / 32.0) * 32.0
        new_bounds = QRectF(left, top, max(32.0, right - left), max(32.0, bottom - top))
        expanded_cache = QImage(
            max(1, round(new_bounds.width() * ratio)),
            max(1, round(new_bounds.height() * ratio)),
            QImage.Format.Format_ARGB32_Premultiplied,
        )
        expanded_cache.setDevicePixelRatio(ratio)
        expanded_cache.fill(Qt.GlobalColor.transparent)
        cache_painter = QPainter(expanded_cache)
        cache_painter.drawImage(
            QPointF(self._cache_origin_x - new_bounds.left(), self._cache_origin_y - new_bounds.top()),
            self._stroke_cache,
        )
        cache_painter.end()
        self._stroke_cache = expanded_cache
        self._cache_origin_x = new_bounds.left()
        self._cache_origin_y = new_bounds.top()

    def _append_stroke_to_cache(self, stroke: Stroke) -> bool:
        if self._stroke_cache_dirty or not self._cache_dimensions_match():
            return False
        stroke_bounds = stroke.ribbon_path.boundingRect()
        if stroke_bounds.isEmpty():
            stroke_bounds = stroke.path.boundingRect()
        if not stroke_bounds.isEmpty():
            self._ensure_cache_covers(stroke_bounds.adjusted(-8.0, -8.0, 8.0, 8.0))
        cache_painter = QPainter(self._stroke_cache)
        cache_painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cache_painter.translate(-self._cache_origin_x, -self._cache_origin_y)
        self._draw_stroke(cache_painter, stroke)
        cache_painter.end()
        return True

    def _paint_strokes_with_masks(self, painter: QPainter) -> None:
        masks = sorted(self._erase_masks, key=lambda item: item[0])
        mask_index = 0
        for stroke in self._strokes:
            while mask_index < len(masks) and masks[mask_index][0] < stroke.serial:
                self._paint_erase_mask(painter, masks[mask_index][1])
                mask_index += 1
            self._draw_stroke(painter, stroke)
        while mask_index < len(masks):
            self._paint_erase_mask(painter, masks[mask_index][1])
            mask_index += 1

    @staticmethod
    def _paint_erase_mask(painter: QPainter, mask: QPainterPath) -> None:
        painter.save()
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 255))
        painter.drawPath(mask)
        painter.restore()

    def _erase_from_stroke_cache(self, shape: QPainterPath) -> None:
        if self._stroke_cache_dirty or not self._cache_dimensions_match():
            return
        cache_painter = QPainter(self._stroke_cache)
        cache_painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        cache_painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationOut)
        cache_painter.setPen(Qt.PenStyle.NoPen)
        cache_painter.setBrush(QColor(0, 0, 0, 255))
        cache_painter.translate(-self._cache_origin_x, -self._cache_origin_y)
        cache_painter.drawPath(shape)
        cache_painter.end()

    def _shift_ink_with_wheel(
        self,
        vertical_delta: int,
        horizontal_delta: int,
        pixel_y: int,
        pixel_x: int,
    ) -> None:
        if pixel_y:
            shift_y = pixel_y
        else:
            lines = ctypes.c_uint(3)
            self._user32.SystemParametersInfoW(104, 0, ctypes.byref(lines), 0)
            line_count = int(lines.value)
            if line_count == 0 or line_count == 0xFFFFFFFF:
                line_count = max(3, min(12, round(self.height() / 120.0)))
            shift_y = round((vertical_delta / 120.0) * line_count * 33.0)
        if pixel_x:
            shift_x = -pixel_x
        else:
            chars = ctypes.c_uint(3)
            self._user32.SystemParametersInfoW(108, 0, ctypes.byref(chars), 0)
            char_count = int(chars.value) if int(chars.value) not in (0, 0xFFFFFFFF) else 3
            shift_x = -round((horizontal_delta / 120.0) * char_count * 8.0)
        if not shift_x and not shift_y:
            return
        self._ink_offset_x += shift_x
        self._ink_offset_y += shift_y
        self.update()

    @staticmethod
    def _bounds_around_points(points: list[QPointF], padding: float):
        min_x = min(point.x() for point in points)
        max_x = max(point.x() for point in points)
        min_y = min(point.y() for point in points)
        max_y = max(point.y() for point in points)
        return QRectF(
            min_x - padding,
            min_y - padding,
            max_x - min_x + padding * 2.0,
            max_y - min_y + padding * 2.0,
        ).toAlignedRect()

    def _selection_rect(self) -> QRectF:
        return QRectF(self._rectangle_start, self._rectangle_current).normalized()

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 1))
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
        cache = self._ensure_stroke_cache()
        painter.drawImage(
            QPointF(self._cache_origin_x + self._ink_offset_x, self._cache_origin_y + self._ink_offset_y),
            cache,
        )
        painter.save()
        painter.translate(self._ink_offset_x, self._ink_offset_y)
        if self._current is not None:
            self._draw_live_stroke(painter, self._current)
        if self._interactive and self._eraser_cursor is not None:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(0, 0, 0, 110), 4.0))
            painter.drawEllipse(self._eraser_cursor, self._eraser_radius, self._eraser_radius)
            painter.setPen(QPen(QColor(255, 255, 255, 235), 2.4))
            painter.drawEllipse(self._eraser_cursor, self._eraser_radius, self._eraser_radius)
        painter.restore()
        if self._interactive and self._rectangle_selecting:
            selection = self._selection_rect()
            painter.fillRect(selection, QColor(22, 119, 255, 34))
            selection_pen = QPen(QColor("#1677FF"), 1.5, Qt.PenStyle.DashLine)
            selection_pen.setCapStyle(Qt.PenCapStyle.SquareCap)
            painter.setPen(selection_pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(selection)

    @staticmethod
    def _draw_stroke(painter: QPainter, stroke: Stroke) -> None:
        if not stroke.points:
            return
        if not stroke.ribbon_path.isEmpty():
            painter.fillPath(stroke.ribbon_path, stroke.color)
            return
        if len(stroke.points) == 1:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(stroke.color)
            painter.drawEllipse(stroke.points[0], stroke.width / 2.0, stroke.width / 2.0)
            return
        pen = QPen(stroke.color, stroke.width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(stroke.path)

    @staticmethod
    def _draw_live_stroke(painter: QPainter, stroke: Stroke) -> None:
        if not stroke.points:
            return
        if len(stroke.points) == 1:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(stroke.color)
            painter.drawEllipse(stroke.points[0], stroke.width / 2.0, stroke.width / 2.0)
            return
        pen = QPen(stroke.color, stroke.width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(stroke.live_path)

    def _dynamic_width(self, start: QPointF, end: QPointF) -> float:
        dx = end.x() - start.x()
        dy = end.y() - start.y()
        distance = math.hypot(dx, dy)
        speed = max(0.0, min(1.0, (distance - 1.4) / 18.0))
        downward = max(-1.0, min(1.0, dy / distance)) if distance > 0.001 else 0.0
        calligraphy = 0.95 + 0.24 * downward
        pressure = 1.0 + 0.10 * (1.0 - speed)
        return max(0.65, self._pen_width * calligraphy * pressure)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if not self._interactive:
            event.ignore()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            if self._rectangle_erase_mode:
                self._begin_rectangle_erase(event.position())
                event.accept()
                return
            world_position = self._screen_to_world(event.position())
            self._smoother.reset()
            first = self._smoother.add(world_position, force=True) or world_position
            self._current = Stroke(
                QColor(self._pen_color),
                self._pen_width,
                [first],
                [max(0.75, self._pen_width * 0.78)],
            )
            self._current.rebuild_live_path()
            self._update_world_rect(self._bounds_around_points([first], self._pen_width + 6.0))
            event.accept()
        elif event.button() == Qt.MouseButton.RightButton:
            self._begin_erase(self._screen_to_world(event.position()))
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
        padding = max(self._current.widths[-4:]) / 2.0 + 8.0
        self._update_world_rect(self._bounds_around_points(self._current.points[-4:], padding))

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._rectangle_selecting and event.buttons() & Qt.MouseButton.LeftButton:
            self._update_rectangle_erase(event.position())
            event.accept()
            return
        if self._erasing and event.buttons() & Qt.MouseButton.RightButton:
            self._update_eraser(self._screen_to_world(event.position()))
            event.accept()
            return
        if self._current is not None and event.buttons() & Qt.MouseButton.LeftButton:
            coalesced = event.points()
            positions = [QPointF(point.position()) for point in coalesced] if coalesced else [event.position()]
            for position in positions:
                self._append_point(self._screen_to_world(position))
            event.accept()
            return
        event.ignore()

    def _finish_left_stroke(self, position: QPointF) -> None:
        if self._current is None:
            return
        final_point = self._smoother.add(position, force=True)
        if final_point is not None:
            last_point = self._current.points[-1]
            if math.hypot(final_point.x() - last_point.x(), final_point.y() - last_point.y()) > 1.2:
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
        self._stroke_serial += 1
        finished.serial = self._stroke_serial
        finished.rebuild_path()
        self._strokes.append(finished)
        self._actions.append(("add", finished))
        self._append_stroke_to_cache(finished)
        self._redo_stack.clear()
        self._emit_history()
        stroke_bounds = finished.path.boundingRect().adjusted(-4.0, -4.0, 4.0, 4.0)
        self._update_world_rect(stroke_bounds.toAlignedRect())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._rectangle_selecting:
            self._finish_rectangle_erase(event.position())
            event.accept()
            return
        if event.button() == Qt.MouseButton.LeftButton and self._current is not None:
            self._finish_left_stroke(self._screen_to_world(event.position()))
            event.accept()
            return
        if event.button() == Qt.MouseButton.RightButton and self._erasing:
            self._finish_erase(self._screen_to_world(event.position()))
            event.accept()
            return
        event.ignore()

    def contextMenuEvent(self, event) -> None:
        event.accept()

    def _begin_rectangle_erase(self, position: QPointF) -> None:
        self._rectangle_selecting = True
        self._rectangle_start = QPointF(position)
        self._rectangle_current = QPointF(position)
        self._rectangle_before = clone_strokes(self._strokes)
        self._rectangle_masks_before = clone_erase_masks(self._erase_masks)
        self.update(self._bounds_around_points([position], 5.0))

    def _update_rectangle_erase(self, position: QPointF) -> None:
        old_selection = self._selection_rect().adjusted(-4.0, -4.0, 4.0, 4.0)
        self._rectangle_current = QPointF(position)
        new_selection = self._selection_rect().adjusted(-4.0, -4.0, 4.0, 4.0)
        self.update(old_selection.united(new_selection).toAlignedRect())

    def _finish_rectangle_erase(self, position: QPointF) -> None:
        self._rectangle_current = QPointF(position)
        selection = self._selection_rect()
        self._rectangle_selecting = False
        if selection.width() >= 3.0 and selection.height() >= 3.0:
            shape = QPainterPath()
            shape.addRect(selection.translated(-self._ink_offset_x, -self._ink_offset_y))
            if self._apply_eraser_shape(shape):
                self._erase_masks.append((self._stroke_serial, QPainterPath(shape)))
                after_strokes = clone_strokes(self._strokes)
                after_masks = clone_erase_masks(self._erase_masks)
                self._actions.append(
                    ("erase", (self._rectangle_before, self._rectangle_masks_before, after_strokes, after_masks))
                )
                self._redo_stack.clear()
                self._emit_history()
        self._rectangle_before = []
        self._rectangle_masks_before = []
        self.update(selection.adjusted(-5.0, -5.0, 5.0, 5.0).toAlignedRect())

    def _begin_erase(self, position: QPointF) -> None:
        self._erasing = True
        self._eraser_start = QPointF(position)
        self._eraser_points = [QPointF(position)]
        self._eraser_moved = False
        self._eraser_before = clone_strokes(self._strokes)
        self._eraser_masks_before = clone_erase_masks(self._erase_masks)
        self._eraser_changed = False
        self._eraser_cursor = QPointF(position)
        self._update_world_rect(self._bounds_around_points([position], self._eraser_radius + 6.0))

    def _update_eraser(self, position: QPointF) -> None:
        previous_cursor = self._eraser_cursor
        point = QPointF(position)
        self._eraser_cursor = point
        if not self._eraser_moved:
            if math.hypot(point.x() - self._eraser_start.x(), point.y() - self._eraser_start.y()) < 2.0:
                covered = [self._eraser_start, point]
                if previous_cursor is not None:
                    covered.append(previous_cursor)
                self._update_world_rect(self._bounds_around_points(covered, self._eraser_radius + 7.0))
                return
            self._eraser_moved = True
        last = self._eraser_points[-1]
        covered = [last, point]
        if previous_cursor is not None:
            covered.append(previous_cursor)
        if math.hypot(point.x() - last.x(), point.y() - last.y()) >= 2.0:
            self._eraser_points.append(point)
            self._apply_eraser_shape(self._eraser_shape([last, point]))
        self._update_world_rect(self._bounds_around_points(covered, self._eraser_radius + 7.0))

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

    def _apply_eraser_shape(self, shape: QPainterPath) -> bool:
        if shape.isEmpty():
            return False
        self._erase_from_stroke_cache(shape)
        self._eraser_changed = True
        return True

    def _erase_whole_stroke_at(self, position: QPointF) -> None:
        for index in range(len(self._strokes) - 1, -1, -1):
            stroke = self._strokes[index]
            if len(stroke.points) == 1:
                distance = math.hypot(position.x() - stroke.points[0].x(), position.y() - stroke.points[0].y())
                hit = distance <= self._eraser_radius + stroke.width / 2.0
            else:
                hit_area = QPainterPathStroker()
                hit_area.setWidth(stroke.width + self._eraser_radius * 2.0)
                hit_area.setCapStyle(Qt.PenCapStyle.RoundCap)
                hit_area.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
                hit = hit_area.createStroke(stroke.path).contains(position)
            if hit:
                del self._strokes[index]
                self._eraser_changed = True
                self._invalidate_stroke_cache()
                return

    def _finish_erase(self, position: QPointF) -> None:
        if self._eraser_moved:
            last = self._eraser_points[-1]
            if math.hypot(position.x() - last.x(), position.y() - last.y()) >= 0.8:
                self._eraser_points.append(QPointF(position))
                self._apply_eraser_shape(self._eraser_shape([last, QPointF(position)]))
            self._erase_masks.append((self._stroke_serial, self._eraser_shape(self._eraser_points)))
        else:
            self._erase_whole_stroke_at(self._eraser_start)

        self._erasing = False
        self._eraser_cursor = None
        if self._eraser_changed:
            after_strokes = clone_strokes(self._strokes)
            after_masks = clone_erase_masks(self._erase_masks)
            self._actions.append(
                ("erase", (self._eraser_before, self._eraser_masks_before, after_strokes, after_masks))
            )
            self._redo_stack.clear()
            self._emit_history()
        self._eraser_before = []
        self._eraser_masks_before = []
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
            strokes, masks = payload
            self._strokes = clone_strokes(strokes)
            self._erase_masks = clone_erase_masks(masks)
        elif kind == "erase":
            before_strokes, before_masks, _after_strokes, _after_masks = payload
            self._strokes = clone_strokes(before_strokes)
            self._erase_masks = clone_erase_masks(before_masks)
        self._invalidate_stroke_cache()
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
            self._erase_masks.clear()
        elif kind == "erase":
            _before_strokes, _before_masks, after_strokes, after_masks = payload
            self._strokes = clone_strokes(after_strokes)
            self._erase_masks = clone_erase_masks(after_masks)
        self._invalidate_stroke_cache()
        self._actions.append(action)
        self._emit_history()
        self.update()

    def clear(self) -> None:
        if not self._strokes:
            return
        self._current = None
        self._actions.append(("clear", (clone_strokes(self._strokes), clone_erase_masks(self._erase_masks))))
        self._redo_stack.clear()
        self._strokes.clear()
        self._erase_masks.clear()
        self._invalidate_stroke_cache()
        self._emit_history()
        self.update()

    def _emit_history(self) -> None:
        self.historyChanged.emit(bool(self._actions), bool(self._redo_stack), bool(self._strokes))

