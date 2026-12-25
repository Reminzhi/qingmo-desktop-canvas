"""Application icon artwork."""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap


def resource_path(*parts: str) -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base = Path(sys._MEIPASS)
    else:
        base = Path(__file__).resolve().parent.parent
    return base.joinpath(*parts)


def make_icon_pixmap(size: int) -> QPixmap:
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    scale = size / 256.0
    painter.scale(scale, scale)

    background = QLinearGradient(0, 0, 256, 256)
    background.setColorAt(0.0, QColor("#278EFF"))
    background.setColorAt(1.0, QColor("#0759D9"))
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(background)
    painter.drawRoundedRect(QRectF(10, 10, 236, 236), 58, 58)

    sheen = QLinearGradient(0, 20, 0, 150)
    sheen.setColorAt(0.0, QColor(255, 255, 255, 48))
    sheen.setColorAt(1.0, QColor(255, 255, 255, 0))
    painter.setBrush(sheen)
    painter.drawRoundedRect(QRectF(23, 23, 210, 120), 45, 45)

    path = QPainterPath()
    path.moveTo(62, 176)
    path.cubicTo(93, 171, 98, 133, 130, 124)
    path.cubicTo(156, 117, 173, 128, 192, 100)
    path.cubicTo(201, 86, 203, 73, 197, 63)
    path.cubicTo(173, 49, 148, 52, 127, 68)

    glow_pen = QPen(QColor(0, 40, 130, 70), 30, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(glow_pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(path)

    ink_pen = QPen(QColor("#FFFFFF"), 20, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
    painter.setPen(ink_pen)
    painter.drawPath(path)

    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(QColor(255, 255, 255, 235))
    painter.drawEllipse(QPointF(80, 82), 8, 8)
    painter.drawEllipse(QPointF(199, 176), 6, 6)
    painter.end()
    return pixmap


def app_icon() -> QIcon:
    icon_file = resource_path("assets", "app.ico")
    if icon_file.exists():
        icon = QIcon(str(icon_file))
        if not icon.isNull():
            return icon
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(make_icon_pixmap(size))
    return icon

