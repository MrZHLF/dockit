# -*- coding: utf-8 -*-
"""涂鸦涂色本：内置分类线稿模板 + 导入素材转线稿 + 画笔/油漆桶/橡皮/喷枪/形状/贴纸
+ 撤销重做 + 打印导出。

核心特性「线内涂色」：起笔时按线稿划分的封闭区域自动生成裁剪蒙版（QRegion），
画笔/橡皮/形状/贴纸/喷枪的笔迹严格裁剪在当前区域内，永远不会涂出线框。

画布分层（自下而上）：白纸 → 涂色层 paint_img → 线稿层 line_img。
"""
import os
import random

import numpy as _np
from PIL import Image as _PILImage
from PIL import ImageDraw as _PILDraw
from PIL import ImageFilter as _PILFilter
from PIL import ImageOps as _PILOps

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import (QColor, QFont, QIcon, QImage, QPainter, QPainterPath,
                           QPageLayout, QPen, QPixmap, QRegion)
from PySide6.QtPrintSupport import QPrintPreviewDialog, QPrinter
from PySide6.QtWidgets import (QApplication, QColorDialog, QComboBox, QFileDialog,
                               QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPushButton, QScrollArea,
                               QSlider, QVBoxLayout, QWidget)

from app.core import doodle_sfx
from app.core import doodle_templates as DT

_THUMB_CACHE: dict[str, QIcon] = {}


def _thumb_icon(name: str) -> QIcon:
    """线稿缩略图图标：按显示尺寸直接渲染 + 模块级缓存
    （避免 100 张模板每次都按全尺寸 1080x1528 渲染再缩小，实测 943ms -> <100ms）"""
    if name not in _THUMB_CACHE:
        img = DT.line_layer(name, out_w=270)
        _THUMB_CACHE[name] = QIcon(QPixmap.fromImage(img.scaled(
            176, 244, Qt.KeepAspectRatio, Qt.SmoothTransformation)))
    return _THUMB_CACHE[name]
from app.core.config import Config, data_dir
from app.ui.widgets import (Card, EmptyState, PageTemplate, ghost_btn,
                            primary_btn, soft_btn)

PALETTE = [
    "#E5484D", "#F76B15", "#FFB224", "#F5D90A", "#99CF44", "#30A46C",
    "#12A594", "#05A2C2", "#0090FF", "#3E63DD", "#6E56CF", "#AB64DB",
    "#E93D82", "#C77DFF", "#FF8FA3", "#FFCDC9", "#FFD8A8", "#FFF3B8",
    "#C6F6B9", "#B5F1EC", "#BFDBFE", "#D9D5F5", "#F6C8F2", "#F2D3B3",
    "#A9825C", "#8D8D8D", "#4A5568", "#1F2329",
]
STAMPS = ["⭐", "🌈", "🌸", "❤️", "🐶", "🐱", "🍭", "🎈", "☀️", "☁️", "🍀", "🎁"]
FILL_THRESH = 38


class DoodleCanvas(QWidget):
    """分层画布：白纸 + 涂色层 + 线稿层，支持「线内涂色」区域裁剪。

    缓冲区为逻辑分辨率 1080x1528；显示时整体缩放，鼠标坐标自动映射。
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scale_f = 1.0
        self.setFixedSize(DT.CANVAS_W, DT.CANVAS_H)
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.paint_img = QImage(DT.CANVAS_W, DT.CANVAS_H,
                                QImage.Format_ARGB32_Premultiplied)
        self._cache = None
        self.paint_img.fill(Qt.transparent)
        self.line_img = QImage(DT.CANVAS_W, DT.CANVAS_H,
                               QImage.Format_ARGB32_Premultiplied)
        self.line_img.fill(Qt.transparent)
        self.tool = "brush"            # brush/fill/eraser/spray/line/rect/ellipse/stamp
        self.color = QColor("#E5484D")
        self.stroke_width = 8
        self.brush_kind = "pen"        # pen 画笔 / crayon 蜡笔 / water 水彩 / marker 马克笔
        self.stamp = "⭐"
        self._drawing = False
        self._last: QPointF | None = None
        self._anchor: QPointF | None = None   # 形状起点
        self._undo: list[bytes] = []
        self._redo: list[bytes] = []
        self.on_change = None
        # 「线内涂色」区域缓存：只依赖线稿层；填充/涂色不会改变区域划分
        self._line_snap: QImage | None = None     # 白纸+线稿 RGB 快照（填充/掩码共用）
        self._region_list: list[dict] = []        # [{"mask": np.bool, "qregion": QRegion}]
        self._active_region: QRegion | None = None
        self._region_cache: dict[tuple, dict] = {}

        # 空态引导：画布完全空白（无线稿+无涂色）时显示
        self._content_started = False
        self._empty = EmptyState("开始你的涂鸦", [
            "右侧选一张线稿模板，或「导入图片转线稿」",
            "选颜色，用 🪣 填色 / 🖍 画笔涂色（自动不出线框）",
            "涂完可打印、导出 PNG 或存入作品夹"], icon="🎨", parent=self)
        self._empty.setAttribute(Qt.WA_TransparentForMouseEvents)
        self._empty.setGeometry(self.rect())
        self._empty.setVisible(not self._content_started)

    # ---------- 显示缩放 ----------
    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "_empty"):
            self._empty.setGeometry(self.rect())

    def mark_started(self):
        """标记画布已有内容：隐藏空态引导"""
        self._content_started = True
        self._empty.setVisible(False)

    def _update_empty(self):
        self._empty.setVisible(not self._content_started)

    def set_display_scale(self, s: float):
        s = max(0.3, min(3.0, s))
        if abs(s - self._scale_f) < 0.01:
            return
        self._scale_f = s
        w = int(DT.CANVAS_W * s)
        h = int(DT.CANVAS_H * s)
        self.setFixedSize(w, h)
        # 滚动内容容器（wrap）最小尺寸跟随画布，否则滚动范围计算错误
        pw = self.parentWidget()
        if pw is not None:
            pw.setMinimumSize(w + 2, h + 2)
        self.update()

    def _logical_to_widget_rect(self, r: QRectF) -> QRect:
        sf = self._scale_f
        return QRect(int(r.x() * sf), int(r.y() * sf),
                     max(1, int(r.width() * sf)), max(1, int(r.height() * sf)))

    def _to_logical(self, pos: QPointF) -> QPointF:
        return QPointF(pos.x() / self._scale_f, pos.y() / self._scale_f)

    # ---------- 合成 ----------
    def composite(self, with_lines: bool = True) -> QImage:
        img = QImage(DT.CANVAS_W, DT.CANVAS_H, QImage.Format_ARGB32_Premultiplied)
        img.fill(DT.paper_white())
        p = QPainter(img)
        p.drawImage(0, 0, self.paint_img)
        if with_lines:
            p.drawImage(0, 0, self.line_img)
        p.end()
        return img

    def _rebuild_cache(self):
        """全量重建合成缓存（模板/清空/导入/撤销等大变化时）"""
        self._cache = self.composite()

    def _refresh_cache_rect(self, r: QRectF):
        """增量刷新缓存的一个矩形区域（笔迹/橡皮/贴纸的小改动）
        重绘该区域 = 白纸 + paint_img + line_img，避免整画布重绘（工具迟钝根因）"""
        r = r.adjusted(-4, -4, 4, 4).intersected(QRectF(0, 0, DT.CANVAS_W, DT.CANVAS_H))
        if r.width() <= 0 or r.height() <= 0 or getattr(self, '_cache', None) is None:
            return
        p = QPainter(self._cache)
        p.setClipRect(r)
        p.fillRect(r, DT.paper_white())
        p.drawImage(0, 0, self.paint_img)
        p.drawImage(0, 0, self.line_img)
        p.end()

    def paintEvent(self, ev):
        if getattr(self, "_cache", None) is None:
            self._rebuild_cache()
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, self.width(), self.height()), self._cache)
        # 形状预览（拖拽中，同样按区域裁剪）
        if self._anchor is not None and self._last is not None and \
                self.tool in ("line", "rect", "ellipse"):
            if self._active_region is not None:
                p.setClipRegion(self._active_region)
            pen = QPen(self.color, self.stroke_width, Qt.SolidLine, Qt.RoundCap,
                       Qt.RoundJoin)
            p.setPen(pen)
            self._draw_shape(p, self._anchor, self._last, self.tool)
            p.setClipping(False)

    # ---------- 线内涂色：区域掩码 ----------
    def _on_app_quit(self):
        """退出清理：释放区域缓存与快照（防关闭阶段销毁顺序问题）"""
        self._invalidate_regions()
        self._undo.clear()
        self._redo.clear()

    def _invalidate_regions(self):
        self._region_list.clear()
        self._region_cache.clear()
        self._line_snap = None
        self._active_region = None

    def _line_snapshot(self) -> QImage:
        """白纸 + 线稿 的 RGB 快照（区域划分只取决于线稿）"""
        if self._line_snap is None:
            img = QImage(DT.CANVAS_W, DT.CANVAS_H, QImage.Format_RGB888)
            img.fill(DT.paper_white())
            p = QPainter(img)
            p.drawImage(0, 0, self.line_img)
            p.end()
            self._line_snap = img
        return self._line_snap

    def _mask_to_qregion(self, mask) -> QRegion:
        reg = QRegion()
        h, w = mask.shape
        for y in range(h):
            idx = _np.flatnonzero(mask[y])
            if idx.size == 0:
                continue
            splits = _np.where(_np.diff(idx) > 1)[0]
            starts = _np.concatenate(([0], splits + 1))
            ends = _np.concatenate((splits, [idx.size - 1]))
            for a, b in zip(starts, ends):
                reg += QRect(int(idx[a]), y, int(idx[b] - idx[a] + 1), 1)
        return reg

    def _region_at(self, seed: QPointF):
        """返回包含 seed 的区域 {"mask", "qregion"}；没有则计算并缓存。
        seed 落在线稿上（不属于任何区域）时返回 None。"""
        sx, sy = int(seed.x()), int(seed.y())
        if not (0 <= sx < DT.CANVAS_W and 0 <= sy < DT.CANVAS_H):
            return None
        for r in self._region_list:
            if r["mask"][min(sy, DT.CANVAS_H - 1), min(sx, DT.CANVAS_W - 1)]:
                self._active_region = r["qregion"]
                return r
        key = (sx // 32, sy // 32)          # 粗粒度缓存键
        if key in self._region_cache:
            r = self._region_cache[key]
            self._active_region = r["qregion"]
            return r
        # 计算新区域：以 seed 在「白纸+线稿」快照上泛洪
        snap = self._line_snapshot()
        pil = _PILImage.frombuffer("RGB", (DT.CANVAS_W, DT.CANVAS_H),
                                   bytes(snap.constBits()), "raw", "RGB",
                                   snap.bytesPerLine(), 1)
        before = _np.asarray(pil).copy()
        try:
            _PILDraw.floodfill(pil, (sx, sy), (255, 0, 255), thresh=FILL_THRESH)
        except Exception:
            return None
        after = _np.asarray(pil)
        mask = _np.any(before != after, axis=2)
        if not mask.any() or not mask[sy, sx]:
            return None                          # 落在线稿上
        qregion = self._mask_to_qregion(mask)
        r = {"mask": mask, "qregion": qregion, "key": key}
        self._region_list.append(r)
        self._region_cache[key] = r
        self._active_region = qregion
        return r

    # ---------- 快照（撤销/重做） ----------
    def _snapshot(self) -> bytes:
        buf = QBuffer()
        buf.open(QIODevice.ReadWrite)
        self.paint_img.save(buf, "PNG")
        return bytes(buf.data())

    def _restore(self, data: bytes):
        img = QImage.fromData(data, "PNG")
        if not img.isNull():
            self.paint_img = img.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            self._cache = None
            self.update()

    def push_undo(self):
        self._undo.append(self._snapshot())
        if len(self._undo) > 30:
            self._undo.pop(0)
        self._redo.clear()
        if self.on_change:
            self.on_change()

    def undo(self):
        if not self._undo:
            return
        self._redo.append(self._snapshot())
        self._restore(self._undo.pop())
        if self.on_change:
            self.on_change()

    def redo(self):
        if not self._redo:
            return
        self._undo.append(self._snapshot())
        self._restore(self._redo.pop())
        if self.on_change:
            self.on_change()

    def can_undo(self):
        return bool(self._undo)

    def can_redo(self):
        return bool(self._redo)

    def clear_paint(self):
        self.push_undo()
        self.paint_img.fill(Qt.transparent)
        self._cache = None
        self.update()

    # ---------- 模板 / 导入 ----------
    def set_template(self, line_img: QImage):
        self.mark_started()
        self.push_undo()
        self._cache = None
        self.line_img = line_img
        self._invalidate_regions()
        self.update()

    def set_blank(self):
        self.mark_started()
        self.push_undo()
        self._cache = None
        self.line_img = QImage(DT.CANVAS_W, DT.CANVAS_H,
                               QImage.Format_ARGB32_Premultiplied)
        self.line_img.fill(Qt.transparent)
        self._invalidate_regions()
        self.update()

    def import_line_art(self, path: str) -> bool:
        """导入素材图片 → 自动转线稿（铅笔稿算法：灰度→反色→模糊→颜色减淡）。
        卡通图/照片均可用；线稿以深灰线条（透明底）居中铺满画布。"""
        try:
            src = _PILImage.open(path).convert("RGB")
            ratio = min(DT.CANVAS_W / src.width, DT.CANVAS_H / src.height)
            src = src.resize((max(1, int(src.width * ratio)),
                              max(1, int(src.height * ratio))),
                             _PILImage.LANCZOS)
            gray = src.convert("L")
            inv = _PILOps.invert(gray)
            blur = inv.filter(_PILFilter.GaussianBlur(6))
            g = _np.asarray(gray).astype(_np.int16)
            b = _np.asarray(blur).astype(_np.int16)
            sketch = _np.where(b == 255, 255, (g * 255 / _np.maximum(1, 255 - b)))
            alpha = (255 - sketch).clip(0, 255) * 1.25
            alpha = _np.where(alpha < 28, 0, alpha).astype(_np.uint8).clip(0, 255)
            h, w = alpha.shape
            rgba = _np.zeros((h, w, 4), dtype=_np.uint8)
            rgba[..., 0] = 58; rgba[..., 1] = 63; rgba[..., 2] = 71   # INK
            rgba[..., 3] = alpha
            line = QImage(rgba.tobytes(), w, h, w * 4,
                          QImage.Format_ARGB32_Premultiplied)
            canvas = QImage(DT.CANVAS_W, DT.CANVAS_H,
                            QImage.Format_ARGB32_Premultiplied)
            canvas.fill(Qt.transparent)
            p = QPainter(canvas)
            p.drawImage(QPointF((DT.CANVAS_W - w) / 2, (DT.CANVAS_H - h) / 2), line)
            p.end()
            self.set_template(canvas)
            return True
        except Exception:
            return False

    # ---------- 绘制操作（全部经区域裁剪） ----------
    def _painter_on_paint(self):
        p = QPainter(self.paint_img)
        p.setRenderHint(QPainter.Antialiasing)
        if self._active_region is not None:
            p.setClipRegion(self._active_region)
        return p

    def _draw_segment(self, a: QPointF, b: QPointF):
        p = self._painter_on_paint()
        if self.tool == "eraser":
            p.setCompositionMode(QPainter.CompositionMode_DestinationOut)
            pen = QPen(Qt.white, max(6, self.stroke_width * 2.2),
                       Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            p.setPen(pen)
            p.drawLine(a, b)
        elif self.tool == "brush" and self.brush_kind == "crayon":
            # 蜡笔：多条抖动细线叠加，颗粒质感
            base = max(3, self.stroke_width * 0.55)
            for k in range(3):
                jitter = random.uniform(-1.6, 1.6)
                c = QColor(self.color)
                c.setAlpha(150)
                pen = QPen(c, base + random.uniform(-0.8, 0.8),
                           Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
                p.setPen(pen)
                off = QPointF(jitter, jitter * 0.6)
                p.drawLine(a + off, b + off)
        elif self.tool == "brush" and self.brush_kind == "water":
            # 水彩：宽笔低透明度，柔和晕染感
            c = QColor(self.color)
            c.setAlpha(88)
            pen = QPen(c, max(6, self.stroke_width * 2.0),
                       Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            p.setPen(pen)
            p.drawLine(a, b)
        elif self.tool == "brush" and self.brush_kind == "marker":
            # 马克笔：宽扁高亮，平头
            c = QColor(self.color)
            c.setAlpha(130)
            pen = QPen(c, max(8, self.stroke_width * 2.4),
                       Qt.SolidLine, Qt.SquareCap, Qt.RoundJoin)
            p.setPen(pen)
            p.drawLine(a, b)
        else:
            pen = QPen(self.color, self.stroke_width, Qt.SolidLine,
                       Qt.RoundCap, Qt.RoundJoin)
            p.setPen(pen)
            p.drawLine(a, b)
        p.end()
        r = QRectF(min(a.x(), b.x()), min(a.y(), b.y()),
                   abs(a.x() - b.x()), abs(a.y() - b.y())).adjusted(
                   -self.stroke_width * 2.4, -self.stroke_width * 2.4,
                   self.stroke_width * 2.4, self.stroke_width * 2.4)
        self._refresh_cache_rect(r)
        self.update(self._logical_to_widget_rect(r))

    def _dot(self, pt: QPointF):
        self._draw_segment(pt, QPointF(pt.x() + 0.01, pt.y() + 0.01))

    def _draw_shape(self, p: QPainter, a: QPointF, b: QPointF, kind: str):
        pen = QPen(self.color, self.stroke_width, Qt.SolidLine,
                   Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        if kind == "line":
            p.drawLine(a, b)
        elif kind == "rect":
            p.drawRect(QRectF(a, b).normalized())
        elif kind == "ellipse":
            p.drawEllipse(QRectF(a, b).normalized())

    def _stamp(self, pos: QPointF):
        p = self._painter_on_paint()
        size = max(30, self.stroke_width * 5)
        f = QFont("Segoe UI Emoji")
        f.setPixelSize(int(size))
        p.setFont(f)
        doodle_sfx.play("stamp")
        p.drawText(QRectF(pos.x() - size, pos.y() - size, size * 2, size * 2),
                   Qt.AlignCenter, self.stamp)
        p.end()
        self._refresh_cache_rect(QRectF(pos.x() - size, pos.y() - size,
                                        size * 2, size * 2))
        self.update(self._logical_to_widget_rect(
            QRectF(pos.x() - size, pos.y() - size, size * 2, size * 2)))

    def _spray(self, pos: QPointF):
        p = self._painter_on_paint()
        p.setPen(Qt.NoPen)
        p.setBrush(self.color)
        r = self.stroke_width * 3.2
        for _ in range(14):
            a = random.uniform(0, 6.283)
            d = random.uniform(0, r)
            dot = 1.6 + random.uniform(0, 2.2)
            p.drawEllipse(QPointF(pos.x() + _np.cos(a) * d,
                                  pos.y() + _np.sin(a) * d), dot, dot)
        p.end()
        self.update()

    def flood_fill(self, pos: QPointF):
        """油漆桶：以线稿为边界的泛洪填色（全分辨率，边界精确）。"""
        color = QColor(self.color)
        w, h = DT.CANVAS_W, DT.CANVAS_H
        snap = self.composite().convertToFormat(QImage.Format_RGB888)
        seed = (int(pos.x()), int(pos.y()))
        if not (0 <= seed[0] < w and 0 <= seed[1] < h):
            return
        fill_rgb = (color.red(), color.green(), color.blue())
        pil = _PILImage.frombuffer("RGB", (w, h), bytes(snap.constBits()),
                                   "raw", "RGB", snap.bytesPerLine(), 1)
        before = _np.asarray(pil).copy()
        try:
            _PILDraw.floodfill(pil, seed, fill_rgb, thresh=FILL_THRESH)
        except Exception:
            return
        after = _np.asarray(pil)
        diff = _np.any(before != after, axis=2)
        if not diff.any():
            return
        # QImage ARGB32 小端内存字节序为 B,G,R,A
        rgba = _np.zeros((h, w, 4), dtype=_np.uint8)
        rgba[..., 0] = fill_rgb[2]
        rgba[..., 1] = fill_rgb[1]
        rgba[..., 2] = fill_rgb[0]
        rgba[..., 3] = diff * 255
        img = QImage(rgba.tobytes(), w, h, w * 4, QImage.Format_ARGB32_Premultiplied)
        self.push_undo()
        doodle_sfx.play("fill")
        self._cache = None
        self.mark_started()
        p = QPainter(self.paint_img)
        p.drawImage(0, 0, img)
        p.end()
        self.update()

    # ---------- 鼠标 ----------
    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        pos = self._to_logical(e.position())
        if self.tool == "fill":
            self.flood_fill(pos)
            return
        self.push_undo()
        self.mark_started()
        if self.tool in ("line", "rect", "ellipse"):
            self._region_at(pos)          # 建立活动区域（裁剪）
            self._anchor = pos
            self._last = pos
            self.update()
            return
        # 找到所在区域，建立「线内涂色」裁剪
        r = self._region_at(pos)
        if r is None:
            return                        # 点在线稿上：忽略
        if self.tool == "stamp":
            self._stamp(pos)
            return
        if self.tool == "spray":
            self._drawing = True
            self._spray(pos)
            return
        self._drawing = True
        self._last = pos
        self._dot(pos)

    def mouseMoveEvent(self, e):
        pos = self._to_logical(e.position())
        if self.tool in ("line", "rect", "ellipse") and self._anchor is not None:
            self._last = pos
            self.update()
            return
        if not self._drawing:
            return
        if self.tool == "spray":
            self._spray(pos)
            return
        self._draw_segment(self._last, pos)
        self._last = pos

    def mouseReleaseEvent(self, e):
        if self.tool in ("line", "rect", "ellipse") and self._anchor is not None \
                and self._last is not None:
            pos = self._to_logical(e.position())
            p = self._painter_on_paint()
            self._draw_shape(p, self._anchor, pos, self.tool)
            p.end()
            self._anchor = None
            self._last = None
            self.update()
            return
        self._drawing = False
        self._last = None
        self._anchor = None


class DoodlePage(PageTemplate):
    def __init__(self):
        super().__init__("涂鸦涂色本",
                         "120 张线稿模板（6 大分类）+ 导入图片转线稿；画笔/蜡笔/水彩/马克笔/填色/橡皮/喷枪/贴纸/形状，"
                         "涂色自动不出线框，作品夹管理，可打印作品或空白线稿",
                         max_width=1400)
        self.canvas = DoodleCanvas()
        self._recent: list[str] = []
        self._recent_btns: list[QPushButton] = []

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---------- 左：工具 ----------
        c1 = Card()
        c1.setMinimumWidth(234)
        self._c1 = c1
        l1 = c1.layout()
        t1 = QLabel("工具")
        t1.setObjectName("CardTitle")
        l1.addWidget(t1)
        self._tool_btns = {}
        tools = [("brush", "🖍 画笔"), ("fill", "🪣 填色"),
                 ("eraser", "🧽 橡皮"), ("spray", "🎨 喷枪")]
        tg = QGridLayout()
        tg.setSpacing(6)
        tips = {"brush": "在线框内自由涂画（自动不出线）",
                "fill": "点一下整块填色",
                "eraser": "只擦涂色，不擦线稿",
                "spray": "喷洒彩色斑点"}
        for i, (key, name) in enumerate(tools):
            b = QPushButton(name)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(tips[key])
            b.clicked.connect(lambda _=False, k=key: self._set_tool(k))
            tg.addWidget(b, i // 2, i % 2)
            self._tool_btns[key] = b
        l1.addLayout(tg)

        shapes = QHBoxLayout()
        shapes.setSpacing(6)
        for key, name in (("line", "／ 直线"), ("rect", "▭ 矩形"), ("ellipse", "◯ 圆")):
            b = QPushButton(name)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip("在当前涂色区域内画（不会出线框）")
            b.clicked.connect(lambda _=False, k=key: self._set_tool(k))
            shapes.addWidget(b)
            self._tool_btns[key] = b
        l1.addLayout(shapes)

        st = QPushButton("⭐ 贴纸")
        st.setCheckable(True)
        st.setToolTip("选一个表情印章，点画布盖印")
        st.clicked.connect(lambda: self._set_tool("stamp"))
        l1.addWidget(st)
        self._tool_btns["stamp"] = st
        self.stamp_row = QWidget()
        sr = QHBoxLayout(self.stamp_row)
        sr.setContentsMargins(0, 0, 0, 0)
        sr.setSpacing(4)
        for emo in STAMPS:
            sb = QPushButton(emo)
            sb.setFixedSize(30, 30)
            sb.setCursor(Qt.PointingHandCursor)
            sb.setToolTip(f"贴纸 {emo}")
            sb.clicked.connect(lambda _=False, e_=emo: self._pick_stamp(e_))
            sr.addWidget(sb)
        self.stamp_row.setVisible(False)
        l1.addWidget(self.stamp_row)

        brow = QHBoxLayout()
        brow.addWidget(QLabel("笔头"))
        self.brush_combo = QComboBox()
        for name in ("画笔", "蜡笔", "水彩", "马克笔"):
            self.brush_combo.addItem(name)
        self.brush_combo.currentIndexChanged.connect(self._brush_kind_changed)
        brow.addWidget(self.brush_combo, 1)
        l1.addLayout(brow)

        wrow = QHBoxLayout()
        wrow.addWidget(QLabel("笔刷"))
        self.width_slider = QSlider(Qt.Horizontal)
        self.width_slider.setRange(3, 30)
        self.width_slider.setValue(8)
        self.width_lab = QLabel("8")
        self.width_lab.setObjectName("HintLabel")
        self.width_slider.valueChanged.connect(self._width_changed)
        wrow.addWidget(self.width_slider, 1)
        wrow.addWidget(self.width_lab)
        l1.addLayout(wrow)

        rt = QLabel("最近使用")
        rt.setObjectName("CardTitle")
        l1.addWidget(rt)
        rrow = QHBoxLayout()
        rrow.setSpacing(5)
        for _ in range(8):
            b = QPushButton()
            b.setFixedSize(22, 22)
            b.setVisible(False)
            b.setToolTip("最近使用的颜色（点击选用）")
            b.clicked.connect(self._recent_clicked)
            rrow.addWidget(b)
            self._recent_btns.append(b)
        rrow.addStretch(1)
        l1.addLayout(rrow)

        ct = QLabel("颜色")
        ct.setObjectName("CardTitle")
        l1.addWidget(ct)
        grid = QGridLayout()
        grid.setSpacing(5)
        for i, hexc in enumerate(PALETTE):
            b = QPushButton()
            b.setFixedSize(24, 24)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(hexc)
            b.setStyleSheet(
                f"QPushButton{{background:{hexc};border:1px solid rgba(0,0,0,0.18);"
                f"border-radius:6px;}}QPushButton:hover{{border:2px solid #4A90E2;}}")
            b.clicked.connect(lambda _=False, hx=hexc: self._pick_color(hx))
            grid.addWidget(b, i // 7, i % 7)
        l1.addLayout(grid)
        custom = ghost_btn("自定义颜色…", None)
        custom.clicked.connect(self._pick_custom)
        l1.addWidget(custom)

        hist = QHBoxLayout()
        self.undo_btn = ghost_btn("↶ 撤销", "refresh")
        self.undo_btn.clicked.connect(self.canvas.undo)
        hist.addWidget(self.undo_btn)
        self.redo_btn = ghost_btn("↷ 重做", "refresh")
        self.redo_btn.clicked.connect(self.canvas.redo)
        hist.addWidget(self.redo_btn)
        l1.addLayout(hist)
        clear = ghost_btn("清空涂色", "clear")
        clear.setToolTip("清空涂色内容（保留线稿，可撤销）")
        clear.clicked.connect(self.canvas.clear_paint)
        l1.addWidget(clear)
        l1.addStretch(1)
        cols.addWidget(c1, 0)

        # ---------- 中：画布 ----------
        mid = QVBoxLayout()
        wrap = QWidget()
        wrap_l = QVBoxLayout(wrap)
        wrap_l.setContentsMargins(0, 0, 0, 0)
        wrap_l.addWidget(self.canvas, 0, Qt.AlignCenter)
        sc = QScrollArea()
        sc.setWidget(wrap)
        sc.setWidgetResizable(True)
        sc.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        sc.setFrameShape(QScrollArea.NoFrame)
        self._scroll = sc
        mid.addWidget(sc, 1)
        zrow = QHBoxLayout()
        self.zoom_out_btn = ghost_btn("－", None)
        self.zoom_out_btn.setFixedWidth(34)
        # Ghost 全局样式 padding 16px 会把 34px 窄按钮里的字形裁没，这里覆盖
        self.zoom_out_btn.setStyleSheet("QPushButton{padding:2px 0;}")
        self.zoom_out_btn.setToolTip("缩小画布")
        self.zoom_out_btn.clicked.connect(self._zoom_out)
        zrow.addWidget(self.zoom_out_btn)
        self.zoom_lab = QLabel("100%")
        self.zoom_lab.setObjectName("HintLabel")
        self.zoom_lab.setMinimumWidth(44)
        self.zoom_lab.setAlignment(Qt.AlignCenter)
        zrow.addWidget(self.zoom_lab)
        self.zoom_in_btn = ghost_btn("＋", None)
        self.zoom_in_btn.setFixedWidth(34)
        self.zoom_in_btn.setStyleSheet("QPushButton{padding:2px 0;}")
        self.zoom_in_btn.setToolTip("放大画布（可画细节）")
        self.zoom_in_btn.clicked.connect(self._zoom_in)
        zrow.addWidget(self.zoom_in_btn)
        fit_btn = ghost_btn("⤢", None)
        fit_btn.setFixedWidth(34)
        fit_btn.setToolTip("画布恢复适应窗口大小")
        fit_btn.setStyleSheet("padding:2px 0;")
        fit_btn.clicked.connect(self._zoom_fit)
        zrow.addWidget(fit_btn)
        self.tpl_toggle = ghost_btn("▥", None)
        self.tpl_toggle.setFixedWidth(34)
        self.tpl_toggle.setCheckable(True)
        self.tpl_toggle.setToolTip("收起/展开右侧模板库（收起后画布更大，选模板时再展开）")
        self.tpl_toggle.setStyleSheet("padding:2px 0;")
        self.tpl_toggle.clicked.connect(self._toggle_tpl_panel)
        zrow.addWidget(self.tpl_toggle)
        zrow.addStretch(1)
        mid.addLayout(zrow)
        cols.addLayout(mid, 1)

        # ---------- 右：模板库 ----------
        c3 = Card()
        c3.setMinimumWidth(222)
        self._c3 = c3
        l3 = c3.layout()
        t3 = QLabel("线稿模板")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        self.cat_combo = QComboBox()
        self.cat_combo.addItem("全部分类")
        for cat in DT.CATEGORIES:
            self.cat_combo.addItem(cat)
        self.cat_combo.currentTextChanged.connect(self._fill_gallery)
        l3.addWidget(self.cat_combo)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("搜索模板名称…")
        self.search_edit.setClearButtonEnabled(True)
        self.search_edit.textChanged.connect(lambda _t: self._fill_gallery())
        l3.addWidget(self.search_edit)
        self.gallery = QListWidget()
        self.gallery.setIconSize(QSize(88, 122))
        self.gallery.setSpacing(6)
        self.gallery.setViewMode(QListWidget.IconMode)
        self.gallery.setResizeMode(QListWidget.Adjust)
        self.gallery.itemClicked.connect(self._use_template)
        l3.addWidget(self.gallery, 1)
        self.import_btn = ghost_btn("导入图片转线稿", "open")
        self.import_btn.setToolTip("选择任意图片（照片/卡通图），自动转成可涂色线稿")
        self.import_btn.clicked.connect(self._import_image)
        l3.addWidget(self.import_btn)
        self.blank_btn = ghost_btn("空白画布（自由涂鸦）", None)
        self.blank_btn.clicked.connect(self.canvas.set_blank)
        l3.addWidget(self.blank_btn)
        gbtns = QHBoxLayout()
        gbtns.setSpacing(6)
        self.save_btn = ghost_btn("💾 保存", "save")
        self.save_btn.setToolTip("把当前涂鸦存入作品夹（可继续涂）")
        self.save_btn.clicked.connect(self._save_to_gallery)
        gbtns.addWidget(self.save_btn)
        self.gallery_btn = ghost_btn("🖼 作品夹", "open")
        self.gallery_btn.setToolTip("保存的作品都在这里：可继续涂、打开位置或删除")
        self.gallery_btn.clicked.connect(self._open_gallery)
        gbtns.addWidget(self.gallery_btn)
        l3.addLayout(gbtns)
        share_row = QHBoxLayout()
        share_row.setSpacing(6)
        self.share_btn = ghost_btn("📤 分享导出", None)
        self.share_btn.setToolTip("把整个作品夹打包为 zip，可直接发给老师/亲友")
        self.share_btn.clicked.connect(self._export_share)
        share_row.addWidget(self.share_btn)
        self.share_import_btn = ghost_btn("📥 导入分享包", None)
        self.share_import_btn.setToolTip("从分享包 zip 恢复作品（合并到作品夹）")
        self.share_import_btn.clicked.connect(self._import_share)
        share_row.addWidget(self.share_import_btn)
        l3.addLayout(share_row)
        self.sound_btn = ghost_btn("🔊 音效", None)
        self.sound_btn.setCheckable(True)
        self.sound_btn.setChecked(Config.get_bool("doodle/sound", True))
        self.sound_btn.setToolTip("填色/贴纸/保存时的提示音开关")
        self.sound_btn.clicked.connect(self._toggle_sound)
        l3.addWidget(self.sound_btn)
        note = QLabel("提示：🪣 填大块色，🖍 画细节；涂色自动不出线框。\n"
                      "打印选 A4 竖向。")
        note.setObjectName("HintLabel")
        note.setWordWrap(True)
        l3.addWidget(note)
        cols.addWidget(c3, 0)

        # 侧卡按钮内边距压缩：全局 7px/16px 内边距会把两侧卡最小宽顶到
        # ~300px，中间画布被挤到只剩 40%。收窄到 5px/8px 给画布让位。
        # （只处理带文字的按钮：色块按钮的内联背景样式不能动）
        for _host in (c1, c3):
            for _b in _host.findChildren(QPushButton):
                if _b.text().strip():
                    _b.setStyleSheet("padding:5px 8px;")

        # ---------- 页面级底栏：打印/导出（跨三栏 + 流式换行，820px 最小窗口不破版） ----------
        from app.ui.flowlayout import FlowLayout
        acts = FlowLayout(spacing=8)
        self.print_btn = primary_btn("🖨 打印作品", "print")
        self.print_btn.clicked.connect(lambda: self._print(with_paint=True))
        acts.addWidget(self.print_btn)
        self.print_blank_btn = soft_btn("打印空白线稿", "print")
        self.print_blank_btn.setToolTip("只打印线稿（不打印涂色），适合批量打印涂色页")
        self.print_blank_btn.clicked.connect(lambda: self._print(with_paint=False))
        acts.addWidget(self.print_blank_btn)
        self.layout_combo = QComboBox()
        self.layout_combo.addItems(["1 张/页", "2 张/页", "4 张/页"])
        self.layout_combo.setToolTip("拼版打印：一页纸排几张线稿（给孩子多留几份涂色，省纸）")
        acts.addWidget(self.layout_combo)
        self.png_btn = ghost_btn("导出 PNG", "save")
        self.png_btn.clicked.connect(self._export_png)
        acts.addWidget(self.png_btn)
        self.hint = QLabel("✏️ 涂色自动不出线框")
        self.hint.setObjectName("HintLabel")
        acts.addWidget(self.hint)
        self.body.addLayout(acts)

        self._zoom = 1.0
        self.canvas.on_change = self._sync_undo_btns
        self._set_tool("brush")
        # 应用退出时清理大对象（QRegion/QImage），避免关闭阶段偶发崩溃
        QApplication.instance().aboutToQuit.connect(self.canvas._on_app_quit)
        from PySide6.QtGui import QKeySequence
        from PySide6.QtGui import QShortcut
        for seq, fn in (("Ctrl+Z", self.canvas.undo), ("Ctrl+Y", self.canvas.redo),
                        ("Ctrl+S", self._save_to_gallery)):
            _sc = QShortcut(QKeySequence(seq), self)
            _sc.setContext(Qt.WidgetWithChildrenShortcut)
            _sc.activated.connect(fn)
        self._fill_gallery("全部分类")
        self._sync_undo_btns()
        # 模板库面板收起状态记忆
        if Config.get_bool("doodle/tpl_hidden", False):
            self._c3.setVisible(False)
            self.tpl_toggle.setChecked(False)

    def _toggle_tpl_panel(self):
        show = self.tpl_toggle.isChecked()
        self._c3.setVisible(show)
        Config.set("doodle/tpl_hidden", not show)

        self._scroll.viewport().installEventFilter(self)
        self._scroll.installEventFilter(self)

    # ---------- 工具 / 颜色 ----------
    def _brush_kind_changed(self, idx: int):
        self.canvas.brush_kind = ("pen", "crayon", "water", "marker")[idx]
        if self.canvas.tool in ("eraser", "fill", "stamp", "spray",
                                "line", "rect", "ellipse"):
            self._set_tool("brush")   # 换笔头自动切回画笔模式
        self.hint.setText({"pen": "🖍 画笔：实心圆头",
                           "crayon": "🖍 蜡笔：颗粒质感",
                           "water": "🖍 水彩：柔和半透明",
                           "marker": "🖍 马克笔：宽扁高亮"}[self.canvas.brush_kind])

    def _toggle_sound(self):
        on = self.sound_btn.isChecked()
        Config.set("doodle/sound", on)
        self.hint.setText("🔊 音效已开启" if on else "🔇 音效已关闭")

    def _save_to_gallery(self):
        """作品保存到本机作品夹：paint.png + line.png（可回编继续涂）+ 缩略图"""
        import time as _t
        try:
            base = os.path.join(data_dir(), "doodle_gallery")
            gid = _t.strftime("%Y%m%d_%H%M%S")
            gdir = os.path.join(base, gid)
            os.makedirs(gdir, exist_ok=True)
            self.canvas.paint_img.save(os.path.join(gdir, "paint.png"))
            self.canvas.line_img.save(os.path.join(gdir, "line.png"))
            thumb = self.canvas.composite().scaled(
                220, 308, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            thumb.save(os.path.join(gdir, "thumb.png"))
            doodle_sfx.play("save")
            self.hint.setText(f"已保存到作品夹：{gid}")
            self.toast("作品已保存，点「🖼 作品夹」查看", "success")
        except Exception as e:
            self.toast(f"保存失败：{e}", "error")

    def _gallery_dir(self) -> str:
        return os.path.join(data_dir(), "doodle_gallery")

    def _export_share(self):
        """把整个作品夹打包为 zip，方便发给老师/亲友（微信可直接传）"""
        import time as _t
        import zipfile as _zf
        gdir = self._gallery_dir()
        if not os.path.isdir(gdir) or not os.listdir(gdir):
            self.toast("作品夹是空的，先涂一幅并保存吧", "warn")
            return
        from PySide6.QtWidgets import QFileDialog
        default = os.path.join(
            os.path.expanduser("~"), "Documents",
            f"DocKit-涂鸦作品_{_t.strftime('%Y%m%d')}.zip")
        path, _ = QFileDialog.getSaveFileName(
            self.window(), "导出作品分享包", default, "分享包 (*.zip)")
        if not path:
            return
        try:
            with _zf.ZipFile(path, "w", _zf.ZIP_DEFLATED) as z:
                for root, _dirs, files in os.walk(gdir):
                    for fn in files:
                        fp = os.path.join(root, fn)
                        z.write(fp, os.path.relpath(fp, gdir))
        except Exception as e:
            self.toast(f"导出失败：{e}", "error")
            return
        doodle_sfx.play("save")
        self.hint.setText(f"分享包已导出：{os.path.basename(path)}")
        self.toast(f"分享包已导出，可直接发给老师：{os.path.basename(path)}", "success")

    def _import_share(self):
        """从分享包 zip 恢复作品到作品夹（合并：编号冲突的整组换新编号，不覆盖）"""
        import time as _t
        import zipfile as _zf
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(
            self.window(), "导入作品分享包",
            os.path.expanduser("~"), "分享包 (*.zip)")
        if not path:
            return
        gdir = self._gallery_dir()
        os.makedirs(gdir, exist_ok=True)
        try:
            with _zf.ZipFile(path) as z:
                names = [n for n in z.namelist() if not n.endswith("/")]
                bad = [n for n in names if n.startswith(("/", chr(92)))
                       or ".." in os.path.normpath(n).split(os.sep)]
                if bad:
                    raise ValueError("分享包含异常路径")
                if not names:
                    self.toast("分享包为空", "warn")
                    return
                # 按作品组（一级目录）分组；零散文件归入"导入"组
                groups: dict[str, list[str]] = {}
                for n in names:
                    top = n.split("/")[0] if "/" in n else "导入"
                    groups.setdefault(top, []).append(n)
                stamp = _t.strftime("%Y%m%d_%H%M%S")
                added = 0
                for top, files in groups.items():
                    gsrc = os.path.join(gdir, top)
                    dst_top = gsrc
                    # 编号冲突：整组改用新编号，绝不覆盖已有作品
                    if os.path.exists(gsrc) and os.listdir(gsrc):
                        dst_top = os.path.join(gdir, f"{top}_导入{stamp}")
                    os.makedirs(dst_top, exist_ok=True)
                    for n in files:
                        rel = os.path.relpath(n, top)
                        dst = os.path.join(dst_top, rel)
                        os.makedirs(os.path.dirname(dst), exist_ok=True)
                        with z.open(n) as fsrc, open(dst, "wb") as fdst:
                            fdst.write(fsrc.read())
                        added += 1
        except Exception as e:
            self.toast(f"导入失败：{e}", "error")
            return
        if added:
            doodle_sfx.play("save")
            self.toast(f"已导入 {added} 个文件到作品夹", "success")
        else:
            self.toast("分享包为空", "warn")

    def _open_gallery(self):
        """作品夹对话框：缩略图网格 + 载入继续涂 / 删除 / 打开文件夹"""
        from PySide6.QtWidgets import QDialog, QMessageBox
        gdir = self._gallery_dir()
        entries = []
        if os.path.isdir(gdir):
            for gid in sorted(os.listdir(gdir), reverse=True):
                g = os.path.join(gdir, gid)
                if os.path.exists(os.path.join(g, "thumb.png")):
                    entries.append((gid, g))
        dlg = QDialog(self.window())
        dlg.setWindowTitle("我的涂鸦作品")
        dlg.resize(720, 560)
        v = QVBoxLayout(dlg)
        top = QHBoxLayout()
        info = QLabel(f"共 {len(entries)} 幅作品（保存在本机，可继续涂）")
        info.setObjectName("HintLabel")
        top.addWidget(info)
        top.addStretch(1)
        open_dir_btn = ghost_btn("打开作品文件夹", "open")
        open_dir_btn.clicked.connect(lambda: os.startfile(gdir) if os.path.isdir(gdir) else None)
        top.addWidget(open_dir_btn)
        v.addLayout(top)
        grid_list = QListWidget()
        grid_list.setViewMode(QListWidget.IconMode)
        grid_list.setIconSize(QSize(150, 210))
        grid_list.setSpacing(10)
        grid_list.setResizeMode(QListWidget.Adjust)
        for gid, g in entries:
            it = QListWidgetItem(gid)
            it.setIcon(QIcon(QPixmap(os.path.join(g, "thumb.png"))))
            it.setData(Qt.UserRole, (gid, g))
            grid_list.addItem(it)
        v.addWidget(grid_list, 1)
        btnrow = QHBoxLayout()
        load_btn = soft_btn("载入画布继续涂", "open")
        del_btn = ghost_btn("删除所选", "remove")
        imp_btn = ghost_btn("📥 导入分享包", None)
        imp_btn.setToolTip("从分享包 zip 恢复作品（合并到作品夹）")
        imp_btn.clicked.connect(self._import_share)
        btnrow.addWidget(load_btn)
        btnrow.addWidget(del_btn)
        btnrow.addWidget(imp_btn)
        btnrow.addStretch(1)
        v.addLayout(btnrow)

        def cur():
            its = grid_list.selectedItems()
            return its[0].data(Qt.UserRole) if its else None

        def do_load():
            c = cur()
            if not c:
                return
            gid, g = c
            paint = QImage(os.path.join(g, "paint.png"))
            line = QImage(os.path.join(g, "line.png"))
            if paint.isNull():
                self.toast("作品数据缺失", "error")
                return
            self.canvas.push_undo()
            self.canvas.mark_started()
            self.canvas.paint_img = paint.convertToFormat(
                QImage.Format_ARGB32_Premultiplied)
            self.canvas.line_img = line.convertToFormat(
                QImage.Format_ARGB32_Premultiplied)
            self.canvas._invalidate_regions()
            self.canvas.update()
            dlg.accept()
            self.hint.setText(f"已载入作品 {gid}，可以继续涂！")

        def do_del():
            c = cur()
            if not c:
                return
            gid, g = c
            r = QMessageBox.question(dlg, "删除作品",
                                     f"确定删除作品 {gid}？此操作不可恢复。")
            if r == QMessageBox.StandardButton.Yes:
                import shutil
                shutil.rmtree(g, ignore_errors=True)
                grid_list.takeItem(grid_list.row(grid_list.selectedItems()[0]))

        load_btn.clicked.connect(do_load)
        del_btn.clicked.connect(do_del)
        grid_list.itemDoubleClicked.connect(lambda _it: do_load())
        dlg.exec()

    def _width_changed(self, v: int):
        self.canvas.stroke_width = v
        self.width_lab.setText(str(v))

    def _set_tool(self, key: str):
        self.canvas.tool = key
        for k, b in self._tool_btns.items():
            b.setChecked(k == key)
        self.stamp_row.setVisible(key == "stamp")
        self.canvas.setCursor(Qt.CrossCursor)

    def _pick_stamp(self, emo: str):
        self.canvas.stamp = emo
        self._set_tool("stamp")

    def _push_recent(self, hexc: str):
        if hexc in self._recent:
            self._recent.remove(hexc)
        self._recent.insert(0, hexc)
        self._recent = self._recent[:8]
        for i, b in enumerate(self._recent_btns):
            if i < len(self._recent):
                b.setVisible(True)
                b.setToolTip(f"最近使用：{self._recent[i]}（点击选用）")
                b.setStyleSheet(
                    f"QPushButton{{background:{self._recent[i]};"
                    f"border:1px solid rgba(0,0,0,0.18);border-radius:5px;}}")
            else:
                b.setVisible(False)

    def _recent_clicked(self):
        b = self.sender()
        if b and b.styleSheet():
            import re
            m = re.search(r"background:(#[0-9A-Fa-f]{6})", b.styleSheet())
            if m:
                self._pick_color(m.group(1))

    def _pick_color(self, hexc: str):
        self.canvas.color = QColor(hexc)
        if self.canvas.tool in ("eraser", "stamp"):
            self._set_tool("brush")
        self._push_recent(hexc)
        self.hint.setText(f"当前颜色 {hexc}")

    def _pick_custom(self):
        c = QColorDialog.getColor(self.canvas.color, self.window(), "选择颜色")
        if c.isValid():
            self.canvas.color = c
            if self.canvas.tool in ("eraser", "stamp"):
                self._set_tool("brush")
            self._push_recent(c.name())
            self.hint.setText(f"当前颜色 {c.name()}")

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit_canvas()

    def showEvent(self, e):
        super().showEvent(e)
        from PySide6.QtCore import QTimer
        QTimer.singleShot(0, self._fit_canvas)

    def eventFilter(self, obj, ev):
        from PySide6.QtCore import QEvent
        if obj is self._scroll.viewport() and ev.type() == QEvent.Resize:
            self._fit_canvas()
        elif obj is self._scroll and ev.type() == QEvent.Resize:
            # 布局把新宽度分给中栏后立即重算（resizeEvent 里 sc 宽度还没更新）
            self._fit_canvas()
        return super().eventFilter(obj, ev)

    def _fit_canvas(self, keep_center: bool = False):
        """画布显示缩放 = 可用宽度基准 × 用户缩放倍数。
        可用宽 = 画布滚动区自身宽度（sc 与画布尺寸无反馈回路，
        旧版按窗口宽写死预算，窄窗口下会把右侧模板卡挤出可视区，
        且画布改变不再触发视口 resize 导致停留在过期缩放）。
        预留 10px 纵向滚动条槽，避免「出现滚动条→变窄→再放大」振荡。"""
        vw = max(360, self._scroll.width() - 10)
        base = min(vw / DT.CANVAS_W, 1.0)
        s = base * getattr(self, "_zoom", 1.0)
        vb, hb = self._scroll.verticalScrollBar(), self._scroll.horizontalScrollBar()
        vr = vb.value() / max(1, vb.maximum())
        hr = hb.value() / max(1, hb.maximum())
        self.canvas.set_display_scale(s)
        self.zoom_lab.setText(f"{int(self.canvas._scale_f * 100)}%")
        if keep_center:
            vb.setValue(int(vr * vb.maximum()))
            hb.setValue(int(hr * hb.maximum()))
        else:
            vb.setValue(0)

    def _zoom_in(self):
        self._zoom = min(2.5, self._zoom * 1.25)
        self._fit_canvas(keep_center=True)

    def _zoom_out(self):
        self._zoom = max(0.4, self._zoom / 1.25)
        self._fit_canvas(keep_center=True)

    def _zoom_fit(self):
        self._zoom = 1.0
        self._fit_canvas()

    def _sync_undo_btns(self):
        self.undo_btn.setEnabled(self.canvas.can_undo())
        self.redo_btn.setEnabled(self.canvas.can_redo())

    # ---------- 模板库 / 导入 ----------
    def _fill_gallery(self, cat: str = None):
        if cat is None:
            cat = self.cat_combo.currentText()
        kw = self.search_edit.text().strip().lower() if hasattr(self, "search_edit") else ""
        self.gallery.clear()
        names = [n for c, lst in DT.CATEGORIES.items() for n in lst
                 if cat in ("全部分类", c)]
        if kw:
            names = [n for n in names if kw in n.lower()]
        for n in names:
            it = QListWidgetItem(n)
            it.setIcon(_thumb_icon(n))
            it.setData(Qt.UserRole, n)
            it.setToolTip(f"加载「{n}」线稿")
            self.gallery.addItem(it)
        if kw and not names:
            it = QListWidgetItem(f"没有名称含「{self.search_edit.text().strip()}」的模板")
            it.setFlags(Qt.ItemIsEnabled)   # 不可选中，仅提示
            self.gallery.addItem(it)

    def _use_template(self, item: QListWidgetItem):
        name = item.data(Qt.UserRole)
        if DT.has_template(name):
            self.canvas.set_template(DT.line_layer(name))
            self._fit_canvas()
            self.hint.setText(f"已加载「{name}」，开始涂色吧！")
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, lambda: self._scroll.verticalScrollBar().setValue(0))

    def _import_image(self):
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Pictures"))
        path, _ = QFileDialog.getOpenFileName(
            self.window(), "导入图片转线稿", d,
            "图片 (*.png *.jpg *.jpeg *.bmp *.webp)")
        if not path:
            return
        if self.canvas.import_line_art(path):
            Config.set("output/last_dir", os.path.dirname(path))
            self.hint.setText(f"已导入线稿：{os.path.basename(path)}")
            self.toast("素材已转为线稿，开始涂色吧！", "success")
        else:
            self.toast("导入失败：无法解析该图片", "error")

    # ---------- 打印 / 导出 ----------
    def _print(self, with_paint: bool = True):
        img = self.canvas.composite(with_lines=True) if with_paint \
            else self.canvas.line_img
        printer = QPrinter(QPrinter.HighResolution)
        layout = self.layout_combo.currentText()
        if layout == "2 张/页":
            printer.setPageOrientation(QPageLayout.Orientation.Landscape)
        grid = {"1 张/页": (1, 1), "2 张/页": (2, 1), "4 张/页": (2, 2)}[layout]
        preview = QPrintPreviewDialog(printer, self.window())
        preview.paintRequested.connect(
            lambda pr: self._paint_to_printer(pr, img, *grid))
        preview.exec()

    def _paint_to_printer(self, printer: QPrinter, img: QImage,
                          cols: int = 1, rows: int = 1):
        """按拼版网格打印：cols x rows 份居中排布（家长可一页打印多份涂色页）"""
        p = QPainter(printer)
        rect = p.viewport()
        margin = int(min(rect.width(), rect.height()) * 0.04)
        target = QRectF(rect).adjusted(margin, margin, -margin, -margin)
        gap = min(target.width(), target.height()) * 0.02
        cell_w = (target.width() - gap * (cols - 1)) / cols
        cell_h = (target.height() - gap * (rows - 1)) / rows
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        for r in range(rows):
            for cidx in range(cols):
                cx = target.x() + cidx * (cell_w + gap)
                cy = target.y() + r * (cell_h + gap)
                cell = QRectF(cx, cy, cell_w, cell_h)
                scale = min(cell.width() / img.width(),
                            cell.height() / img.height())
                w, h = img.width() * scale, img.height() * scale
                x = cell.x() + (cell.width() - w) / 2
                y = cell.y() + (cell.height() - h) / 2
                p.drawImage(QRectF(x, y, w, h), img)
        p.end()

    def _export_png(self):
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        path, _ = QFileDialog.getSaveFileName(self.window(), "导出涂鸦作品",
                                              os.path.join(d, "我的涂鸦.png"),
                                              "图片 (*.png)")
        if not path:
            return
        self.canvas.composite().save(path)
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        self.toast(f"已导出：{os.path.basename(path)}", "success")
