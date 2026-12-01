# -*- coding: utf-8 -*-
"""应用品牌图标：程序化绘制（渐变圆角方块 + 白色文档 + 互换箭头徽标）"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QBrush, QColor, QConicalGradient, QIcon, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap, QPolygonF)


def brand_pixmap(px: int = 256) -> QPixmap:
    """4x 超采样渲染后缩小：小尺寸（16/24/32）下边缘与细节更清晰，不糊"""
    ss = max(px * 4, 256)
    pm = QPixmap(ss, ss)
    pm.fill(Qt.transparent)
    _paint_brand(pm, ss)
    if ss == px:
        return pm
    return QPixmap(pm.scaled(px, px, Qt.IgnoreAspectRatio, Qt.SmoothTransformation))


def _paint_brand(pm: QPixmap, px: int):
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)

    # 背景：对角渐变圆角方块
    grad = QLinearGradient(0, 0, px, px)
    grad.setColorAt(0.0, QColor("#4F8CFF"))
    grad.setColorAt(1.0, QColor("#1E56D6"))
    path = QPainterPath()
    r = px * 0.22
    path.addRoundedRect(QRectF(0, 0, px, px), r, r)
    p.fillPath(path, QBrush(grad))

    # 白色文档（带折角）
    dx, dy = px * 0.26, px * 0.20
    dw, dh = px * 0.42, px * 0.56
    fold = px * 0.10
    doc = QPainterPath()
    doc.moveTo(dx, dy)
    doc.lineTo(dx + dw - fold, dy)
    doc.lineTo(dx + dw, dy + fold)
    doc.lineTo(dx + dw, dy + dh)
    doc.lineTo(dx, dy + dh)
    doc.closeSubpath()
    p.fillPath(doc, QColor("white"))
    foldp = QPolygonF([QPointF(dx + dw - fold, dy), QPointF(dx + dw, dy + fold),
                       QPointF(dx + dw - fold, dy + fold)])
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#BBD0F7"))
    p.drawPolygon(foldp)
    # 文档上的文字行
    p.setBrush(QColor("#C7D6F5"))
    for i, w in enumerate((0.62, 0.78, 0.55)):
        p.drawRoundedRect(QRectF(dx + dw * 0.14, dy + dh * (0.28 + i * 0.17),
                                 dw * w, dh * 0.085), dh * 0.04, dh * 0.04)

    # 右下角互换箭头徽标
    cx, cy, cr = px * 0.70, px * 0.72, px * 0.19
    badge = QPainterPath()
    badge.addEllipse(QPointF(cx, cy), cr, cr)
    p.fillPath(badge, QColor("#FF8A3D"))
    pen = QPen(QColor("white"), px * 0.035, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    aw = cr * 1.05   # 箭杆长度
    ay1, ay2 = cy - cr * 0.42, cy + cr * 0.42
    # 上箭头（向右）
    p.drawLine(QPointF(cx - aw / 2, ay1), QPointF(cx + aw / 2 - cr * 0.3, ay1))
    p.drawLine(QPointF(cx + aw / 2 - cr * 0.42, ay1 - cr * 0.24), QPointF(cx + aw / 2 - cr * 0.16, ay1))
    p.drawLine(QPointF(cx + aw / 2 - cr * 0.42, ay1 + cr * 0.24), QPointF(cx + aw / 2 - cr * 0.16, ay1))
    # 下箭头（向左）
    p.drawLine(QPointF(cx + aw / 2, ay2), QPointF(cx - aw / 2 + cr * 0.3, ay2))
    p.drawLine(QPointF(cx - aw / 2 + cr * 0.42, ay2 - cr * 0.24), QPointF(cx - aw / 2 + cr * 0.16, ay2))
    p.drawLine(QPointF(cx - aw / 2 + cr * 0.42, ay2 + cr * 0.24), QPointF(cx - aw / 2 + cr * 0.16, ay2))
    p.end()


def app_icon() -> QIcon:
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(brand_pixmap(s))
    return icon
