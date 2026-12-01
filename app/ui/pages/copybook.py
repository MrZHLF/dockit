# -*- coding: utf-8 -*-
"""字帖生成器：田字格 / 米字格 / 方格 / 拼音田字格 / 英语四线格。
QPainter 直接排版绘制（格线/拼音/描红字），支持打印预览与导出 PDF。全离线。"""
import os
import math

from PySide6.QtCore import Qt, QPointF
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtPrintSupport import QPrintPreviewDialog, QPrinter
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QScrollArea, QSpinBox,
                               QVBoxLayout, QWidget)

from app.core.config import Config
from pypinyin import lazy_pinyin, Style
from app.ui.widgets import Card, PageTemplate, ghost_btn, note_card, primary_btn

PAGE_W_MM, PAGE_H_MM = 210.0, 297.0
MARGIN_MM = 14.0
GRID_COLORS = {"line": QColor("#F0C8C0"), "line2": QColor("#F4DAD4"), "text": QColor("#1F2329"),
               "pinyin": QColor("#3E6FA8"), "title": QColor("#1F2329")}
FONT_CANDIDATES = ("KaiTi", "楷体", "楷体_GB2312", "STKaiti", "SimSun")


def pick_kai_font() -> str:
    from PySide6.QtGui import QFontDatabase
    fams = set(QFontDatabase.families())
    for f in FONT_CANDIDATES:
        if f in fams:
            return f
    return "SimSun"


class CopybookConfig:
    def __init__(self):
        self.style_idx = 0          # 0田字 1米字 2方格 3拼音田字 4英语四线
        self.text = ""
        self.repeat = 2             # 每字重复次数
        self.cell_mm = 15.0         # 格边长
        self.title = ""
        self.show_pinyin = True     # 仅对 0/1/2 生效（格上方拼音行）
        self.font_family = pick_kai_font()

    @property
    def style_name(self):
        return ("田字格", "米字格", "方格", "拼音田字格", "英语四线格")[self.style_idx]

    @property
    def is_english(self):
        return self.style_idx == 4

    @property
    def has_pinyin_band(self):
        return self.style_idx == 3

    @property
    def pinyin_row(self):
        """田/米/方格样式时，拼音是否绘制在格上方独立小行"""
        return self.show_pinyin and not self.has_pinyin_band and not self.is_english

    def cells(self) -> list[tuple[str, str]]:
        """展开为 [(显示字符, 拼音)] 序列"""
        out = []
        if self.is_english:
            for ch in self.text:
                if ch.isascii() and not ch.isspace():
                    out.append((ch, ""))
            return out
        seen = set()
        for ch in self.text:
            if ch.isspace() or ch in "\n\r\t":
                continue
            py = ""
            if ch.isascii() and ch.isalnum():
                py = ""
            elif ch not in seen:
                try:
                    parts = lazy_pinyin(ch, style=Style.TONE, strict=False)
                    py = parts[0] if parts else ""
                except Exception:
                    py = ""
            seen.add(ch)
            for _ in range(max(1, self.repeat)):
                out.append((ch, py))
        return out

    def page_layout(self) -> tuple[int, int, int]:
        """返回 (每页格数, 每行格数, 总页数)"""
        usable_w = PAGE_W_MM - 2 * MARGIN_MM
        usable_h = PAGE_H_MM - 2 * MARGIN_MM - 16   # 标题区
        cell_h = self.cell_mm * (1.55 if self.has_pinyin_band else
                                 (1.22 if self.pinyin_row else 1.0))
        cols = max(2, int(usable_w / self.cell_mm))
        rows = max(2, int(usable_h / cell_h))
        per = cols * rows
        total = max(1, len(self.cells()))
        pages = max(1, math.ceil(total / per))
        return per, cols, pages


def _dashed_line(p: QPainter, x1, y1, x2, y2, color, width=1.0):
    pen = QPen(color, width, Qt.DashLine)
    pen.setDashPattern([4, 3])
    p.setPen(pen)
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _solid_line(p: QPainter, x1, y1, x2, y2, color, width=1.0):
    p.setPen(QPen(color, width))
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def paint_page(p: QPainter, cfg: CopybookConfig, page_idx: int,
               rect_px, scale_px_per_mm: float):
    """在给定像素矩形内绘制第 page_idx 页字帖（含标题）"""
    mm = scale_px_per_mm
    c_grid, c_grid2 = GRID_COLORS["line"], GRID_COLORS["line2"]
    cells = cfg.cells()
    per, cols, pages = cfg.page_layout()
    cell = cfg.cell_mm * mm
    cell_h = cell * (1.55 if cfg.has_pinyin_band else (1.22 if cfg.pinyin_row else 1.0))
    ox = rect_px.x() + MARGIN_MM * mm
    oy = rect_px.y() + MARGIN_MM * mm

    # 标题
    title = cfg.title.strip() or f"{cfg.style_name}字帖"
    f = QFont(cfg.font_family)
    f.setPixelSize(max(10, int(6.5 * mm)))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(GRID_COLORS["title"]))
    p.drawText(int(rect_px.x() + MARGIN_MM * mm), int(oy + 5.5 * mm),
               f"{title}　·　{cfg.style_name}")
    oy += 16 * mm

    start = page_idx * per
    end = min(len(cells), start + per)
    n_rows = per // cols

    for r in range(n_rows):
        for cidx in range(cols):
            k = r * cols + cidx
            x0 = ox + cidx * cell
            y0 = oy + r * cell_h
            rect_cells = (x0, y0, x0 + cell, y0 + cell_h)
            if cfg.is_english:
                _paint_english_cell(p, cfg, rect_cells, c_grid, c_grid2)
            elif cfg.has_pinyin_band:
                _paint_pinyin_cell(p, cfg, rect_cells, c_grid, c_grid2)
            else:
                _paint_plain_cell(p, cfg, rect_cells, c_grid, c_grid2)
            if start + k < end:
                ch, py = cells[start + k]
                _paint_char(p, cfg, rect_cells, ch, py)


def _paint_plain_cell(p, cfg, rc, c_grid, c_grid2):
    x0, y0, x1, y1 = rc
    _solid_line(p, x0, y0, x1, y0, c_grid)
    _solid_line(p, x1, y0, x1, y1, c_grid)
    _solid_line(p, x0, y1, x1, y1, c_grid)
    _solid_line(p, x0, y0, x0, y1, c_grid)
    if cfg.style_idx == 0 or cfg.style_idx == 1:      # 田字/米字 中线
        _dashed_line(p, x0, (y0 + y1) / 2, x1, (y0 + y1) / 2, c_grid2)
        _dashed_line(p, (x0 + x1) / 2, y0, (x0 + x1) / 2, y1, c_grid2)
    if cfg.style_idx == 1:                             # 米字 对角线
        _dashed_line(p, x0, y0, x1, y1, c_grid2)
        _dashed_line(p, x1, y0, x0, y1, c_grid2)


def _paint_pinyin_cell(p, cfg, rc, c_grid, c_grid2):
    x0, y0, x1, y1 = rc
    band = (y1 - y0) * 0.38
    # 拼音四线（上带）
    for i in range(4):
        yy = y0 + band * i / 3
        _solid_line(p, x0, yy, x1, yy, c_grid2 if i in (0, 3) else c_grid)
    # 下部田字格
    gx0, gy0, gx1, gy1 = x0, y0 + band, x1, y1
    _solid_line(p, gx0, gy0, gx1, gy0, c_grid)
    _solid_line(p, gx1, gy0, gx1, gy1, c_grid)
    _solid_line(p, gx0, gy1, gx1, gy1, c_grid)
    _solid_line(p, gx0, gy0, gx0, gy1, c_grid)
    _dashed_line(p, gx0, (gy0 + gy1) / 2, gx1, (gy0 + gy1) / 2, c_grid2)
    _dashed_line(p, (gx0 + gx1) / 2, gy0, (gx0 + gx1) / 2, gy1, c_grid2)


def _paint_english_cell(p, cfg, rc, c_grid, c_grid2):
    x0, y0, x1, y1 = rc
    for i in range(4):
        yy = y0 + (y1 - y0) * (0.18 + 0.64 * i / 3)
        _solid_line(p, x0, yy, x1, yy, c_grid if i in (1, 2) else c_grid2)


def _paint_char(p, cfg, rc, ch: str, py: str):
    x0, y0, x1, y1 = rc
    f = QFont(cfg.font_family)
    if cfg.is_english:
        # 四线格：基线在第 3 条线，字高占中带
        lines = [y0 + (y1 - y0) * (0.18 + 0.64 * i / 3) for i in range(4)]
        f.setPixelSize(max(6, int((lines[2] - lines[1]) * 1.5)))
        p.setFont(f)
        p.setPen(QColor(GRID_COLORS["text"]))
        p.drawText(QPointF(x0, lines[2]), ch)
        return
    if cfg.has_pinyin_band:
        band = (y1 - y0) * 0.38
        if py:
            fp = QFont("Calibri")
            fp.setPixelSize(max(6, int(band * 0.42)))
            p.setFont(fp)
            p.setPen(QColor(GRID_COLORS["pinyin"]))
            p.drawText(QPointF(x0 + (x1 - x0) / 2 - len(py) * band * 0.14,
                               y0 + band * 2 / 3 + band * 0.12), py)
        gx0, gy0, gx1, gy1 = x0, y0 + band, x1, y1
        f.setPixelSize(max(6, int((gy1 - gy0) * 0.78)))
        p.setFont(f)
        p.setPen(QColor(GRID_COLORS["text"]))
        p.drawText(QPointF(gx0, gy1 - (gy1 - gy0) * 0.10), ch)
        return
    # 拼音小行
    if cfg.pinyin_row and py:
        fp = QFont("Calibri")
        fp.setPixelSize(max(5, int((y1 - y0) * 0.22)))
        p.setFont(fp)
        p.setPen(QColor(GRID_COLORS["pinyin"]))
        p.drawText(QPointF(x0 + (x1 - x0) / 2 - len(py) * (y1 - y0) * 0.075, y0 + (y1 - y0) * 0.22), py)
    f.setPixelSize(max(6, int((y1 - y0) * (0.62 if cfg.pinyin_row else 0.76))))
    p.setFont(f)
    p.setPen(QColor(GRID_COLORS["text"]))
    p.drawText(QPointF(x0, y1 - (y1 - y0) * (0.13 if cfg.pinyin_row else 0.09)), ch)


def render_page_pixmap(cfg: CopybookConfig, page_idx: int, width_px: int = 860) -> QPixmap:
    """渲染某一页为 QPixmap（预览用）"""
    h = int(width_px * PAGE_H_MM / PAGE_W_MM)
    pm = QPixmap(width_px, h)
    pm.fill(QColor("#FFFFFF"))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.TextAntialiasing, True)
    paint_page(p, cfg, page_idx, pm.rect().adjusted(4, 4, -4, -4), width_px / PAGE_W_MM)
    p.end()
    return pm


class CopybookPage(PageTemplate):
    def __init__(self):
        super().__init__("字帖生成器", "田字格 / 米字格 / 拼音田字格 / 英语四线格，逐字重复排版，可打印",
                         max_width=1400)
        self.cfg = CopybookConfig()
        self.cfg.text = "永字八法人间四月天"
        self.cfg.title = ""
        self._previews: list[QWidget] = []

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---- 左：配置 ----
        c1 = Card()
        l1 = c1.layout()
        row_t = QHBoxLayout()
        t = QLabel("字帖内容（每行一段，逐字生成）")
        row_t.addWidget(t)
        row_t.addStretch(1)
        from app.ui.widgets import sample_btn as _sb
        row_t.addWidget(_sb(self._load_example))
        l1.addLayout(row_t)
        t.setObjectName("CardTitle")
        l1.addWidget(t)
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("输入要练的字，例如：\n一二三四五\n金木水火土")
        self.input.setFixedHeight(180)
        l1.addWidget(self.input)
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("样式"))
        self.style_combo = QComboBox()
        self.style_combo.addItems(["田字格", "米字格", "方格", "拼音田字格", "英语四线格"])
        row1.addWidget(self.style_combo, 1)
        row1.addWidget(QLabel("每字重复"))
        self.repeat = QSpinBox()
        self.repeat.setRange(1, 10)
        self.repeat.setValue(2)
        row1.addWidget(self.repeat)
        l1.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("格大小"))
        self.cell_combo = QComboBox()
        self.cell_combo.addItems(["大格 18mm", "中格 15mm", "小格 12mm"])
        self.cell_combo.setCurrentIndex(1)
        row2.addWidget(self.cell_combo, 1)
        self.pinyin_chk = QCheckBox("格上方标拼音")
        self.pinyin_chk.setChecked(True)
        row2.addWidget(self.pinyin_chk)
        l1.addLayout(row2)

        row3 = QHBoxLayout()
        row3.addWidget(QLabel("标题"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("默认：XX字帖")
        row3.addWidget(self.title_edit, 1)
        l1.addLayout(row3)

        btn_row = QHBoxLayout()
        self.reg_btn = primary_btn("生成字帖", "play")
        btn_row.addWidget(self.reg_btn)
        self.print_btn = ghost_btn("打印…", None)
        btn_row.addWidget(self.print_btn)
        self.pdf_btn = ghost_btn("导出 PDF", "save")
        btn_row.addWidget(self.pdf_btn)
        btn_row.addStretch(1)
        l1.addLayout(btn_row)
        note_card(l1, ["楷体描红建议配合浅色打印；英语四线格模式只取英文与数字。"])
        cols.addWidget(c1, 4)

        # ---- 右：预览 ----
        c2 = Card()
        l2 = c2.layout()
        head = QHBoxLayout()
        t2 = QLabel("预览")
        t2.setObjectName("CardTitle")
        head.addWidget(t2)
        head.addStretch(1)
        self.page_info = QLabel("")
        self.page_info.setObjectName("HintLabel")
        head.addWidget(self.page_info)
        l2.addLayout(head)
        self.scroll = QScrollArea()
        # 必须 True：False 时 holder 不会按内容 sizeHint 生长（实测 16x16），
        # 预览标签被整个裁掉 → 用户看到"预览没有东西"
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QScrollArea.NoFrame)
        holder = QWidget()
        self.holder_lay = QVBoxLayout(holder)
        self.holder_lay.setContentsMargins(8, 8, 8, 8)
        self.holder_lay.setSpacing(10)
        self.scroll.setWidget(holder)
        self.scroll.setMinimumWidth(420)
        l2.addWidget(self.scroll, 1)
        cols.addWidget(c2, 6)

        self.reg_btn.clicked.connect(self._regen)
        self.print_btn.clicked.connect(self._print)
        from app.ui.widgets import bind_run_shortcut
        bind_run_shortcut(self, self._regen)
        self.pdf_btn.clicked.connect(self._export_pdf)
        self._regen()

    # ---------------- 生成与渲染 ----------------
    def _load_example(self):
        """填入示例文字，让新用户 3 秒上手"""
        self.input.setPlainText("一二三四五\n金木水火土\n天地玄黄")
        self.title_edit.setText("我的字帖")
        self._regen()

    def _collect_cfg(self) -> CopybookConfig:
        cfg = CopybookConfig()
        cfg.style_idx = self.style_combo.currentIndex()
        cfg.repeat = int(self.repeat.value())
        cfg.cell_mm = (18.0, 15.0, 12.0)[self.cell_combo.currentIndex()]
        cfg.title = self.title_edit.text().strip()
        cfg.show_pinyin = self.pinyin_chk.isChecked()
        cfg.text = self.input.toPlainText()
        if not cfg.text.strip():
            cfg.text = "永字八法人间四月天"
        return cfg

    def _regen(self):
        self.cfg = self._collect_cfg()
        while self.holder_lay.count():
            it = self.holder_lay.takeAt(0)
            if it and it.widget():
                it.widget().deleteLater()
        _per, _cols, pages = self.cfg.page_layout()
        pages = min(pages, 8)
        for i in range(pages):
            lab = QLabel()
            lab.setPixmap(render_page_pixmap(self.cfg, i, 780))
            lab.setStyleSheet("border:1px solid #C9D0DB;background:white;")
            lab.setAlignment(Qt.AlignCenter)
            self.holder_lay.addWidget(lab)
        self.holder_lay.addStretch(1)
        self.page_info.setText(f"共 {self.cfg.page_layout()[2]} 页（预览最多 8 页）"
                               f" · 字符 {len(self.cfg.cells())} 个")

    def _paint_to_printer(self, p: QPainter, printer: QPrinter):
        pages = min(self.cfg.page_layout()[2], 8)
        for i in range(pages):
            if i > 0:
                printer.newPage()
            rect = p.viewport()
            scale = min(rect.width() / PAGE_W_MM, rect.height() / PAGE_H_MM)
            ox = rect.x() + (rect.width() - PAGE_W_MM * scale) / 2
            oy = rect.y() + (rect.height() - PAGE_H_MM * scale) / 2
            from PySide6.QtCore import QRect
            target = QRect(int(ox), int(oy), int(PAGE_W_MM * scale), int(PAGE_H_MM * scale))
            p.fillRect(target, QColor("#FFFFFF"))
            paint_page(p, self.cfg, i, target.adjusted(2, 2, -2, -2), scale)

    def _print(self):
        printer = QPrinter(QPrinter.HighResolution)
        preview = QPrintPreviewDialog(printer, self.window())
        preview.paintRequested.connect(lambda pr: self._paint_to_printer(QPainter(pr), pr))
        preview.exec()

    def _export_pdf(self):
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        name = (self.title_edit.text().strip() or "字帖") + ".pdf"
        path, _ = QFileDialog.getSaveFileName(self.window(), "导出字帖 PDF",
                                              os.path.join(d, name), "PDF 文件 (*.pdf)")
        if not path:
            return
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        p = QPainter(printer)
        try:
            self._paint_to_printer(p, printer)
        finally:
            p.end()
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        self.toast(f"已导出：{os.path.basename(path)}", "success")
