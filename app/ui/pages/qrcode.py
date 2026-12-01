# -*- coding: utf-8 -*-
"""二维码生成：文本/网址 → PNG，可调尺寸、容错、颜色"""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (QColorDialog, QComboBox, QFileDialog, QHBoxLayout,
                               QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QTabWidget, QVBoxLayout, QWidget)

from app.core import qrgen
from app.core.config import Config
from app.ui.theme import ThemeManager
from app.ui.widgets import (Card, QHBoxLayout, PageTemplate, primary_btn,
                            sample_btn)


class _Swatch(QPushButton):
    def __init__(self, color: str, tip: str):
        super().__init__()
        self.color = color
        self.setFixedSize(34, 34)
        self.setToolTip(tip)
        self.setCursor(Qt.PointingHandCursor)
        self._apply()

    def _apply(self):
        self.setStyleSheet(
            f"QPushButton{{background:{self.color};border:2px solid "
            f"{ThemeManager.instance().pal['border_strong']};border-radius:8px;}}")

    def mousePressEvent(self, e):
        c = QColorDialog.getColor(QColor(self.color), self.window(), "选择颜色")
        if c.isValid():
            self.color = c.name()
            self._apply()
        super().mousePressEvent(e)


class QrSinglePanel(QWidget):
    def __init__(self, page=None):
        super().__init__()
        self.page = page
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        cols = QHBoxLayout()
        cols.setSpacing(14)

        c1 = Card()
        l1 = c1.layout()
        head = QHBoxLayout()
        t = QLabel("二维码内容")
        t.setObjectName("CardTitle")
        head.addWidget(t)
        head.addStretch(1)
        head.addWidget(sample_btn(self._load_example))
        l1.addLayout(head)
        self.content = QPlainTextEdit()
        self.content.setPlaceholderText("输入文本、网址、Wi-Fi 信息、名片信息…\n例如：https://example.com")
        self.content.setMinimumHeight(130)
        l1.addWidget(self.content)

        row = QHBoxLayout()
        lab = QLabel("尺寸")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.size = QComboBox()
        self.size.addItems(["512 × 512", "256 × 256", "1024 × 1024", "2048 × 2048"])
        row.addWidget(self.size, 1)
        lab2 = QLabel("容错")
        lab2.setObjectName("CardDesc")
        row.addWidget(lab2)
        self.level = QComboBox()
        self.level.addItems(list(qrgen.LEVELS.keys()))
        self.level.setCurrentIndex(1)
        row.addWidget(self.level, 1)
        l1.addLayout(row)

        crow = QHBoxLayout()
        clab = QLabel("前景色")
        clab.setObjectName("CardDesc")
        crow.addWidget(clab)
        self.fg = _Swatch("#111111", "二维码前景色")
        crow.addWidget(self.fg)
        blab = QLabel("背景色")
        blab.setObjectName("CardDesc")
        crow.addWidget(blab)
        self.bg = _Swatch("#FFFFFF", "二维码背景色")
        crow.addWidget(self.bg)
        crow.addStretch(1)
        l1.addLayout(crow)

        btns = QHBoxLayout()
        gen = primary_btn("生成二维码", "play")
        gen.clicked.connect(self._gen)
        btns.addWidget(gen)
        save = QPushButton("保存为 PNG")
        save.clicked.connect(self._save)
        save.setEnabled(False)
        self.save_btn = save
        btns.addWidget(save)
        btns.addStretch(1)
        l1.addLayout(btns)
        self.err = QLabel("")
        self.err.setObjectName("HintLabel")
        l1.addWidget(self.err)
        l1.addStretch(1)
        cols.addWidget(c1, 1)

        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("预览")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        self.preview = QLabel("  生成后在此预览  ")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumSize(300, 300)
        self.preview.setStyleSheet(
            f"background:{self._checker_css()};border-radius:10px;")
        l2.addWidget(self.preview)
        cols.addWidget(c2)
        lay.addLayout(cols, 1)

        self._img = None
        self.content.textChanged.connect(self._auto)

    def _checker_css(self) -> str:
        return ("qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #F2F4F8,stop:1 #E4E8EF)")

    def _toast(self, text, tone="info"):
        if self.page and hasattr(self.page, "toast"):
            self.page.toast(text, tone)

    def _auto(self):
        if self.content.toPlainText().strip():
            self._gen(silent=True)

    def _load_example(self):
        """二维码示例：一条网址，填入后自动生成预览"""
        self.content.setPlainText("https://example.com/文档百宝箱?from=qr")
        self._gen()

    def _gen(self, silent=False):
        text = self.content.toPlainText().strip()
        if not text:
            if not silent:
                self._toast("请输入二维码内容", "warn")
            return
        try:
            px = int(self.size.currentText().split(" ")[0])
            level = qrgen.LEVELS[self.level.currentText()]
            self._img = qrgen.make_qr(text, px, level, self.fg.color, self.bg.color)
        except Exception as e:
            self.err.setText(f"✗ 生成失败：{e}")
            return
        self.err.setText(f"✓ 生成成功（{px}×{px}，{self.level.currentText()[:1]} 级容错）")
        pm = QPixmap.fromImage(self._to_qimage(self._img))
        self.preview.setPixmap(pm.scaled(self.preview.width() - 8, self.preview.height() - 8,
                                         Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.save_btn.setEnabled(True)
        if not silent:
            self._toast("二维码已生成", "success")

    def _to_qimage(self, pil_img):
        from PySide6.QtGui import QImage
        import io
        from PIL.Image import Image as PilImage
        buf = io.BytesIO()
        pil_img.save(buf, "PNG")
        data = buf.getvalue()
        img = QImage()
        img.loadFromData(data, "PNG")
        return img

    def _save(self):
        if self._img is None:
            return
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~"))
        path, _ = QFileDialog.getSaveFileName(self.window(), "保存二维码",
                                              os.path.join(d, "二维码.png"), "PNG 图片 (*.png)")
        if not path:
            return
        try:
            self._img.save(path, "PNG")
            Config.set("output/last_dir", os.path.dirname(path))
            Config.bump("stat/converted", 1)
            self._toast(f"已保存：{os.path.basename(path)}", "success")
        except Exception as e:
            self._toast(f"保存失败：{e}", "error")


class QrPage(PageTemplate):

    @property
    def content(self):
        return self._single_panel.content

    @property
    def _gen(self):
        return self._single_panel._gen

    @property
    def _img(self):
        return getattr(self._single_panel, "_img", None)

    @property
    def save_btn(self):
        return self._single_panel.save_btn

    @property
    def content(self):
        return self._single_panel.content

    @property
    def text(self):
        return self._single_panel.content

    @property
    def _pil_img(self):
        return getattr(self._single_panel, "_img", None)

    """二维码：单个生成 + 批量生成（标签页）"""

    def __init__(self):
        super().__init__("二维码生成", "单个生成（自定义颜色容错）+ 批量生成（Word 导入打包 ZIP）",
                         max_width=1400)
        tabs = QTabWidget()
        self.body.addWidget(tabs, 1)

        single = QWidget()
        sl = QVBoxLayout(single)
        sl.setContentsMargins(0, 0, 0, 0)
        self._single_panel = QrSinglePanel(self)
        sl.addWidget(self._single_panel)
        tabs.addTab(single, "单个生成")

        from app.ui.pages.qrbatch import QrBatchPage
        self.batch_panel = QrBatchPage()
        tabs.addTab(self.batch_panel, "批量生成")
