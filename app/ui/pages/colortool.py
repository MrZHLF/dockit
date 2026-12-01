# -*- coding: utf-8 -*-
"""颜色工具：HEX/RGB/HSL 互转 + 屏幕取色器（放大镜取色）"""
import colorsys

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QSpinBox, QVBoxLayout, QWidget)

from app.ui.theme import ThemeManager
from app.ui.widgets import (Card, PageTemplate, copy_btn, primary_btn,
                            sample_btn)


def hex_to_rgb(h: str) -> tuple[int, int, int] | None:
    h = h.strip().lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        return None
    try:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return None


def rgb_to_hsl(r: int, g: int, b: int) -> tuple[int, int, int]:
    h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    return round(h * 360), round(s * 100), round(l * 100)


def hsl_to_rgb(h: int, s: int, l: int) -> tuple[int, int, int]:
    r, g, b = colorsys.hls_to_rgb((h % 360) / 360, l / 100, s / 100)
    return round(r * 255), round(g * 255), round(b * 255)


PALETTE = [("#2563EB", "蓝"), ("#0EA5E9", "天蓝"), ("#10B981", "绿"), ("#F59E0B", "橙"),
           ("#EF4444", "红"), ("#8B5CF6", "紫"), ("#EC4899", "粉"), ("#14B8A6", "青"),
           ("#111111", "黑"), ("#FFFFFF", "白")]


class ColorPage(PageTemplate):
    def __init__(self):
        super().__init__("颜色工具", "HEX / RGB / HSL 互转，屏幕取色器放大镜取色，设计开发两相宜", max_width=1400)
        self._syncing = False

        c1 = Card()
        l1 = c1.layout()
        row = QHBoxLayout()
        self.preview = QLabel("")
        self.preview.setFixedSize(88, 88)
        self.preview.setStyleSheet("border-radius:14px;border:1px solid rgba(128,128,128,80);")
        row.addWidget(self.preview)
        row.addSpacing(14)
        col = QVBoxLayout()
        hrow = QHBoxLayout()
        hrow.addWidget(QLabel("HEX"))
        self.hex = QLineEdit()
        self.hex.setPlaceholderText("#2563EB")
        hrow.addWidget(self.hex, 1)
        hrow.addWidget(copy_btn(lambda: self.hex.text(), self.toast))
        hrow.addWidget(sample_btn(self._load_example))
        col.addLayout(hrow)
        rgbrow = QHBoxLayout()
        rgbrow.addWidget(QLabel("RGB"))
        self.r = QSpinBox(); self.r.setRange(0, 255)
        self.g = QSpinBox(); self.g.setRange(0, 255)
        self.b = QSpinBox(); self.b.setRange(0, 255)
        for s in (self.r, self.g, self.b):
            rgbrow.addWidget(s)
        col.addLayout(rgbrow)
        hslrow = QHBoxLayout()
        hslrow.addWidget(QLabel("HSL"))
        self.h = QSpinBox(); self.h.setRange(0, 359)
        self.s = QSpinBox(); self.s.setRange(0, 100)
        self.l = QSpinBox(); self.l.setRange(0, 100)
        for s in (self.h, self.s, self.l):
            hslrow.addWidget(s)
        col.addLayout(hslrow)
        row.addLayout(col, 1)
        picker_col = QVBoxLayout()
        pick = primary_btn("屏幕取色", "color")
        pick.setFixedHeight(40)
        pick.clicked.connect(self._pick_screen)
        picker_col.addWidget(pick)
        dlg = QPushButton("高级选色器")
        dlg.setFixedHeight(40)
        dlg.setCursor(Qt.PointingHandCursor)
        dlg.clicked.connect(self._pick_dialog)
        picker_col.addWidget(dlg)
        picker_col.addStretch(1)
        row.addLayout(picker_col)
        l1.addLayout(row)
        self.body.addWidget(c1)

        c2 = Card()
        l2 = c2.layout()
        t = QLabel("色板（点击填入；“+”自定义颜色）")
        t.setObjectName("CardTitle")
        l2.addWidget(t)
        self._custom_colors: list[str] = []
        self._palette_row = QHBoxLayout()
        self._palette_row.setSpacing(8)
        self._rebuild_palette()
        self._palette_row.addStretch(1)
        l2.addLayout(self._palette_row)
        self.body.addWidget(c2)
        self.body.addStretch(1)

        self.hex.textChanged.connect(self._on_hex)
        for s in (self.r, self.g, self.b, self.h, self.s, self.l):
            s.valueChanged.connect(self._on_slider)
        self._apply_hex("#2563EB", source=None)

    def _make_swatch(self, hexc: str, name: str):
        sw = QLabel(name)
        sw.setFixedSize(52, 52)
        sw.setAlignment(Qt.AlignCenter)
        fg = "#FFFFFF" if sum(int(hexc[i:i+2], 16) for i in (1, 3, 5)) < 420 else "#333333"
        sw.setStyleSheet(f"background:{hexc};color:{fg};border-radius:10px;"
                         "font-size:11px;font-weight:600;border:1px solid rgba(128,128,128,60);")
        sw.setCursor(Qt.PointingHandCursor)

        def pick_hex(_=None, c=hexc):
            self._apply_hex(c, source=None)
        sw.mousePressEvent = pick_hex
        return sw

    def _rebuild_palette(self):
        # 清空旧行
        while self._palette_row.count():
            item = self._palette_row.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for hexc, name in PALETTE:
            self._palette_row.addWidget(self._make_swatch(hexc, name))
        for hexc in self._custom_colors:
            self._palette_row.addWidget(self._make_swatch(hexc, "自定义"))
        # “+”自定义块
        plus = QLabel("＋")
        plus.setFixedSize(52, 52)
        plus.setAlignment(Qt.AlignCenter)
        pal = ThemeManager.instance().pal
        plus.setStyleSheet(
            f"background:{pal['card']};color:{pal['text_sub']};border:1.6px dashed "
            f"{pal['border_strong']};border-radius:10px;font-size:20px;font-weight:700;")
        plus.setCursor(Qt.PointingHandCursor)
        plus.setToolTip("自定义颜色（打开系统选色器）")

        def add_custom(_=None):
            from PySide6.QtWidgets import QColorDialog
            c = QColorDialog.getColor(QColor(self.hex.text() or "#2563EB"),
                                      self.window(), "选择自定义颜色")
            if c.isValid():
                hexc = c.name().upper()
                if hexc not in self._custom_colors:
                    self._custom_colors.append(hexc)
                self._rebuild_palette()
                self._apply_hex(hexc, source=None)
                self.toast(f"已添加自定义颜色 {hexc}", "success")
        plus.mousePressEvent = add_custom
        self._palette_row.addWidget(plus)

    def _pick_dialog(self):
        from PySide6.QtWidgets import QColorDialog
        init = QColor(self.hex.text() or "#2563EB")
        c = QColorDialog.getColor(init, self.window(), "高级选色器", QColorDialog.ShowAlphaChannel)
        if c.isValid():
            self._apply_hex(c.name().upper(), source=None)
            self.toast(f"已选颜色 {c.name().upper()}", "success")

    # ---------------- 同步 ----------------
    def _apply_hex(self, hexc: str, source):
        if self._syncing:
            return
        self._syncing = True
        rgb = hex_to_rgb(hexc)
        if rgb:
            r, g, b = rgb
            self.hex.setText(hexc.upper() if not hexc.startswith("#") else hexc.upper())
            self.r.setValue(r); self.g.setValue(g); self.b.setValue(b)
            h, s, l = rgb_to_hsl(r, g, b)
            self.h.setValue(h); self.s.setValue(s); self.l.setValue(l)
            self.preview.setStyleSheet(
                f"background:{hexc if hexc.startswith('#') else '#' + hexc};border-radius:14px;"
                "border:1px solid rgba(128,128,128,80);")
        self._syncing = False

    def _load_example(self):
        """颜色示例：主题蓝，HEX 输入后 RGB/HSL 与预览自动联动"""
        self.hex.setText("#2E6BE6")

    def _on_hex(self, text: str):
        if self._syncing:
            return
        self._apply_hex(text, "hex")

    def _on_slider(self, *_):
        if self._syncing:
            return
        self._syncing = True
        r, g, b = self.r.value(), self.g.value(), self.b.value()
        self.hex.setText(f"#{r:02X}{g:02X}{b:02X}")
        h, s, l = rgb_to_hsl(r, g, b)
        self.h.setValue(h); self.s.setValue(s); self.l.setValue(l)
        self.preview.setStyleSheet(
            f"background:rgb({r},{g},{b});border-radius:14px;border:1px solid rgba(128,128,128,80);")
        self._syncing = False

    # ---------------- 屏幕取色 ----------------
    def _pick_screen(self):
        # start_color_picker 定义于本模块底部
        start_color_picker(self._on_picked)

    def _on_picked(self, hexc: str | None):
        if hexc:
            self._apply_hex(hexc, None)
            self.toast(f"已取色 {hexc}", "success")


class ColorPickerOverlay(QWidget):
    """全屏放大镜取色"""
    picked = Signal(str)
    cancelled = Signal()

    ZOOM, CELLS = 14, 9

    def __init__(self, screen):
        super().__init__(None)
        self._geo = screen.geometry()
        self._shot = screen.grabWindow(0)
        self._img = self._shot.toImage()
        self._dpr = self._shot.devicePixelRatio() or 1.0
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        self.setGeometry(self._geo)
        self.setCursor(Qt.BlankCursor)
        self.setMouseTracking(True)
        self._pos = QCursor.pos()
        self._color = "#FFFFFF"

    def _sample(self) -> QColor:
        x = int((self._pos.x() - self._geo.x()) * self._dpr)
        y = int((self._pos.y() - self._geo.y()) * self._dpr)
        if 0 <= x < self._img.width() and 0 <= y < self._img.height():
            return self._img.pixelColor(x, y)
        return QColor("#FFFFFF")

    def paintEvent(self, ev):
        p = QPainter(self)
        p.drawPixmap(0, 0, self._shot)
        # 十字光标
        p.setPen(QPen(QColor("#3A81F6"), 1.6))
        r = 12
        p.drawLine(self._pos.x() - r, self._pos.y(), self._pos.x() + r, self._pos.y())
        p.drawLine(self._pos.x(), self._pos.y() - r, self._pos.x(), self._pos.y() + r)
        c = self._sample()
        self._color = c.name().upper()
        # 放大镜
        n = self.CELLS
        half = n // 2
        box_w = n * self.ZOOM
        bx = self._pos.x() + 18
        by = self._pos.y() - box_w - 30
        if bx + box_w > self._geo.right():
            bx = self._pos.x() - box_w - 18
        if by < 10:
            by = self._pos.y() + 18
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)
        for dy in range(n):
            for dx in range(n):
                sx = int((self._pos.x() - self._geo.x()) * self._dpr) + (dx - half)
                sy = int((self._pos.y() - self._geo.y()) * self._dpr) + (dy - half)
                if 0 <= sx < self._img.width() and 0 <= sy < self._img.height():
                    pc = self._img.pixelColor(sx, sy)
                    p.fillRect(bx + dx * self.ZOOM, by + dy * self.ZOOM, self.ZOOM, self.ZOOM, pc)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor("#3A81F6"), 2))
        p.drawRect(bx + half * self.ZOOM, by + half * self.ZOOM, self.ZOOM, self.ZOOM)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.drawRect(bx, by, box_w, box_w)
        # 颜色信息条
        p.setBrush(QColor(22, 26, 34, 235))
        p.setPen(Qt.NoPen)
        info_h = 30
        p.drawRoundedRect(bx, by + box_w + 4, box_w, info_h, 8, 8)
        p.setPen(QColor("white"))
        f = p.font(); f.setPixelSize(13); f.setBold(True)
        p.setFont(f)
        p.drawText(bx + 10, by + box_w + 4, box_w - 70, info_h, Qt.AlignVCenter, self._color)
        p.setPen(QColor(200, 208, 220))
        f2 = p.font(); f2.setPixelSize(11); f2.setBold(False)
        p.setFont(f2)
        p.drawText(bx + box_w - 62, by + box_w + 4, 58, info_h, Qt.AlignVCenter, "点击取色")
        p.end()

    def mouseMoveEvent(self, e):
        self._pos = e.globalPosition().toPoint()
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.picked.emit(self._color)
            self.close()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.cancelled.emit()
            self.close()


def start_color_picker(on_picked):
    app = QApplication.instance()
    if getattr(app, "_dockit_picker", None) is not None:
        return
    screen = app.screenAt(QCursor.pos()) or app.primaryScreen()
    ov = ColorPickerOverlay(screen)
    app._dockit_picker = ov

    def done(hexc):
        app._dockit_picker = None
        if hexc:
            on_picked(hexc)

    ov.picked.connect(done)
    ov.cancelled.connect(lambda: done(None))
    ov.showFullScreen()
    ov.raise_()
    ov.activateWindow()
