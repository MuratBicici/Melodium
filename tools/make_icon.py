"""python tools/make_icon.py   ->   src/melodium/icon.png and packaging/melodium.ico"""

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QRectF, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QLinearGradient, QPainter, QPainterPath, QPen

HERE = Path(__file__).resolve().parent.parent


def gradient(x1, y1, x2, y2, first, last):
    g = QLinearGradient(x1, y1, x2, y2)
    g.setColorAt(0, QColor(first))
    g.setColorAt(1, QColor(last))
    return g


def draw(size: int) -> QImage:
    image = QImage(size, size, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size / 256, size / 256)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(gradient(0, 0, 256, 256, "#2a2f52", "#12141f"))
    p.drawRoundedRect(QRectF(8, 8, 240, 240), 58, 58)
    # a note over a sound wave
    p.setBrush(gradient(70, 60, 190, 200, "#949edb", "#ba94db"))
    p.drawEllipse(QRectF(62, 140, 58, 46))
    p.drawEllipse(QRectF(134, 122, 58, 46))
    p.drawRect(QRectF(108, 64, 12, 102))
    p.drawRect(QRectF(180, 46, 12, 102))
    beam = QPainterPath()
    beam.moveTo(108, 64)
    beam.lineTo(192, 46)
    beam.lineTo(192, 74)
    beam.lineTo(108, 92)
    beam.closeSubpath()
    p.drawPath(beam)
    wave = QPainterPath()
    wave.moveTo(40, 212)
    for i in range(1, 9):
        wave.quadTo(40 + 22 * i - 11, 212 + (-14 if i % 2 else 14), 40 + 22 * i, 212)
    pen = QPen(gradient(40, 0, 216, 0, "#ba94db", "#f4c6d7"), 9)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(wave)
    p.end()
    return image


def png(size: int) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    draw(size).save(buffer, "PNG")
    return bytes(buffer.data().data())


app = QGuiApplication(sys.argv)
draw(256).save(str(HERE / "src" / "melodium" / "icon.png"))
sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
pictures = [png(size) for size in sizes]
header, offset = struct.pack("<HHH", 0, 1, len(sizes)), 6 + 16 * len(sizes)
for size, data in zip(sizes, pictures, strict=True):
    header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
    offset += len(data)
(HERE / "packaging" / "melodium.ico").write_bytes(header + b"".join(pictures))
