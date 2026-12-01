# -*- coding: utf-8 -*-
"""古文竖排：文字竖向排版（传统右起 / 现代左起）、实例加载、字体字号/字间距/列间距、
纸色字色、描红+米字格、印章落款、翻页预览、打印与导出 PNG/PDF、简繁转换。"""
import os

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import (QColor, QFont, QFontDatabase, QImage, QPainter, QPen,
                           QPixmap)
from PySide6.QtPrintSupport import QPrintPreviewDialog, QPrinter
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QFontComboBox,
                               QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QPushButton, QSizePolicy, QSpinBox, QVBoxLayout,
                               QWidget)

from app.core.config import Config
from app.ui.widgets import Card, PageTemplate, ghost_btn, note_card, primary_btn

# 直排标点映射（Unicode 竖排形式）
V_PUNCT = {"，": "︐", "。": "︒", "、": "︑", "！": "︕", "？": "︖",
           "（": "︵", "）": "︶", "【": "︗", "】": "︘", "-": "︲", "…": "︰",
           "《": "︽", "》": "︾", "「": "﹁", "」": "﹂", "『": "﹄", "』": "﹄"}
# 避头尾：收尾标点不出现在列首
NO_HEAD = set("，。、！？）】》」』︐︒︑︕︖︶︘︾﹄﹂")

EXAMPLES = {
    "古诗 · 静夜思": "床前明月光，\n疑是地上霜。\n举头望明月，\n低头思故乡。",
    "古诗 · 春晓": "春眠不觉晓，\n处处闻啼鸟。\n夜来风雨声，\n花落知多少。",
    "古诗 · 登鹳雀楼": "白日依山尽，\n黄河入海流。\n欲穷千里目，\n更上一层楼。",
    "古文 · 陋室铭（节选）": "山不在高，有仙则名。\n水不在深，有龙则灵。\n斯是陋室，惟吾德馨。\n"
                        "苔痕上阶绿，草色入帘青。\n谈笑有鸿儒，往来无白丁。",
    "古文 · 爱莲说（节选）": "予独爱莲之出淤泥而不染，\n濯清涟而不妖，\n中通外直，\n"
                        "不蔓不枝，\n香远益清，亭亭净植。",
    "现代文 · 示例": "竖排是汉字传统的书写方式，\n自上而下，自右而左。\n"
                  "这份文档演示了 DocKit 的竖排排版功能：\n字体、字号、字距、列距、纸色与字色均可调整。",
}


def _font_list() -> list:
    fams = QFontDatabase.families()
    prefer = ["KaiTi", "楷体", "楷体_GB2312", "STKaiti", "SimSun", "宋体",
              "Microsoft YaHei", "微软雅黑", "SimHei", "黑体"]
    return [f for f in prefer if f in fams] + \
           [f for f in fams if f not in prefer and any(
               k in f for k in ("楷", "宋", "黑", "Kai", "Sun", "Hei", "Serif"))]


def vchar(ch: str) -> str:
    return V_PUNCT.get(ch, ch)


class VTextPage(PageTemplate):
    def __init__(self):
        super().__init__("古文竖排", "文字竖向排版（传统右起）：实例、字体字号、字距列距、纸色字色、描红与印章、打印导出",
                         max_width=1400)
        # 状态（先于 UI 创建）
        self._bg = QColor("#F7F1E3")
        self._fg = QColor("#2B2B2B")
        self.red_mode = False
        self.grid_on = True
        self.red_alpha = 28
        self.seal_on = False
        self.seal_shape = 0
        self.page_index = 0
        self._pages_cache: list = []

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---------- 左：文本与设置 ----------
        left = QVBoxLayout()
        left.setSpacing(10)
        cols.addLayout(left, 5)

        c1 = Card()
        l1 = c1.layout()
        head = QHBoxLayout()
        t1 = QLabel("文本内容")
        t1.setObjectName("CardTitle")
        head.addWidget(t1)
        head.addStretch(1)
        self.clear_btn = ghost_btn("清空", "clear")
        self.clear_btn.clicked.connect(self._clear_text)
        head.addWidget(self.clear_btn)
        l1.addLayout(head)
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("输入或粘贴文本（空行分段，每段一列起）…")
        self.input.setFixedHeight(150)
        l1.addWidget(self.input)
        exrow = QHBoxLayout()
        exrow.addWidget(QLabel("加载实例"))
        self.example_combo = QComboBox()
        for k in EXAMPLES:
            self.example_combo.addItem(k)
        exrow.addWidget(self.example_combo, 1)
        load_btn = primary_btn("加载", "open")
        load_btn.clicked.connect(self._load_example)
        exrow.addWidget(load_btn)
        l1.addLayout(exrow)
        left.addWidget(c1)

        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("排版设置")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        fonts = _font_list()
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("字体"))
        self.font_combo = QFontComboBox()
        for f in fonts:
            self.font_combo.addItem(f)
        if fonts:
            self.font_combo.setCurrentText(fonts[0])
        row1.addWidget(self.font_combo, 1)
        row1.addWidget(QLabel("字号"))
        self.size_spin = QSpinBox()
        self.size_spin.setRange(10, 96)
        self.size_spin.setValue(28)
        row1.addWidget(self.size_spin)
        l2.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("字间距"))
        self.letter_spin = QSpinBox()
        self.letter_spin.setRange(0, 24)
        self.letter_spin.setValue(4)
        row2.addWidget(self.letter_spin)
        row2.addWidget(QLabel("列间距"))
        self.col_spin = QSpinBox()
        self.col_spin.setRange(0, 60)
        self.col_spin.setValue(14)
        row2.addWidget(self.col_spin)
        row2.addWidget(QLabel("方向"))
        self.dir_combo = QComboBox()
        self.dir_combo.addItems(["右起（传统）", "左起（现代）"])
        row2.addWidget(self.dir_combo, 1)
        l2.addLayout(row2)

        row3 = QHBoxLayout()
        row3.addWidget(QLabel("纸色"))
        self.bg_btn = QPushButton("　")
        self.bg_btn.setFixedSize(40, 24)
        self.bg_btn.setToolTip("竖排作品的纸色（背景色），点击自定义")
        self.bg_btn.clicked.connect(lambda: self._pick_color("bg"))
        row3.addWidget(self.bg_btn)
        row3.addWidget(QLabel("字色"))
        self.fg_btn = QPushButton("　")
        self.fg_btn.setFixedSize(40, 24)
        self.fg_btn.setToolTip("竖排作品的字色（前景色），点击自定义")
        self.fg_btn.clicked.connect(lambda: self._pick_color("fg"))
        row3.addWidget(self.fg_btn)
        row3.addWidget(QLabel("转换"))
        self.script_combo = QComboBox()
        self.script_combo.addItems(["简体", "繁体"])
        row3.addWidget(self.script_combo, 1)
        l2.addLayout(row3)
        self._sync_color_btns()
        left.addWidget(c2)

        # 描红 / 印章
        c4 = Card()
        l4 = c4.layout()
        t4 = QLabel("描红与落款")
        t4.setObjectName("CardTitle")
        l4.addWidget(t4)
        row4 = QHBoxLayout()
        self.red_chk = QCheckBox("描红模式")
        self.red_chk.setToolTip("淡字描红：字形变淡，适合蒙纸描写")
        row4.addWidget(self.red_chk)
        row4.addWidget(QLabel("淡度"))
        self.alpha_spin = QSpinBox()
        self.alpha_spin.setRange(5, 70)
        self.alpha_spin.setValue(28)
        self.alpha_spin.setToolTip("数值越小字越淡")
        row4.addWidget(self.alpha_spin)
        self.grid_chk = QCheckBox("米字格")
        self.grid_chk.setChecked(True)
        row4.addWidget(self.grid_chk)
        l4.addLayout(row4)
        row5 = QHBoxLayout()
        self.seal_chk = QCheckBox("印章落款")
        self.seal_chk.setToolTip("正文末尾自动加盖朱文印章")
        row5.addWidget(self.seal_chk)
        row5.addWidget(QLabel("印文"))
        self.seal_edit = QLineEdit()
        self.seal_edit.setText("DocKit")
        self.seal_edit.setMaxLength(4)
        self.seal_edit.setPlaceholderText("1~4 字")
        self.seal_edit.setFixedWidth(80)
        row5.addWidget(self.seal_edit)
        row5.addWidget(QLabel("形制"))
        self.seal_shape = QComboBox()
        self.seal_shape.addItems(["方形", "圆形"])
        row5.addWidget(self.seal_shape, 1)
        l4.addLayout(row5)
        left.addWidget(c4)

        c3 = Card()
        l3 = c3.layout()
        run_row = QHBoxLayout()
        self.print_btn = primary_btn("打印…", "print")
        run_row.addWidget(self.print_btn)
        self.png_btn = ghost_btn("导出当前页 PNG", "save")
        run_row.addWidget(self.png_btn)
        self.pdf_btn = ghost_btn("导出 PDF（全部页）", "save")
        run_row.addWidget(self.pdf_btn)
        run_row.addStretch(1)
        self.pages_label = QLabel("共 1 页")
        self.pages_label.setObjectName("HintLabel")
        run_row.addWidget(self.pages_label)
        l3.addLayout(run_row)
        left.addWidget(c3)
        note_card(left, ["竖排规则：自上而下成列，段落新起一列；标点自动直排并避头尾；"
                         "描红模式淡字+米字格适合蒙纸描写；印章随正文末尾自动落款。"])

        # ---------- 右：预览 + 翻页 ----------
        prev_card = Card()
        pl = prev_card.layout()
        phead = QHBoxLayout()
        pt = QLabel("预览")
        pt.setObjectName("CardTitle")
        phead.addWidget(pt)
        phead.addStretch(1)
        self.page_prev_btn = ghost_btn("◀", None)
        self.page_prev_btn.setToolTip("上一页")
        phead.addWidget(self.page_prev_btn)
        self.page_label = QLabel("第 1 / 1 页")
        self.page_label.setObjectName("HintLabel")
        phead.addWidget(self.page_label)
        self.page_next_btn = ghost_btn("▶", None)
        self.page_next_btn.setToolTip("下一页")
        phead.addWidget(self.page_next_btn)
        pl.addLayout(phead)
        self.canvas = _VCanvas(self)
        pl.addWidget(self.canvas, 1)
        cols.addWidget(prev_card, 6)

        # ---------- 信号 ----------
        self.input.textChanged.connect(self._refresh)
        self.font_combo.currentTextChanged.connect(self._refresh)
        self.size_spin.valueChanged.connect(self._refresh)
        self.letter_spin.valueChanged.connect(self._refresh)
        self.col_spin.valueChanged.connect(self._refresh)
        self.dir_combo.currentTextChanged.connect(self._refresh)
        self.script_combo.currentTextChanged.connect(self._refresh)
        self.red_chk.toggled.connect(self._on_red_toggle)
        self.alpha_spin.valueChanged.connect(self._refresh)
        self.grid_chk.toggled.connect(self._refresh)
        self.seal_chk.toggled.connect(self._refresh)
        self.seal_edit.textChanged.connect(self._refresh)
        self.seal_shape.currentIndexChanged.connect(self._refresh)
        self.print_btn.clicked.connect(self._print)
        self.png_btn.clicked.connect(self._export_png)
        self.pdf_btn.clicked.connect(self._export_pdf)
        self.page_prev_btn.clicked.connect(lambda: self._turn_page(-1))
        self.page_next_btn.clicked.connect(lambda: self._turn_page(1))
        self._load_example()

    # ---------------- 参数与文本 ----------------
    def _params(self):
        return {
            "font_family": self.font_combo.currentText() or "KaiTi",
            "font_px": self.size_spin.value(),
            "letter": self.letter_spin.value(),
            "col_gap": self.col_spin.value(),
            "rtl": self.dir_combo.currentIndex() == 0,
            "bg": self._bg,
            "fg": self._fg,
            "text": self._converted_text(),
            "red": self.red_mode,
            "red_alpha": self.red_alpha,
            "grid": self.grid_on,
            "seal": self.seal_on,
            "seal_text": self.seal_edit.text().strip() or "印",
            "seal_shape": self.seal_shape.currentIndex(),
        }

    def _converted_text(self):
        text = self.input.toPlainText()
        if self.script_combo.currentIndex() == 1:
            try:
                from zhconv import convert
                return convert(text, "zh-hant")
            except Exception:
                return text
        return text

    def _pick_color(self, which: str):
        c0 = self._bg if which == "bg" else self._fg
        c = QColorDialog.getColor(c0, self.window(), "选择颜色")
        if c.isValid():
            if which == "bg":
                self._bg = c
            else:
                self._fg = c
            self._sync_color_btns()
            self._refresh()

    def _sync_color_btns(self):
        if hasattr(self, "bg_btn") and hasattr(self, "fg_btn"):
            self.bg_btn.setStyleSheet(
                f"background:{self._bg.name()};border:1px solid #C9D0DB;border-radius:4px;")
            self.fg_btn.setStyleSheet(
                f"background:{self._fg.name()};border:1px solid #C9D0DB;border-radius:4px;")

    def _on_red_toggle(self, on):
        self.red_mode = on
        if on and not self.grid_chk.isChecked():
            self.grid_chk.setChecked(True)
        self._refresh()

    def _load_example(self):
        self.input.setPlainText(EXAMPLES.get(self.example_combo.currentText(), ""))

    def _clear_text(self):
        self.input.clear()
        self.toast("已清空，可粘贴自己的文本", "info")

    def _refresh(self, *_a):
        # 开关状态单点同步（复选框 → 属性）
        self.red_mode = self.red_chk.isChecked()
        self.grid_on = self.grid_chk.isChecked()
        self.seal_on = self.seal_chk.isChecked()
        self._pages_cache = self._paginate(794, 1123)
        self.page_index = max(0, min(self.page_index, len(self._pages_cache) - 1))
        self.pages_label.setText(f"共 {len(self._pages_cache)} 页")
        self.page_label.setText(f"第 {self.page_index + 1} / {len(self._pages_cache)} 页")
        self.page_prev_btn.setEnabled(self.page_index > 0)
        self.page_next_btn.setEnabled(self.page_index < len(self._pages_cache) - 1)
        self.canvas.update()

    def _turn_page(self, delta: int):
        self.page_index = max(0, min(self.page_index + delta,
                                     len(self._pages_cache) - 1))
        self._refresh()

    # ---------------- 竖排布局 ----------------
    def _paginate(self, width_px: int, height_px: int) -> list:
        """返回 [页][列（视觉左→右序）][字]，含避头尾"""
        p = self._params()
        margin = max(30, int(width_px * 0.06))
        cell_h = p["font_px"] + p["letter"]
        col_w = p["font_px"] + p["col_gap"]
        usable_h = height_px - margin * 2
        usable_w = width_px - margin * 2
        per_col = max(1, int(usable_h // cell_h))
        cols_per_page = max(1, int(usable_w // col_w))

        columns: list[list[str]] = []
        for para in p["text"].split("\n"):
            chars = [vchar(c) for c in para]
            if not chars:
                columns.append([])
                continue
            col: list[str] = []
            for ch in chars:
                if len(col) >= per_col and ch in NO_HEAD and col:
                    # 避头尾：收尾标点挤入本列列尾（略超底边距）
                    col.append(ch)
                    columns.append(col)
                    col = []
                    continue
                if len(col) >= per_col:
                    columns.append(col)
                    col = []
                col.append(ch)
            if col:
                columns.append(col)
        if not columns:
            columns = [[]]
        return [columns[i:i + cols_per_page]
                for i in range(0, len(columns), cols_per_page)]

    # ---------------- 绘制 ----------------
    def _paint_page(self, painter: QPainter, rect: QRect, page: list,
                    width_px: int, height_px: int, is_last: bool = False,
                    is_last_page: bool = False):
        p = self._params()
        painter.fillRect(rect, p["bg"])
        margin = max(30, int(width_px * 0.06))
        cell_h = p["font_px"] + p["letter"]
        col_w = p["font_px"] + p["col_gap"]
        font = QFont(p["font_family"])
        font.setPixelSize(p["font_px"])
        painter.setFont(font)

        def col_x(ci: int) -> int:
            if p["rtl"]:
                # 右起：首列贴右缘，后续列向左
                return int(rect.x() + width_px - margin - (ci + 1) * col_w)
            return int(rect.x() + margin + ci * col_w)

        for ci, col in enumerate(page):
            x = col_x(ci)
            for ri, ch in enumerate(col):
                y = rect.y() + margin + ri * cell_h
                if p["grid"]:
                    self._draw_grid(painter, x, y, p["font_px"])
                if p["red"]:
                    c = QColor(p["fg"])
                    c.setAlpha(max(8, int(255 * p["red_alpha"] / 100)))
                    painter.setPen(QPen(c))
                else:
                    painter.setPen(QPen(p["fg"]))
                painter.drawText(x, y + cell_h - p["letter"] - p["font_px"] * 0.08, ch)
        # 印章落款：仅最后一页，位于末列再往流向的下一格
        if is_last and is_last_page and p["seal"] and p["seal_text"]:
            slot = len(page)
            x = col_x(slot)
            if x >= rect.x() + margin - col_w * 0.5:
                self._draw_seal(painter, x, rect.y() + margin, p, col_w)

    def _draw_grid(self, painter: QPainter, x: int, y: int, size: int):
        """米字格：实线外框 + 虚线对角线与十字"""
        pen_solid = QPen(QColor(217, 167, 154, 150), 1)
        pen_dash = QPen(QColor(217, 167, 154, 110), 1, Qt.DashLine)
        painter.setPen(pen_solid)
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(x, y, size, size)
        painter.setPen(pen_dash)
        painter.drawLine(x, y, x + size, y + size)
        painter.drawLine(x + size, y, x, y + size)
        painter.drawLine(x, y + size / 2, x + size, y + size / 2)
        painter.drawLine(x + size / 2, y, x + size / 2, y + size)

    def _draw_seal(self, painter: QPainter, x: int, y: int, p: dict, col_w: float):
        """印章：朱红底白字，1~4 字，方/圆两种形制（传统印面右上→右下→左上→左下）"""
        text = p["seal_text"][:4]
        size = min(col_w * 0.96, p["font_px"] * 2.6)
        red = QColor("#C0392B")
        painter.setPen(QPen(red))
        painter.setBrush(red)
        if p["seal_shape"] == 0:
            painter.drawRoundedRect(QRect(int(x), int(y), int(size), int(size)), 4, 4)
        else:
            painter.drawEllipse(QRect(int(x), int(y), int(size), int(size)))
        painter.setPen(QPen(QColor("white")))
        f = QFont(p["font_family"])
        f.setPixelSize(max(10, int(size / (2.2 if len(text) > 2 else 1.6))))
        painter.setFont(f)
        chars = list(text)
        if len(chars) <= 2:
            for i, ch in enumerate(chars):
                painter.drawText(QRect(int(x), int(y + i * size / max(1, len(chars))),
                                       int(size), int(size / max(1, len(chars)))),
                                 Qt.AlignCenter, ch)
        else:
            order = [(1, 0), (1, 1), (0, 0), (0, 1)]   # (col,row) 传统印面序
            cell = size / 2
            for i, ch in enumerate(chars[:4]):
                cx, cy = order[i]
                painter.drawText(QRect(int(x + cx * cell), int(y + cy * cell),
                                       int(cell), int(cell)), Qt.AlignCenter, ch)

    # ---------------- 打印 / 导出 ----------------
    def _paint_to_printer(self, painter: QPainter, printer: QPrinter):
        pages = self._paginate(794, 1123)
        for i, page in enumerate(pages):
            if i > 0:
                printer.newPage()
            scale = min(painter.viewport().width() / 794,
                        painter.viewport().height() / 1123)
            ox = painter.viewport().x() + (painter.viewport().width() - 794 * scale) / 2
            oy = painter.viewport().y() + (painter.viewport().height() - 1123 * scale) / 2
            painter.translate(int(ox), int(oy))
            painter.scale(scale, scale)
            self._paint_page(painter, QRect(0, 0, 794, 1123), page, 794, 1123,
                             is_last=(i == len(pages) - 1),
                             is_last_page=(i == len(pages) - 1))
            painter.resetTransform()

    def _print(self):
        printer = QPrinter(QPrinter.HighResolution)
        preview = QPrintPreviewDialog(printer, self.window())
        preview.paintRequested.connect(lambda pr: self._paint_to_printer(QPainter(pr), pr))
        preview.exec()

    def _export_png(self):
        from PySide6.QtWidgets import QFileDialog
        pages = self._paginate(794, 1123)
        if not pages:
            return
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        path, _ = QFileDialog.getSaveFileName(
            self.window(), f"导出竖排 PNG（第 {self.page_index + 1} 页）",
            os.path.join(d, f"竖排排版_第{self.page_index + 1}页.png"), "PNG 图片 (*.png)")
        if not path:
            return
        scale = 2
        img = QImage(794 * scale, 1123 * scale, QImage.Format_RGB32)
        img.fill(0xFFFFFFFF)
        painter = QPainter(img)
        painter.scale(scale, scale)
        self._paint_page(painter, QRect(0, 0, 794, 1123),
                         pages[self.page_index], 794, 1123,
                         is_last=(self.page_index == len(pages) - 1),
                         is_last_page=(self.page_index == len(pages) - 1))
        painter.end()
        img.save(path)
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        self.toast(f"已导出第 {self.page_index + 1} 页：{os.path.basename(path)}", "success")

    def _export_pdf(self):
        from PySide6.QtWidgets import QFileDialog
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        path, _ = QFileDialog.getSaveFileName(self.window(), "导出竖排 PDF",
                                              os.path.join(d, "竖排排版.pdf"),
                                              "PDF 文件 (*.pdf)")
        if not path:
            return
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        painter = QPainter(printer)
        try:
            self._paint_to_printer(painter, printer)
        finally:
            painter.end()
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        self.toast(f"已导出：{os.path.basename(path)}", "success")


class _VCanvas(QWidget):
    """竖排预览画布：A4 比例缩放，显示当前页"""

    def __init__(self, page: VTextPage):
        super().__init__(page)
        self.page = page
        self.setMinimumHeight(420)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def paintEvent(self, ev):
        from PySide6.QtGui import QPainter as _QP
        p = _QP(self)
        p.setRenderHint(_QP.Antialiasing, True)
        p.fillRect(self.rect(), QColor("#525659"))
        scale = min((self.width() - 16) / 794, (self.height() - 16) / 1123)
        pw, ph = 794 * scale, 1123 * scale
        ox = (self.width() - pw) / 2
        oy = (self.height() - ph) / 2
        p.translate(int(ox), int(oy))
        p.scale(scale, scale)
        pages = self.page._pages_cache or self.page._paginate(794, 1123)
        idx = min(self.page.page_index, len(pages) - 1)
        self.page._paint_page(p, QRect(0, 0, 794, 1123), pages[idx], 794, 1123,
                              is_last=(idx == len(pages) - 1),
                              is_last_page=(idx == len(pages) - 1))
        p.end()
