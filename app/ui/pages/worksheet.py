# -*- coding: utf-8 -*-
"""口算练习卷：随机生成加减乘除题目，大字打印 A4 / 导出 PDF（面向家长与学生）"""
import os

from PySide6.QtGui import QFont, QTextDocument
from PySide6.QtPrintSupport import QPrintPreviewDialog, QPrinter
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSpinBox, QTextBrowser, QVBoxLayout)

from app.core import worksheet
from app.core.config import Config
from app.ui.widgets import Card, PageTemplate, ghost_btn, primary_btn


class WorksheetPage(PageTemplate):
    def __init__(self):
        super().__init__("口算练习卷", "随机生成加减乘除练习题，大字打印 A4 / 导出 PDF——适合小学生天天练",
                         max_width=1400)   # 全宽，预览区拉到最大
        self._problems: list[dict] = []

        # ---------------- 配置条（紧凑两行） ----------------
        c1 = Card()
        l1 = c1.layout()
        l1.setSpacing(8)
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("运算类型"))
        self.op_add = QCheckBox("加法 ＋"); self.op_add.setChecked(True)
        self.op_sub = QCheckBox("减法 －"); self.op_sub.setChecked(True)
        self.op_mul = QCheckBox("乘法 ×")
        self.op_div = QCheckBox("除法 ÷")
        for b in (self.op_add, self.op_sub, self.op_mul, self.op_div):
            row1.addWidget(b)
        row1.addSpacing(12)
        row1.addWidget(QLabel("位数"))
        self.digits = QComboBox()
        self.digits.addItems(["一位数", "两位数", "三位数", "四位数"])
        self.digits.setCurrentIndex(1)
        row1.addWidget(self.digits)
        row1.addSpacing(12)
        row1.addWidget(QLabel("难度"))
        self.diff = QComboBox()
        self.diff.addItems(["标准（含进位退位）", "简单（不进位不退位，表内乘除）"])
        self.diff.setToolTip("简单模式：加法不进位、减法不退位、乘除限定在九九乘法表内，适合一二年级")
        row1.addWidget(self.diff, 1)
        l1.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("题量"))
        self.count = QSpinBox()
        self.count.setRange(5, 300)
        self.count.setValue(40)
        row2.addWidget(self.count)
        row2.addSpacing(8)
        row2.addWidget(QLabel("每行题数"))
        self.cols = QComboBox()
        self.cols.addItems(["每行 3 题（大字）", "每行 4 题（推荐）", "每行 5 题（紧凑）"])
        self.cols.setCurrentIndex(1)
        row2.addWidget(self.cols)
        row2.addSpacing(8)
        row2.addWidget(QLabel("打印字号"))
        self.font_pt = QComboBox()
        self.font_pt.addItems(["大（16pt，推荐）", "特大（20pt）", "标准（12pt）"])
        self.font_pt.setCurrentIndex(0)
        self.font_pt.setToolTip("A4 纸打印时题目文字的大小；建议一二年级用「特大」")
        row2.addWidget(self.font_pt)
        self.vertical = QCheckBox("竖式计算")
        self.vertical.setToolTip("按小学竖式排版（上数、+/-号与下数、横线、答题留白）。"
                                 "竖式仅支持加法与减法，勾选后自动切到加减")
        self.vertical.toggled.connect(self._on_vertical)
        row2.addWidget(self.vertical)
        self.with_ans = QCheckBox("附答案页")
        row2.addWidget(self.with_ans)
        row2.addStretch(1)
        l1.addLayout(row2)

        row3 = QHBoxLayout()
        row3.addWidget(QLabel("标题"))
        self.title_edit = QLineEdit("数学口算练习卷")
        row3.addWidget(self.title_edit, 1)
        gen = primary_btn("生成练习卷", "check")
        gen.clicked.connect(self._gen)
        from app.ui.widgets import bind_run_shortcut
        bind_run_shortcut(self, self._gen)
        row3.addWidget(gen)
        regen = ghost_btn("换一套", "refresh")
        regen.clicked.connect(lambda: self._gen())
        row3.addWidget(regen)
        row3.addSpacing(8)
        print_btn = primary_btn("打印", "settings")
        print_btn.setToolTip(
            "先弹出本程序的预览窗口（可翻页缩放）；在预览窗口点「打印」后会打开 Windows 系统打印对话框，\n"
            "其顶部显示的「此应用不支持打印预览」是 Win11 系统对所有传统桌面程序的统一提示，\n"
            "并非本程序故障——预览已在前面完成，选好打印机直接打印即可。")
        print_btn.clicked.connect(self._print)
        row3.addWidget(print_btn)
        pdf_btn = QPushButton("导出 PDF", None)
        pdf_btn.clicked.connect(self._export_pdf)
        row3.addWidget(pdf_btn)
        copy_t = ghost_btn("复制题目", "copy")
        copy_t.clicked.connect(self._copy_text)
        row3.addWidget(copy_t)
        l1.addLayout(row3)
        self.body.addWidget(c1)

        # ---------------- 预览（全宽大面积） ----------------
        c2 = Card()
        l2 = c2.layout()
        l2.setSpacing(6)
        self.preview = QTextBrowser()
        self.preview.setOpenExternalLinks(False)
        self.preview.setStyleSheet("background:white;color:#111;")
        l2.addWidget(self.preview, 1)
        self.body.addWidget(c2, 1)
        self._gen()

    # ---------------- 逻辑 ----------------
    def _selected_ops(self) -> list:
        ops = []
        if self.op_add.isChecked():
            ops.append("+")
        if self.op_sub.isChecked():
            ops.append("-")
        if self.op_mul.isChecked():
            ops.append("×")
        if self.op_div.isChecked():
            ops.append("÷")
        if self.vertical.isChecked():
            ops = [o for o in ops if o in ("+", "-")]   # 竖式仅支持加减
        return ops

    def _on_vertical(self, checked: bool):
        """竖式模式：仅加减可用（乘除灰置），若原先勾了乘除则自动取消"""
        self.op_mul.setEnabled(not checked)
        self.op_div.setEnabled(not checked)
        if checked and (self.op_mul.isChecked() or self.op_div.isChecked()):
            self.op_mul.setChecked(False)
            self.op_div.setChecked(False)
            self.op_add.setChecked(True)
            self.op_sub.setChecked(True)
            self.toast("竖式仅支持加法与减法，已自动切换", "info")

    def _gen(self):
        try:
            self._problems = worksheet.gen_problems(
                self._selected_ops(), self.digits.currentIndex() + 1,
                self.count.value(), no_carry=(self.diff.currentIndex() == 1))
        except ValueError as e:
            self.toast(str(e), "warn")
            return
        self._render()
        self.toast(f"已生成 {len(self._problems)} 道题", "success")

    def _render(self):
        cols = [3, 4, 5][self.cols.currentIndex()]
        font_pt = [16, 20, 12][self.font_pt.currentIndex()]
        html = worksheet.build_html(self._problems,
                                    self.title_edit.text().strip() or "数学口算练习卷",
                                    cols, self.with_ans.isChecked(), font_pt,
                                    vertical=self.vertical.isChecked())
        self.preview.setHtml(html)

    def _doc(self) -> QTextDocument:
        doc = QTextDocument()
        doc.setDefaultFont(QFont("Microsoft YaHei", 11))
        doc.setHtml(self.preview.toHtml())
        return doc

    def _print(self):
        if not self._problems:
            self.toast("请先生成练习卷", "warn")
            return
        printer = QPrinter(QPrinter.HighResolution)
        preview = QPrintPreviewDialog(printer, self.window())
        preview.paintRequested.connect(lambda p: self._doc().print_(p))
        preview.exec()

    def _export_pdf(self):
        if not self._problems:
            self.toast("请先生成练习卷", "warn")
            return
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        path, _ = QFileDialog.getSaveFileName(
            self.window(), "导出练习卷 PDF",
            os.path.join(d, (self.title_edit.text().strip() or "练习卷") + ".pdf"),
            "PDF 文件 (*.pdf)")
        if not path:
            return
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        self._doc().print_(printer)
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        self.toast(f"已导出：{os.path.basename(path)}", "success")

    def _copy_text(self):
        from PySide6.QtWidgets import QApplication
        cols = [3, 4, 5][self.cols.currentIndex()]
        QApplication.clipboard().setText(worksheet.problems_to_text(self._problems, cols))
        self.toast("题目文本已复制", "success")
