# -*- coding: utf-8 -*-
"""单词默写卷：粘贴「单词 + 释义」清单，生成英译中 / 中译英默写卷（可打印）。
可选本地听写（Windows SAPI5 离线语音，pyttsx3 存在时启用）。"""
import os
import random
import re

from PySide6.QtCore import Qt, QThread
from PySide6.QtGui import QFont
from PySide6.QtPrintSupport import QPrintPreviewDialog, QPrinter
from PySide6.QtWidgets import (QApplication, QComboBox, QFileDialog,
                               QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QPushButton, QSpinBox, QVBoxLayout)

from app.core.config import Config
from app.ui.widgets import (Card, PageTemplate, copy_btn, ghost_btn, note_card,
                            primary_btn, sample_btn)


def parse_word_list(text: str) -> list[tuple[str, str]]:
    """每行一个词：word<分隔>释义。分隔符：Tab / 两个以上空格 / 「 - 」 / 逗号；
    若都没有（如「grape 葡萄」单空格 + 中文释义），按 ASCII词→中文 智能切分。"""
    out = []
    for line in text.splitlines():
        line = line.strip().lstrip("•·-.、 ")
        if not line:
            continue
        parts = [x.strip() for x in re.split(r"\t|\s{2,}|\s+-\s+|——|，|,", line) if x.strip()]
        word, meaning = (parts + ["", ""])[:2] if parts else ("", "")
        if parts and len(parts) == 1:
            m = re.match(r"^([A-Za-z][A-Za-z'\-\. ]*?)\s+([\u4e00-\u9fff].*)$", line)
            if m:
                word, meaning = m.group(1).strip(), m.group(2).strip()
        if not word:
            continue
        out.append((word, meaning))
    return out


def build_html(rows: list[tuple[str, str]], title: str, mode: int, cols: int,
               with_meta: bool = True) -> str:
    """mode: 0 英译中（给单词写意思） 1 中译英（给意思写单词）
    尺寸规则（踩过的坑）：
    - 字号一律 pt：QTextDocument 打印/导 PDF 时 px 不随打印机 DPI 缩放，
      1200dpi 下 12px 会小到看不清；
    - 边框一律 px：表格边框只认 px（pt 不渲染）；
    - 书写线空格必须在顶层单层表格里（嵌套表格的空单元格边框会被丢弃）。"""
    total = len(rows)
    head = ""
    if with_meta:
        head = (
            # 标题
            f"<div style='text-align:center;font-size:18pt;font-weight:700;"
            f"color:#111;'>{title}</div>"
            # 日期/姓名/得分 信息行
            f"<div style='text-align:center;color:#555;font-size:10pt;"
            f"margin:10pt 0 4pt;'>"
            f"日期：____________　　姓名：____________　　得分：____________"
            f"</div>"
            f"<div style='text-align:center;color:#999;font-size:9pt;"
            f"margin:0 0 6pt;'>共 {total} 词 · {'英译中' if mode == 0 else '中译英'}</div>"
            # 表头分隔线（顶层单行表格，边框用 px 才渲染）
            "<table width='100%' cellspacing='0' cellpadding='0'>"
            "<tr><td style='border-bottom:2px solid #333;'>&nbsp;</td></tr>"
            "</table>")

    def cell_idx(i):
        return (f"<td style='width:{idx_w:.5g}%;text-align:center;color:#AAAAAA;"
                f"font-size:9pt;'>{i}</td>")

    def cell_cue(text):
        return (f"<td style='width:{cue_w:.5g}%;padding:3pt 5pt;font-size:12pt;"
                f"color:#111;'>{text}</td>")

    def cell_blank():
        return (f"<td style='width:{blank_w:.5g}%;"
                f"border-bottom:2px solid #666;padding:17pt 4pt 3pt;'>&nbsp;</td>")

    rows_per_col = -(-total // cols)   # 每栏词数（列优先编号：1..n 在第 1 栏）
    unit = 100.0 / cols
    idx_w = 4.0
    cue_w = unit * 0.42
    blank_w = unit - idx_w - cue_w - 1.5
    # 顶层单层表格：cols 组 [序号|题目|书写线]，单元宽度按栏数均分
    body = "<table width='100%' cellspacing='0' cellpadding='0'>"
    for r in range(rows_per_col):
        body += "<tr>"
        for c in range(cols):
            k = c * rows_per_col + r          # 该栏第 r 行对应的全局词序号
            if k < total:
                w, m = rows[k]
                cue = w if mode == 0 else (m if m else w)
                body += cell_idx(k + 1) + cell_cue(cue) + cell_blank()
            else:
                body += (f"<td style='width:{idx_w:.5g}%;'></td>"
                         f"<td style='width:{cue_w:.5g}%;'></td>"
                         f"<td></td>")
        body += "</tr>"
    body += "</table>"

    html = (f"<html><body style='font-family:Microsoft YaHei;font-size:12pt;'>"
            f"{head}{body}</body></html>")
    return html


class WordTestPage(PageTemplate):
    def __init__(self):
        super().__init__("单词默写卷", "粘贴单词表生成英译中 / 中译英默写卷，可打印与本地听写",
                         max_width=1400)
        self._rows: list[tuple[str, str]] = []
        self._tts_worker = None

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---- 左：输入 ----
        c1 = Card()
        l1 = c1.layout()
        head1 = QHBoxLayout()
        t1 = QLabel("单词清单（每行：单词 + 释义，可用 Tab/逗号/双空格分隔）")
        t1.setObjectName("CardTitle")
        head1.addWidget(t1)
        head1.addStretch(1)
        head1.addWidget(copy_btn(lambda: self.input.toPlainText(), self.toast, "复制清单"))
        head1.addWidget(sample_btn(self._load_example))
        l1.addLayout(head1)
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText(
            "apple　苹果\nbanana  香蕉\norange - 橙子\n第 2 列留空则只出英文")
        l1.addWidget(self.input, 1)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("模式"))
        self.mode = QComboBox()
        self.mode.addItems(["英译中（给单词写意思）", "中译英（给意思写单词）"])
        row1.addWidget(self.mode, 1)
        row1.addWidget(QLabel("栏数"))
        self.cols = QComboBox()
        self.cols.addItems(["2 栏", "1 栏", "3 栏"])
        row1.addWidget(self.cols)
        l1.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("标题"))
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("英语单词默写卷")
        row2.addWidget(self.title_edit, 1)
        self.shuffle_btn = ghost_btn("乱序", "refresh")
        self.shuffle_btn.setToolTip("打乱单词顺序（每次点击重新洗牌）")
        row2.addWidget(self.shuffle_btn)
        l1.addLayout(row2)

        btn_row = QHBoxLayout()
        self.gen_btn = primary_btn("生成默写卷", "play")
        btn_row.addWidget(self.gen_btn)
        self.print_btn = ghost_btn("打印…", None)
        btn_row.addWidget(self.print_btn)
        self.pdf_btn = ghost_btn("导出 PDF", "save")
        btn_row.addWidget(self.pdf_btn)
        self.tts_btn = ghost_btn("▶ 本地听写", "play")
        self.tts_btn.setToolTip("逐词朗读（Windows 离线语音），可暂停")
        btn_row.addWidget(self.tts_btn)
        btn_row.addStretch(1)
        l1.addLayout(btn_row)
        self.info = QLabel("")
        self.info.setObjectName("HintLabel")
        l1.addWidget(self.info)
        note_card(l1, ["中译英模式建议每行都带释义；没有释义的行会退回显示英文。",
                       "打印后沿书写线默写；「本地听写」用 Windows 自带语音逐词报听写。"])
        cols.addWidget(c1, 4)

        # ---- 右：预览 ----
        c2 = Card()
        l2 = c2.layout()
        head2 = QHBoxLayout()
        t2 = QLabel("预览")
        t2.setObjectName("CardTitle")
        head2.addWidget(t2)
        head2.addStretch(1)
        l2.addLayout(head2)
        from PySide6.QtWidgets import QTextBrowser
        self.preview = QTextBrowser()
        self.preview.setOpenExternalLinks(False)
        self.preview.setStyleSheet("background:white;color:#111;")
        l2.addWidget(self.preview, 1)
        cols.addWidget(c2, 6)

        self.gen_btn.clicked.connect(self._gen)
        self.print_btn.clicked.connect(self._print)
        self.pdf_btn.clicked.connect(self._export_pdf)
        self.shuffle_btn.clicked.connect(self._shuffle)
        self.tts_btn.clicked.connect(self._toggle_tts)
        from app.ui.widgets import bind_run_shortcut
        bind_run_shortcut(self, self._gen)
        self._gen()

    # ---------------- 逻辑 ----------------
    def _load_example(self):
        self.input.setPlainText(
            "apple\t苹果\nbanana  香蕉\norange - 橙子\ntake off 脱下\n"
            "grape 葡萄\nrun  跑步\npeach 桃子\nlemon 柠檬")
        self.title_edit.setText("三年级英语单词默写卷")
        self._gen()

    def _collect(self) -> list[tuple[str, str]]:
        rows = parse_word_list(self.input.toPlainText())
        if self.shuffle_btn.property("shuffled"):
            random.shuffle(rows)
        return rows

    def _shuffle(self):
        self.shuffle_btn.setProperty("shuffled", True)
        self.shuffle_btn.style().unpolish(self.shuffle_btn)
        self._gen()

    def _gen(self):
        rows = self._collect()
        self._rows = rows
        if not rows:
            self.preview.setHtml("<div style='color:#999;'>请先粘贴单词清单</div>")
            self.info.setText("未识别到单词")
            return
        title = self.title_edit.text().strip() or "英语单词默写卷"
        cols = [2, 1, 3][self.cols.currentIndex()]
        html = build_html(rows, title, self.mode.currentIndex(), cols)
        self.preview.setHtml(html)
        self.info.setText(f"识别 {len(rows)} 个单词 · "
                          f"{'英译中' if self.mode.currentIndex() == 0 else '中译英'} · {cols} 栏")

    def _doc(self):
        from PySide6.QtGui import QTextDocument
        rows = self._collect()
        title = self.title_edit.text().strip() or "英语单词默写卷"
        cols = [2, 1, 3][self.cols.currentIndex()]
        doc = QTextDocument()
        doc.setDefaultFont(QFont("Microsoft YaHei", 11))
        doc.setHtml(build_html(rows, title, self.mode.currentIndex(), cols))
        return doc

    def _print(self):
        if not self._rows:
            self.toast("请先粘贴单词清单", "warn")
            return
        printer = QPrinter(QPrinter.HighResolution)
        preview = QPrintPreviewDialog(printer, self.window())
        preview.paintRequested.connect(lambda p: self._doc().print_(p))
        preview.exec()

    def _export_pdf(self):
        if not self._rows:
            self.toast("请先粘贴单词清单", "warn")
            return
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        title = self.title_edit.text().strip() or "单词默写卷"
        path, _ = QFileDialog.getSaveFileName(self.window(), "导出默写卷 PDF",
                                              os.path.join(d, title + ".pdf"),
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

    # ---------------- 本地听写 ----------------
    def _toggle_tts(self):
        if self._tts_worker is not None and self._tts_worker.isRunning():
            self._tts_worker.stop()
            self.tts_btn.setText("▶ 本地听写")
            return
        words = [w for w, _m in self._collect()] or []
        if not words:
            self.toast("请先粘贴单词清单", "warn")
            return
        try:
            import pyttsx3   # noqa: F401
        except ImportError:
            self.toast("本机未安装语音组件（pip install pyttsx3）", "warn")
            return
        self._tts_words = words
        self.tts_btn.setText("⏹ 停止听写")
        self._tts_worker = _TtsWorker(words)
        self._tts_worker.finished.connect(lambda: self.tts_btn.setText("▶ 本地听写"))
        self._tts_worker.start()


class _TtsWorker(QThread):
    """逐词朗读线程（pyttsx3 需在单线程内 init/run）"""

    def __init__(self, words: list):
        super().__init__()
        self.words = words
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        try:
            import pyttsx3
            engine = pyttsx3.init()
            rate = engine.getProperty("rate")
            engine.setProperty("rate", int(rate * 0.8))   # 听写语速放慢
            for w in self.words:
                if self._stop:
                    break
                engine.say(w)
                engine.runAndWait()
                import time
                time.sleep(2.2)   # 留出书写时间
            try:
                engine.stop()
            except Exception:
                pass
        except Exception:
            pass
