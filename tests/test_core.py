from __future__ import annotations

import ctypes
import math
import sys

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, QSettings, Qt
from PySide6.QtGui import QColor, QKeyEvent, QMouseEvent, QWheelEvent
from PySide6.QtGui import QPainterPath
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

from desktop_canvas.hotkeys import HotkeyManager
from desktop_canvas.ink_canvas import (
    GWL_EXSTYLE,
    WS_EX_LAYERED,
    WS_EX_NOACTIVATE,
    WS_EX_TRANSPARENT,
    AdaptivePointSmoother,
    InkCanvas,
    build_smooth_path,
    Stroke,
    _make_brush_cursor,
    build_ribbon_path,
    centered_smooth_stroke,
    sample_smooth_stroke,
    trim_tail_hooks,
)
from desktop_canvas.i18n import get_language, set_language, tr
from desktop_canvas.settings_dialog import SettingsDialog, ShortcutCaptureButton
from desktop_canvas.settings_store import SettingsStore
from desktop_canvas.shortcuts import HotkeySpec
from desktop_canvas.toolbar import ToolbarWindow
from desktop_canvas.wheel_router import WheelRouter


@pytest.fixture(scope="session")
def app():
    application = QApplication.instance() or QApplication([])
    yield application


def _send_mouse(widget, event_type, position, button, buttons):
    local = QPointF(position)
    global_pos = QPointF(widget.mapToGlobal(position.toPoint()))
    event = QMouseEvent(event_type, local, global_pos, button, buttons, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(widget, event)


def _draw_stroke(widget, points):
    _send_mouse(widget, QEvent.Type.MouseButtonPress, points[0], Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    for point in points[1:-1]:
        _send_mouse(widget, QEvent.Type.MouseMove, point, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)
    _send_mouse(widget, QEvent.Type.MouseButtonRelease, points[-1], Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton)


def _right_click(widget, point):
    _send_mouse(widget, QEvent.Type.MouseButtonPress, point, Qt.MouseButton.RightButton, Qt.MouseButton.RightButton)
    _send_mouse(widget, QEvent.Type.MouseButtonRelease, point, Qt.MouseButton.RightButton, Qt.MouseButton.NoButton)


def _right_drag(widget, points):
    _send_mouse(widget, QEvent.Type.MouseButtonPress, points[0], Qt.MouseButton.RightButton, Qt.MouseButton.RightButton)
    for point in points[1:-1]:
        _send_mouse(widget, QEvent.Type.MouseMove, point, Qt.MouseButton.NoButton, Qt.MouseButton.RightButton)
    _send_mouse(widget, QEvent.Type.MouseButtonRelease, points[-1], Qt.MouseButton.RightButton, Qt.MouseButton.NoButton)


def _path_reaches(path: QPainterPath, point: QPointF, radius: float = 1.5) -> bool:
    probe = QPainterPath()
    probe.addEllipse(point, radius, radius)
    return path.intersects(probe)


def _canvas_alpha_at(canvas, point: QPointF) -> int:
    image = canvas.grab().toImage()
    ratio = image.devicePixelRatio()
    return image.pixelColor(round(point.x() * ratio), round(point.y() * ratio)).alpha()


def test_hotkey_parse_and_qt_conversion():
    spec = HotkeySpec.parse("ctrl+shift+F9")
    assert spec.text() == "Ctrl+Shift+F9"
    assert spec.virtual_key == 0x78

    converted = HotkeySpec.from_qt(
        int(Qt.Key.Key_D),
        Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier,
    )
    assert converted is not None
    assert converted.text() == "Ctrl+Alt+D"

    with pytest.raises(ValueError):
        HotkeySpec.parse("D")
    with pytest.raises(ValueError):
        HotkeySpec.parse("Hyper+D")


def test_smooth_path_uses_all_sampled_points():
    points = [QPointF(0, 0), QPointF(15, 24), QPointF(36, 18), QPointF(60, 35), QPointF(90, 20)]
    path = build_smooth_path(points)
    assert not path.isEmpty()
    assert path.elementAt(0).isMoveTo()
    assert path.currentPosition() == points[-1]
    assert path.elementCount() >= len(points)


def test_centered_smoothing_rejects_jitter_without_tip_lag():
    smoother = AdaptivePointSmoother()
    raw_points = [QPointF(index * 5.0, 100.0 + (3.0 if index % 2 else -3.0)) for index in range(80)]
    sampled = [point for raw in raw_points if (point := smoother.add(raw)) is not None]
    assert sampled[-1] == raw_points[-1]
    smoothed, smoothed_widths = centered_smooth_stroke(sampled, [2.0] * len(sampled))
    assert smoothed[0] == raw_points[0]
    assert smoothed[-1] == raw_points[-1]
    assert len(smoothed_widths) == len(smoothed)
    assert max(abs(point.y() - 100.0) for point in smoothed[2:-2]) < 0.01

    live = Stroke(QColor("#1677FF"), 3.0, sampled, [2.0] * len(sampled))
    live.rebuild_live_path()
    assert live.live_path.currentPosition() == raw_points[-1]

    smooth_line = AdaptivePointSmoother()
    straight = [point for index in range(30) if (point := smooth_line.add(QPointF(index * 6.0, 50.0))) is not None]
    assert all(abs(point.y() - 50.0) < 0.001 for point in straight)


def test_ribbon_path_has_no_overlap_holes(app):
    points = [QPointF(10 + index * 12, 30 + index * 2) for index in range(8)]
    ribbon = build_ribbon_path(points, [1.8, 3.0, 3.2, 3.0, 2.7, 2.4, 2.1, 1.6])
    assert ribbon.contains(points[4])
    assert _path_reaches(ribbon, points[0])
    assert _path_reaches(ribbon, points[-1])


def test_curved_ribbon_uses_one_smooth_boundary_without_joint_blobs(app):
    points = [QPointF(20 + index * 12, 100 + 45 * math.sin(index / 4.0)) for index in range(16)]
    widths = [2.8] * len(points)
    sampled_points, _sampled_widths = sample_smooth_stroke(points, widths)
    ribbon = build_ribbon_path(points, widths)
    assert ribbon.contains(sampled_points[len(sampled_points) // 2])
    assert ribbon.elementCount() < len(sampled_points) * 2.5 + 16


def test_calligraphy_width_is_heavier_on_downstrokes_than_upstrokes(app):
    canvas = InkCanvas()
    canvas.set_pen_style(QColor("#1D2939"), 3.0)
    start = QPointF(100, 100)
    downward = canvas._dynamic_width(start, QPointF(100, 105))
    horizontal = canvas._dynamic_width(start, QPointF(105, 100))
    upward = canvas._dynamic_width(start, QPointF(100, 95))
    assert downward > horizontal > upward
    assert downward / upward < 2.0
    canvas.close()


def test_quadratic_sampling_rounds_letter_corners_and_cursor_is_small(app):
    points = [QPointF(0, 0), QPointF(0, 30), QPointF(30, 30)]
    sampled_points, sampled_widths = sample_smooth_stroke(points, [2.2, 3.0, 1.8])
    assert len(sampled_points) > len(points)
    assert sampled_points[0] == points[0]
    assert sampled_points[-1] == points[-1]
    assert len(sampled_widths) == len(sampled_points)
    assert not any(point.x() == 0 and point.y() == 30 for point in sampled_points[1:-1])
    assert _make_brush_cursor().pixmap().width() == 22


def test_tiny_release_hook_is_trimmed_but_straight_continuation_is_kept():
    hooked = [QPointF(0, 0), QPointF(20, 0), QPointF(40, 0), QPointF(41.5, 4.2)]
    points, widths = trim_tail_hooks(hooked, [2.0] * len(hooked))
    assert points[-1] == QPointF(40, 0)
    assert len(widths) == len(points)

    straight = [QPointF(0, 0), QPointF(20, 0), QPointF(40, 0), QPointF(45, 0)]
    kept, _widths = trim_tail_hooks(straight, [2.0] * len(straight))
    assert kept[-1] == QPointF(45, 0)


def test_wheel_router_injects_vertical_and_horizontal_deltas():
    class FakeBackend:
        def __init__(self):
            self.calls = []

        def inject_wheel(self, vertical_delta, horizontal_delta):
            self.calls.append((vertical_delta, horizontal_delta))
            return True

    backend = FakeBackend()
    router = WheelRouter(backend)
    assert router.forward(120, -240)
    assert backend.calls == [(120, -240)]


@pytest.mark.skipif(sys.platform != "win32", reason="Windows overlay behavior")
def test_canvas_wheel_event_is_forwarded_while_drawing(app):
    class FakeRouter:
        def __init__(self):
            self.calls = []

        def forward(self, vertical_delta, horizontal_delta=0):
            self.calls.append((vertical_delta, horizontal_delta))
            return True

    canvas = InkCanvas()
    assert canvas._eraser_radius == 10.0
    canvas.setGeometry(80, 80, 900, 650)
    canvas.show_in_mode(True)
    app.processEvents()
    fake = FakeRouter()
    canvas._wheel_router = fake
    event = QWheelEvent(
        QPointF(100, 100),
        QPointF(100, 100),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.ScrollUpdate,
        False,
    )
    event.ignore()
    QApplication.sendEvent(canvas, event)
    assert event.isAccepted()
    assert fake.calls == [(120, 0)]
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    handle = int(canvas.winId())
    assert int(user32.GetWindowLongPtrW(handle, GWL_EXSTYLE)) & WS_EX_TRANSPARENT
    QTest.qWait(150)
    assert not int(user32.GetWindowLongPtrW(handle, GWL_EXSTYLE)) & WS_EX_TRANSPARENT
    canvas.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows overlay behavior")
def test_canvas_ink_can_follow_wheel_scroll_without_cache_rebuild(app):
    class FakeRouter:
        def forward(self, vertical_delta, horizontal_delta=0):
            return True

    canvas = InkCanvas()
    canvas.setGeometry(80, 80, 900, 650)
    canvas.set_pen_style(QColor("#1677FF"), 3.0)
    canvas.show_in_mode(True)
    app.processEvents()
    canvas.grab()
    baseline = canvas._cache_rebuild_count
    _draw_stroke(canvas, [QPointF(150 + index * 5, 200) for index in range(20)])
    assert _canvas_alpha_at(canvas, QPointF(190, 200)) > 50
    assert canvas._cache_rebuild_count == baseline

    canvas._wheel_router = FakeRouter()
    canvas.set_follow_wheel_scroll(True)
    event = QWheelEvent(
        QPointF(190, 200),
        QPointF(190, 200),
        QPoint(0, 0),
        QPoint(0, 120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.ScrollUpdate,
        False,
    )
    QApplication.sendEvent(canvas, event)
    QTest.qWait(130)
    assert canvas._ink_offset_y > 0
    assert canvas._cache_rebuild_count == baseline
    assert _canvas_alpha_at(canvas, QPointF(190, 200)) <= 5
    assert _canvas_alpha_at(canvas, QPointF(190, 200 + canvas._ink_offset_y)) > 50

    _draw_stroke(canvas, [QPointF(150, 350), QPointF(190, 350), QPointF(230, 350)])
    assert canvas.stroke_count == 2
    assert _canvas_alpha_at(canvas, QPointF(190, 350)) > 50
    canvas.set_rectangle_erase_mode(True)
    _draw_stroke(canvas, [QPointF(165, 330), QPointF(190, 350), QPointF(215, 370)])
    assert _canvas_alpha_at(canvas, QPointF(190, 350)) <= 5
    assert len(canvas._erase_masks) == 1
    canvas.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows overlay behavior")
def test_ink_survives_scrolling_beyond_screen_and_back(app):
    canvas = InkCanvas()
    canvas.setGeometry(80, 80, 900, 650)
    canvas.set_pen_style(QColor("#1677FF"), 3.0)
    canvas.show_in_mode(True)
    app.processEvents()
    canvas.grab()
    _draw_stroke(canvas, [QPointF(180, 220), QPointF(220, 220), QPointF(260, 220)])
    baseline = canvas._cache_rebuild_count
    cached_layer = canvas._stroke_cache
    assert _canvas_alpha_at(canvas, QPointF(220, 220)) > 50

    canvas._shift_ink_with_wheel(2400, 0, 0, 0)
    assert canvas._ink_offset_y > canvas.height()
    assert _canvas_alpha_at(canvas, QPointF(220, 220)) <= 5
    canvas._shift_ink_with_wheel(-2400, 0, 0, 0)

    assert canvas._ink_offset_y == 0
    assert canvas._stroke_cache is cached_layer
    assert canvas._cache_rebuild_count == baseline
    assert _canvas_alpha_at(canvas, QPointF(220, 220)) > 50
    canvas.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows overlay behavior")
def test_canvas_drawing_history_and_click_through(app):
    canvas = InkCanvas()
    canvas.setGeometry(80, 80, 900, 650)
    canvas.set_pen_style(QColor("#F04438"), 7.0)
    canvas.show_in_mode(True)
    app.processEvents()

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    handle = int(canvas.winId())
    normal_style = int(user32.GetWindowLongPtrW(handle, GWL_EXSTYLE))
    assert normal_style & WS_EX_LAYERED
    assert normal_style & WS_EX_NOACTIVATE
    assert not normal_style & WS_EX_TRANSPARENT
    blank_pixel = canvas.grab().toImage().pixelColor(10, 10)
    assert blank_pixel.alpha() == 1
    baseline_rebuilds = canvas._cache_rebuild_count
    cached_layer = canvas._stroke_cache
    assert cached_layer is not None

    _draw_stroke(canvas, [QPointF(100 + index * 9, 180 + (index % 6) * 8) for index in range(32)])
    assert canvas.stroke_count == 1
    assert canvas.has_ink
    stroke = canvas._strokes[0]
    assert not stroke.path.isEmpty()
    assert stroke.path.currentPosition() == stroke.points[-1]
    assert len(stroke.widths) == len(stroke.points)
    assert stroke.widths[-1] < max(stroke.widths)
    assert canvas._stroke_cache is cached_layer
    assert canvas._cache_rebuild_count == baseline_rebuilds

    canvas.set_interactive(False)
    app.processEvents()
    through_style = int(user32.GetWindowLongPtrW(handle, GWL_EXSTYLE))
    assert through_style & WS_EX_TRANSPARENT
    blank_pixel_through = canvas.grab().toImage().pixelColor(10, 10)
    assert blank_pixel_through.alpha() == 1

    canvas.undo()
    assert canvas.stroke_count == 0
    canvas.redo()
    assert canvas.stroke_count == 1
    canvas.clear()
    assert canvas.stroke_count == 0
    canvas.undo()
    assert canvas.stroke_count == 1

    canvas.close()
    app.processEvents()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows overlay behavior")
def test_completed_strokes_use_incremental_cache_without_full_rebuilds(app):
    canvas = InkCanvas()
    canvas.setGeometry(80, 80, 900, 650)
    canvas.set_pen_style(QColor("#1677FF"), 3.0)
    canvas.show_in_mode(True)
    app.processEvents()
    canvas.grab()
    baseline = canvas._cache_rebuild_count
    cached_layer = canvas._stroke_cache
    assert cached_layer is not None

    for row in range(12):
        points = [QPointF(90 + index * 5, 100 + row * 38 + (index % 3)) for index in range(24)]
        _draw_stroke(canvas, points)
    app.processEvents()

    assert canvas.stroke_count == 12
    assert canvas._stroke_cache is cached_layer
    assert canvas._cache_rebuild_count == baseline
    canvas.grab()
    assert canvas._cache_rebuild_count == baseline

    canvas.undo()
    canvas.grab()
    assert canvas._cache_rebuild_count == baseline + 1
    canvas.close()
    app.processEvents()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows overlay behavior")
def test_live_ink_is_visible_before_mouse_release(app):
    canvas = InkCanvas()
    canvas.setGeometry(80, 80, 900, 650)
    canvas.set_pen_style(QColor("#1677FF"), 3.0)
    canvas.show_in_mode(True)
    app.processEvents()
    canvas.grab()

    points = [QPointF(100 + index * 8, 240 + (index % 3)) for index in range(12)]
    _send_mouse(canvas, QEvent.Type.MouseButtonPress, points[0], Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton)
    for point in points[1:]:
        _send_mouse(canvas, QEvent.Type.MouseMove, point, Qt.MouseButton.NoButton, Qt.MouseButton.LeftButton)

    assert canvas._current is not None
    assert canvas._current.live_path.currentPosition() == canvas._current.points[-1]
    assert _canvas_alpha_at(canvas, canvas._current.points[-1]) > 50
    assert canvas.stroke_count == 0

    _send_mouse(canvas, QEvent.Type.MouseButtonRelease, points[-1], Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton)
    assert canvas.stroke_count == 1
    canvas.close()
    app.processEvents()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows overlay behavior")
def test_right_click_erases_whole_stroke_and_can_be_undone(app):
    canvas = InkCanvas()
    canvas.setGeometry(80, 80, 900, 650)
    canvas.set_pen_style(QColor("#1D2939"), 3.0)
    canvas.show_in_mode(True)
    app.processEvents()
    raw = [QPointF(100 + index * 8, 260 + index * 1.2) for index in range(45)]
    _draw_stroke(canvas, raw)
    assert canvas.stroke_count == 1
    hit_point = canvas._strokes[0].points[len(canvas._strokes[0].points) // 2]
    _right_click(canvas, hit_point)
    assert canvas.stroke_count == 0
    canvas.undo()
    assert canvas.stroke_count == 1
    canvas.redo()
    assert canvas.stroke_count == 0
    canvas.close()
    app.processEvents()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows overlay behavior")
def test_right_drag_erases_a_local_gap_and_preserves_both_sides(app):
    canvas = InkCanvas()
    canvas.setGeometry(80, 80, 900, 650)
    canvas.set_pen_style(QColor("#1D2939"), 3.0)
    canvas.show_in_mode(True)
    app.processEvents()
    raw = [QPointF(100 + index * 8, 320) for index in range(50)]
    _draw_stroke(canvas, raw)
    stroke = canvas._strokes[0]
    left_probe = stroke.points[4]
    right_probe = stroke.points[-5]
    center_x = (left_probe.x() + right_probe.x()) / 2.0
    _right_drag(canvas, [QPointF(center_x, 280), QPointF(center_x, 300), QPointF(center_x, 320), QPointF(center_x, 350)])
    assert canvas.stroke_count == 1
    assert len(canvas._erase_masks) == 1
    assert not canvas._strokes[0].erased
    assert _canvas_alpha_at(canvas, left_probe) > 50
    assert _canvas_alpha_at(canvas, right_probe) > 50
    assert _canvas_alpha_at(canvas, QPointF(center_x, 320)) <= 5
    canvas.undo()
    assert not canvas._erase_masks
    assert _canvas_alpha_at(canvas, QPointF(center_x, 320)) > 50
    canvas.redo()
    assert len(canvas._erase_masks) == 1
    assert _canvas_alpha_at(canvas, QPointF(center_x, 320)) <= 5
    _draw_stroke(canvas, [QPointF(center_x, 295), QPointF(center_x, 320), QPointF(center_x, 345)])
    assert canvas.stroke_count == 2
    assert _canvas_alpha_at(canvas, QPointF(center_x, 320)) > 50
    canvas.close()
    app.processEvents()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows overlay behavior")
def test_rectangle_selection_erases_only_the_selected_area(app):
    canvas = InkCanvas()
    canvas.setGeometry(80, 80, 900, 650)
    canvas.set_pen_style(QColor("#1677FF"), 3.0)
    canvas.show_in_mode(True)
    app.processEvents()
    canvas.grab()
    baseline = canvas._cache_rebuild_count
    raw = [QPointF(100 + index * 3, 320) for index in range(100)]
    _draw_stroke(canvas, raw)
    assert canvas._cache_rebuild_count == baseline
    stroke = canvas._strokes[0]
    left_probe = next(point for point in stroke.points if point.x() < 195)
    right_probe = next(point for point in reversed(stroke.points) if point.x() > 265)

    canvas.set_rectangle_erase_mode(True)
    assert canvas.rectangle_erase_mode
    _draw_stroke(canvas, [QPointF(200, 285), QPointF(230, 320), QPointF(260, 355)])

    assert canvas.stroke_count == 1
    assert len(canvas._erase_masks) == 1
    assert not canvas._strokes[0].erased
    assert _canvas_alpha_at(canvas, left_probe) > 50
    assert _canvas_alpha_at(canvas, right_probe) > 50
    assert _canvas_alpha_at(canvas, QPointF(230, 320)) <= 5
    canvas.grab()
    assert canvas._cache_rebuild_count == baseline

    canvas.undo()
    assert canvas.stroke_count == 1
    assert not canvas._erase_masks
    assert _canvas_alpha_at(canvas, QPointF(230, 320)) > 50
    canvas.redo()
    assert len(canvas._erase_masks) == 1
    assert _canvas_alpha_at(canvas, QPointF(230, 320)) <= 5
    canvas.set_rectangle_erase_mode(False)
    assert not canvas.rectangle_erase_mode
    _draw_stroke(canvas, [QPointF(205, 320), QPointF(230, 320), QPointF(255, 320)])
    assert canvas.stroke_count == 2
    assert _canvas_alpha_at(canvas, QPointF(230, 320)) > 50
    canvas.close()
    app.processEvents()


def test_toolbar_mode_and_history_state(app):
    toolbar = ToolbarWindow(QColor("#1677FF"), 5.0)
    settings_requests = []
    rectangle_requests = []
    toolbar.settingsRequested.connect(lambda: settings_requests.append(True))
    toolbar.rectEraseToggled.connect(rectangle_requests.append)
    toolbar.set_mode(False)
    toolbar.set_mode(True)
    toolbar.update_history(True, False, True)
    assert toolbar.undo_button.isEnabled()
    assert not toolbar.redo_button.isEnabled()
    assert toolbar.clear_button.isEnabled()
    assert toolbar.size().width() >= 760
    toolbar.settings_button.click()
    assert settings_requests == [True]
    toolbar.rect_erase_button.click()
    toolbar.rect_erase_button.click()
    assert rectangle_requests == [True, False]
    toolbar.close()


def test_shortcut_capture_button(app):
    button = ShortcutCaptureButton("Ctrl+Alt+D")
    button._begin_capture()
    event = QKeyEvent(
        QEvent.Type.KeyPress,
        Qt.Key.Key_K,
        Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier,
    )
    button.keyPressEvent(event)
    assert button.spec.text() == "Ctrl+Shift+K"
    assert not button.is_capturing


def test_settings_store_round_trip(tmp_path):
    ini = tmp_path / "settings.ini"
    store = SettingsStore(QSettings(str(ini), QSettings.Format.IniFormat))
    assert store.pen_width == 3.0
    store.canvas_hotkey = "Ctrl+Shift+J"
    store.mode_hotkey = "F10"
    store.pen_color = QColor("#12B76A")
    store.pen_width = 9
    store.language = "en_US"
    store.follow_wheel_scroll = True
    assert store.canvas_hotkey == "Ctrl+Shift+J"
    assert store.mode_hotkey == "F10"
    assert store.pen_color.name().lower() == "#12b76a"
    assert store.pen_width == 9
    assert store.language == "en_US"
    assert store.follow_wheel_scroll is True


def test_english_interface_and_language_selector(app):
    previous = get_language()
    try:
        set_language("en_US")
        assert tr("app.name") == "QingMo Desktop Canvas"
        toolbar = ToolbarWindow(QColor("#1677FF"), 3.0)
        toolbar.set_mode_hotkey("Ctrl+Alt+B")
        assert "drawing" in toolbar.mode_button.toolTip().lower()
        assert toolbar.mode_button.width() > 200

        dialog = SettingsDialog(
            "Ctrl+Alt+D",
            "Ctrl+Alt+B",
            False,
            "zh_CN",
            False,
            lambda _bindings: (True, ""),
        )
        assert dialog.windowTitle() == "QingMo Desktop Canvas Settings"
        assert dialog.language_combo.currentData() == "zh_CN"
        english_index = dialog.language_combo.findData("en_US")
        assert english_index >= 0
        dialog.language_combo.setCurrentIndex(english_index)
        dialog.follow_wheel_checkbox.setChecked(True)
        values = dialog.values()
        assert values[3] == "en_US"
        assert values[4] is True
        dialog.close()
        toolbar.close()
    finally:
        set_language(previous)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows RegisterHotKey")
def test_global_hotkey_registration_and_conflict(app):
    manager = HotkeyManager()
    first = {"canvas": HotkeySpec.parse("Ctrl+Alt+Shift+F10"), "mode": HotkeySpec.parse("F11")}
    ok, message = manager.update(first)
    assert ok, message

    ok, message = manager.update({"canvas": first["canvas"], "mode": first["canvas"]})
    assert not ok
    assert "不能相同" in message or "同一个" in message

    ok, message = manager.update({"canvas": HotkeySpec.parse("Ctrl+Alt+D"), "mode": HotkeySpec.parse("Ctrl+Alt+B")})
    assert ok, message
    manager.close()

