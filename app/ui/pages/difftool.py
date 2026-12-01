# -*- coding: utf-8 -*-
"""文本对比：两段文本逐行差异高亮（基于 difflib）"""
import difflib

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from app.ui.theme import ThemeManager
from app.ui.widgets import Card, EmptyState, PageTemplate, ghost_btn, sample_btn

MONO = 'font-family:Consolas,monospace;font-size:12.5px;'
MAX_LINES = 5000


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def diff_html(a: str, b: str) -> tuple[str, int, int]:
    al = a.splitlines()[:MAX_LINES]
    bl = b.splitlines()[:MAX_LINES]
    sm = difflib.SequenceMatcher(None, al, bl, autojunk=False)
    pal = ThemeManager.instance().pal
    add_bg, rem_bg, same_fg = "#16A34A1F", "#E5484D1F", pal["text_sub"]
    rows = []
    add = rem = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for line in al[i1:i2]:
                rows.append(f'<div style="color:{same_fg};">{_esc(line)}</div>')
        elif tag == "delete":
            rem += i2 - i1
            for line in al[i1:i2]:
                rows.append(f'<div style="background:{rem_bg};color:{pal["danger"]};">{_esc(line)}</div>')
        elif tag == "insert":
            add += j2 - j1
            for line in bl[j1:j2]:
                rows.append(f'<div style="background:{add_bg};color:{pal["success"]};">{_esc(line)}</div>')
        else:  # replace
            rem += i2 - i1
            add += j2 - j1
            for line in al[i1:i2]:
                rows.append(f'<div style="background:{rem_bg};color:{pal["danger"]};">{_esc(line)}</div>')
            for line in bl[j1:j2]:
                rows.append(f'<div style="background:{add_bg};color:{pal["success"]};">{_esc(line)}</div>')
    return "<pre style='margin:0;white-space:pre-wrap;font-family:Consolas,monospace;font-size:12.5px;line-height:1.5;'>" + "".join(rows) + "</pre>", add, rem


class DiffPage(PageTemplate):
    def __init__(self):
        super().__init__("文本对比", "对比两段文本 / 两份配置的逐行差异，新增绿色、删除红色，自动实时比对", max_width=1400)

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        c1 = Card()
        l1 = c1.layout()
        t = QLabel("原文")
        t.setObjectName("CardTitle")
        l1.addWidget(t)
        self.left = QPlainTextEdit()
        self.left.setPlaceholderText("粘贴原文本…")
        self.left.setStyleSheet(MONO)
        l1.addWidget(self.left)
        cols.addWidget(c1, 1)

        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("新文本")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        self.right = QPlainTextEdit()
        self.right.setPlaceholderText("粘贴新文本…")
        self.right.setStyleSheet(MONO)
        l2.addWidget(self.right)
        cols.addWidget(c2, 1)

        c3 = Card()
        l3 = c3.layout()
        row = QHBoxLayout()
        t3 = QLabel("差异结果")
        t3.setObjectName("CardTitle")
        row.addWidget(t3)
        self.stat = QLabel("输入两侧文本后自动比对")
        self.stat.setObjectName("HintLabel")
        row.addSpacing(10)
        row.addWidget(self.stat)
        row.addStretch(1)
        sample = sample_btn(self._load_example)
        row.addWidget(sample)
        swap = ghost_btn("⇄ 左右交换", "swap")
        swap.clicked.connect(self._swap)
        row.addWidget(swap)
        clear = ghost_btn("清空", "clear")
        clear.clicked.connect(self._clear)
        row.addWidget(clear)
        l3.addLayout(row)
        from PySide6.QtWidgets import QTextEdit
        self.diff_empty = EmptyState("输入两侧文本即可自动比对", [
            "左右各粘贴一份文本，差异会逐行高亮",
            "绿色为新增，红色为删除（可点上方「试一试」看效果）",
        ], icon="🆚")
        l3.addWidget(self.diff_empty, 1)
        self.result = QTextEdit()
        self.result.setReadOnly(True)
        self.result.setMinimumHeight(220)
        self.result.setVisible(False)
        l3.addWidget(self.result)
        self.body.addWidget(c3, 1)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(400)
        self._timer.timeout.connect(self._diff)
        self.left.textChanged.connect(self._timer.start)
        self.right.textChanged.connect(self._timer.start)

    def _load_example(self):
        # 两版通知：改了时间与地点，删一句、加一句
        self.left.setPlainText(
            "关于本月例会的通知\n"
            "时间：本周五 14:00\n"
            "地点：三楼会议室 A\n"
            "参加人员：全体同事\n"
            "请提前准备周报。")
        self.right.setPlainText(
            "关于本月例会的通知\n"
            "时间：本周五 15:30\n"
            "地点：五楼大会议室\n"
            "参加人员：全体同事\n"
            "请提前准备周报，并带笔记本电脑。")

    def _swap(self):
        a, b = self.left.toPlainText(), self.right.toPlainText()
        self.left.setPlainText(b)
        self.right.setPlainText(a)

    def _clear(self):
        self.left.setPlainText("")
        self.right.setPlainText("")
        self.result.setHtml("")
        self.stat.setText("已清空")

    def _diff(self):
        a = self.left.toPlainText()
        b = self.right.toPlainText()
        if not a and not b:
            self.result.setHtml("")
            self.result.setVisible(False)
            self.diff_empty.setVisible(True)
            self.stat.setText("输入两侧文本后自动比对")
            return
        self.diff_empty.setVisible(False)
        self.result.setVisible(True)
        html, add, rem = diff_html(a, b)
        self.result.setHtml(html)
        if add == 0 and rem == 0:
            self.stat.setText("✓ 两侧内容完全一致")
        else:
            self.stat.setText(f"新增 {add} 行 · 删除 {rem} 行")
