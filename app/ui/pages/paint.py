# -*- coding: utf-8 -*-
"""画板：自由绘画、形状、填充、笔粗细、撤销/重做、保存 PNG"""
import os

from PySide6.QtCore import QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QColorDialog, QComboBox, QFileDialog, QFrame, QHBoxLayout,
                               QLabel, QPushButton, QSlider, QVBoxLayout, QWidget)

from app.core.config import Config
from app.ui.theme import ThemeManager
from app.ui.widgets import Card, PageTemplate, ghost_btn, primary_btn

TOOLS = [("画笔", "pen"), ("橡皮", "eraser"), ("直线", "line"), ("箭头", "arrow"),
         ("矩形", "rect"), ("椭圆", "ellipse"), ("填充矩形", "rect_f"), ("填充椭圆", "ellipse_f")]


class PaintCanvas(QWidget):
    """画布：items 列表渲染 + 当前进行中的形状"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(420)
        self.setStyleSheet("background:white;border-radius:10px;")
        self.setAutoFillBackground(False)
        self.items: list[dict] = []
        self._undo: list[list[dict]] = []
        self._redo: list[list[dict]] = []
        self.tool = "pen"
        self.pen_color = "#1F2329"
        self.fill_color = "#2563EB"
        self.pen_width = 4
        self._drawing = False
        self._start = None
        self._cur_item: dict | None = None
        self._base_image: QImage | None = None
        self.setCursor(Qt.CrossCursor)
        # 空态引导：画布无内容时显示绘制提示（首次使用不迷路）
        self._empty = QLabel(self)
        self._empty.setObjectName("EmptyHint")
        self._empty.setAlignment(Qt.AlignCenter)
        self._empty.setWordWrap(True)
        self._empty.setText("直接在画布上拖动绘制\n"
                            "画笔 / 直线 / 箭头 / 矩形 / 椭圆 / 填充形状\n"
                            "从左侧选颜色与粗细；也可「插入图片」后在图上标注")
        self._update_empty()

    # ---------- 数据 ----------
    def _update_empty(self):
        """空态引导显隐：有笔画或底图即隐藏"""
        if hasattr(self, "_empty"):
            self._empty.setVisible(not self.items and self._base_image is None)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "_empty"):
            self._empty.setGeometry(12, 12, self.width() - 24, self.height() - 24)

    def snapshot(self):
        self._undo.append([dict(it) for it in self.items])
        if len(self._undo) > 60:
            self._undo.pop(0)
        self._redo.clear()

    def undo(self):
        if not self._undo:
            return False
        self._redo.append([dict(it) for it in self.items])
        self.items = self._undo.pop()
        self.update()
        self._update_empty()
        return True

    def redo(self):
        if not self._redo:   # 旧版误查 _undo：撤销到底后重做按钮完全失效
            return False
        self._undo.append([dict(it) for it in self.items])
        self.items = self._redo.pop()
        self.update()
        self._update_empty()
        return True

    def clear_all(self):
        self.snapshot()
        self.items = []
        self._base_image = None
        self.update()
        self._update_empty()

    def load_image(self, path: str):
        img = QImage(path)
        if img.isNull():
            raise ValueError("图片无法读取")
        self.snapshot()
        self.items = []
        self._base_image = img.scaled(self.size(), Qt.KeepAspectRatio,
                                      Qt.SmoothTransformation)
        self.update()
        self._update_empty()

    def save_png(self, path: str):
        self.grab().save(path, "PNG")

    # ---------- 事件 ----------
    def _commit_current(self):
        if self._cur_item:
            self.items.append(self._cur_item)
            self._cur_item = None

    def mousePressEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        self.snapshot()
        self._drawing = True
        self._start = e.pos()
        shape = self.tool
        item = {"shape": shape, "color": self.pen_color, "width": self.pen_width,
                "fill": self.fill_color if shape.endswith("_f") else None,
                "points": [e.pos()]}
        if shape in ("pen", "eraser"):
            item["points"] = [e.pos(), e.pos()]
        self._cur_item = item
        self.update()

    def mouseMoveEvent(self, e):
        if not self._drawing or not self._cur_item:
            return
        if self._cur_item["shape"] in ("pen", "eraser"):
            self._cur_item["points"].append(e.pos())
        else:
            self._cur_item["points"] = [self._start, e.pos()]
        self.update()

    def mouseReleaseEvent(self, e):
        if not self._drawing:
            return
        self._drawing = False
        item = self._cur_item
        self._cur_item = None
        if item:
            pts = item["points"]
            if item["shape"] not in ("pen", "eraser") and abs(pts[0].x() - pts[-1].x()) < 3 \
                    and abs(pts[0].y() - pts[-1].y()) < 3:
                self._undo.pop()   # 无效点击不记录
            else:
                self.items.append(item)
        self.update()
        self._update_empty()

    # ---------- 绘制 ----------
    def _paint_item(self, p: QPainter, it: dict):
        shape = it["shape"]
        color = QColor(it["color"])
        if shape == "eraser":
            color = QColor("white")
        width = max(1, int(it["width"] * (3 if shape == "eraser" else 1)))
        pen = QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
        p.setPen(pen)
        if shape in ("pen", "eraser"):
            pts = [QPointF(pt) for pt in it["points"]]
            if len(pts) > 1:
                p.drawPolyline(QPolygonF(pts))
            return
        a, b = it["points"][0], it["points"][-1]
        rect = QRect(QPoint(min(a.x(), b.x()), min(a.y(), b.y())),
                     QPoint(max(a.x(), b.x()), max(a.y(), b.y())))
        if shape in ("rect_f", "ellipse_f"):
            fill = QColor(it["fill"])
            fill.setAlpha(180)
            p.setBrush(fill)
        else:
            p.setBrush(Qt.NoBrush)
        if shape in ("rect", "rect_f"):
            p.drawRect(rect)
        elif shape in ("ellipse", "ellipse_f"):
            p.drawEllipse(rect)
        elif shape == "line":
            p.drawLine(a, b)
        elif shape == "arrow":
            p.drawLine(a, b)
            import math
            ang = math.atan2(b.y() - a.y(), b.x() - a.x())
            ln = max(10, width * 3)
            for da in (2.6, -2.6):
                p.drawLine(b, QPointF(b.x() - ln * math.cos(ang + da),
                                      b.y() - ln * math.sin(ang + da)))

    def paintEvent(self, ev):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("white"))
        if self._base_image:
            p.drawImage(0, 0, self._base_image)
        for it in self.items:
            self._paint_item(p, it)
        if self._cur_item:
            self._paint_item(p, self._cur_item)
        p.end()


class PaintPage(PageTemplate):
    def __init__(self):
        super().__init__("画板", "自由绘画与图形标注：画笔、形状、填充、粗细可调，支持撤销、打印与导出 PNG",
                         max_width=1400)
        self.canvas = PaintCanvas()
        self._tools: list[QPushButton] = []

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---------- 工具栏 ----------
        c1 = Card()
        l1 = c1.layout()
        t = QLabel("工具")
        t.setObjectName("CardTitle")
        l1.addWidget(t)
        for name, key in TOOLS:
            b = QPushButton(name)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key, btn=None: self._set_tool(k))
            b.setProperty("tool_key", key)
            l1.addWidget(b)
            self._tools.append(b)
            if key in ("pen", "line", "rect", "ellipse", "rect_f", "ellipse_f", "arrow", "eraser"):
                pass
        self._tools[0].setChecked(True)

        l1.addWidget(self._sep())
        ws = QHBoxLayout()
        ws.addWidget(QLabel("粗细"))
        self.width_slider = QSlider(Qt.Horizontal)
        self.width_slider.setRange(1, 30)
        self.width_slider.setValue(4)
        self.width_lab = QLabel("4")
        self.width_slider.valueChanged.connect(lambda v: (self.width_lab.setText(str(v)),
                                                          setattr(self.canvas, "pen_width", v)))
        ws.addWidget(self.width_slider, 1)
        ws.addWidget(self.width_lab)
        l1.addLayout(ws)

        cs = QHBoxLayout()
        cs.addWidget(QLabel("颜色"))
        self.color_btn = QPushButton()
        self.color_btn.setFixedSize(34, 26)
        self.color_btn.setCursor(Qt.PointingHandCursor)
        self.color_btn.setToolTip("画笔颜色（点击自定义）")
        self._update_color_btn()
        self.color_btn.clicked.connect(self._choose_color)
        cs.addWidget(self.color_btn)
        cs.addStretch(1)
        l1.addLayout(cs)
        swatch_row = QHBoxLayout()
        swatch_row.setSpacing(4)
        _SWATCH_NAMES = {"#1F2329": "墨黑", "#E5484D": "红色", "#F59E0B": "橙色",
                         "#16A34A": "绿色", "#2E6BE6": "蓝色", "#8B5CF6": "紫色",
                         "#EC4899": "粉色"}
        for hexc in ("#1F2329", "#E5484D", "#F59E0B", "#16A34A", "#2E6BE6", "#8B5CF6", "#EC4899"):
            sw = QPushButton()
            sw.setFixedSize(22, 22)
            sw.setToolTip(f"用{_SWATCH_NAMES.get(hexc, hexc)}写字（点击选用）")
            sw.setStyleSheet(f"background:{hexc};border-radius:5px;border:1px solid rgba(140,148,160,110);")
            sw.setCursor(Qt.PointingHandCursor)
            sw.clicked.connect(lambda _=False, c=hexc: self._set_color(c))
            swatch_row.addWidget(sw)
        swatch_row.addStretch(1)
        l1.addLayout(swatch_row)

        fc = QHBoxLayout()
        fc.addWidget(QLabel("填充色"))
        self.fill_combo = QComboBox()
        self.fill_combo.addItems(["主题蓝 #2E6BE6", "浅黄 #FFF3BF", "浅绿 #D3F9D8",
                                  "浅红 #FFE3E3", "浅紫 #E5DBFF"])
        fc.addWidget(self.fill_combo, 1)
        l1.addLayout(fc)
        self.fill_combo.currentTextChanged.connect(self._set_fill)
        self._set_fill()

        l1.addWidget(self._sep())
        act = QVBoxLayout()
        act.setSpacing(6)
        undo = ghost_btn("撤销", "refresh")
        undo.clicked.connect(lambda: self.canvas.undo())
        act.addWidget(undo)
        redo = ghost_btn("重做", "refresh")
        redo.clicked.connect(lambda: self.canvas.redo())
        act.addWidget(redo)
        clear = ghost_btn("清空画布", "clear")
        clear.clicked.connect(lambda: self.canvas.clear_all())
        act.addWidget(clear)
        printb = ghost_btn("打印 A4", "settings")
        printb.clicked.connect(self._print)
        act.addWidget(printb)
        save = primary_btn("保存 PNG", "save")
        save.clicked.connect(self._save)
        act.addWidget(save)
        openb = ghost_btn("打开图片", "open")
        openb.clicked.connect(self._open)
        act.addWidget(openb)
        l1.addLayout(act)
        l1.addStretch(1)
        cols.addWidget(c1, 0)

        # ---------- 画布 ----------
        c2 = Card()
        l2 = c2.layout()
        l2.addWidget(self.canvas, 1)
        cols.addWidget(c2, 1)

    def _sep(self):
        f = QFrame()
        f.setFixedHeight(1)
        f.setStyleSheet(f"background:{ThemeManager.instance().pal['border']};border:none;")
        return f

    def _set_tool(self, key: str):
        self.canvas.tool = key
        for b in self._tools:
            b.setChecked(b.property("tool_key") == key)

    def _update_color_btn(self):
        self.color_btn.setStyleSheet(
            f"background:{self.canvas.pen_color};border-radius:6px;"
            "border:1px solid rgba(140,148,160,110);")

    def _set_color(self, c: str):
        self.canvas.pen_color = c
        self._update_color_btn()

    def _choose_color(self):
        c = QColorDialog.getColor(QColor(self.canvas.pen_color), self.window(), "选择画笔颜色")
        if c.isValid():
            self._set_color(c.name().upper())

    def _set_fill(self):
        text = self.fill_combo.currentText()
        self.canvas.fill_color = text.split(" ")[-1]

    def _save(self):
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Pictures"))
        path, _ = QFileDialog.getSaveFileName(self.window(), "保存画板",
                                              os.path.join(d, "画板作品.png"),
                                              "PNG 图片 (*.png)")
        if not path:
            return
        self.canvas.save_png(path)
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        self.toast(f"已保存：{os.path.basename(path)}", "success")

    def _print(self):
        """把画板内容打印到 A4 纸（保持比例、居中）"""
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter
        from PySide6.QtGui import QPainter as _QP
        printer = QPrinter(QPrinter.HighResolution)
        dialog = QPrintDialog(printer, self.window())
        if dialog.exec() != QPrintDialog.Accepted:
            return
        painter = _QP(printer)
        rect = painter.viewport()
        img = self.canvas.grab().toImage()
        size = img.size()
        size.scale(rect.size(), Qt.KeepAspectRatio)
        painter.setViewport(rect.x(), rect.y(), size.width(), size.height())
        painter.drawImage(0, 0, img)
        painter.end()
        self.toast("已发送到打印机", "success")

    def _open(self):
        path, _ = QFileDialog.getOpenFileName(self.window(), "打开图片作为底图", "",
                                              "图片 (*.png *.jpg *.jpeg *.webp)")
        if not path:
            return
        try:
            self.canvas.load_image(path)
            self.toast("已载入底图", "success")
        except Exception as e:
            self.toast(str(e), "error")
