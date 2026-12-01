# -*- coding: utf-8 -*-
"""开发速查：HTTP 状态码 / ASCII 对照表 / Emoji 表情 / 常用正则"""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QScrollArea, QTabWidget, QVBoxLayout, QWidget)

from app.core import cheatsheet
from app.ui.theme import ThemeManager
from app.ui.widgets import Card, PageTemplate, copy_btn


class _StatusChip(QLabel):
    def __init__(self, code: int):
        super().__init__(str(code))
        self.setFixedSize(52, 26)
        self.setAlignment(Qt.AlignCenter)
        if code < 200:
            color = "#6366F1"
        elif code < 300:
            color = "#16A34A"
        elif code < 400:
            color = "#D97706"
        elif code < 500:
            color = "#E5484D"
        else:
            color = "#B91C1C"
        self.setStyleSheet(f"background:{color}22;color:{color};border-radius:7px;"
                           "font-weight:800;font-family:Consolas,monospace;font-size:13px;")


class CheatsheetPage(PageTemplate):
    def __init__(self):
        super().__init__("开发速查", "HTTP 状态码、ASCII 对照表、Emoji 表情、常用正则——点击即复制",
                         max_width=1400)
        self.tabs = QTabWidget()
        self.body.addWidget(self.tabs, 1)
        self.tabs.addTab(self._tab_http(), "HTTP 状态码")
        self.tabs.addTab(self._tab_ascii(), "ASCII 对照表")
        self.tabs.addTab(self._tab_emoji(), "Emoji 表情")
        self.tabs.addTab(self._tab_regex(), "常用正则")

    # ------------------------------------------------ HTTP 状态码
    def _tab_http(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        card = Card()
        l = card.layout_()
        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(8)
        for i, (code, name, desc) in enumerate(cheatsheet.HTTP_STATUS):
            grid.addWidget(_StatusChip(code), i, 0)
            name_lab = QLabel(name)
            name_lab.setStyleSheet("font-family:Consolas,monospace;font-weight:600;")
            grid.addWidget(name_lab, i, 1)
            desc_lab = QLabel(desc)
            desc_lab.setObjectName("CardDesc")
            grid.addWidget(desc_lab, i, 2)
        holder = QWidget()
        holder.setLayout(grid)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidget(holder)
        l.addWidget(sa, 1)
        lay.addWidget(card, 1)
        return w

    # ------------------------------------------------ ASCII
    def _tab_ascii(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        card = Card()
        l = card.layout_()
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(4)
        rows = cheatsheet.ascii_rows()
        per_col = 32
        mono = QFont("Consolas", 10)
        for idx, (dec, hexs, ch, desc) in enumerate(rows):
            r, c = idx % per_col, (idx // per_col) * 2
            item = QLabel(f"{dec:>3}  {hexs}  {ch}  {desc}")
            item.setFont(mono)
            item.setObjectName("HintLabel")
            item.setTextInteractionFlags(Qt.TextSelectableByMouse)
            item.setCursor(Qt.PointingHandCursor)
            item.mousePressEvent = lambda _=None, t=f"{dec} {hexs} {ch}": self._copy(t)
            grid.addWidget(item, r, c)
        holder = QWidget()
        holder.setLayout(grid)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidget(holder)
        l.addWidget(sa, 1)
        lay.addWidget(card, 1)
        tip = QLabel("点击任意行复制（十进制 + 十六进制 + 字符）；· 表示控制字符")
        tip.setObjectName("HintLabel")
        lay.addWidget(tip)
        return w

    # ------------------------------------------------ Emoji
    def _tab_emoji(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        card = Card()
        l = card.layout_()
        tip = QLabel("点击表情即复制到剪贴板")
        tip.setObjectName("HintLabel")
        l.addWidget(tip)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(8)
        for i, (emoji, name) in enumerate(cheatsheet.EMOJIS):
            cell = QFrame()
            cell.setObjectName("QuickCard")
            cell.setFixedSize(92, 72)
            cell.setCursor(Qt.PointingHandCursor)
            cl = QVBoxLayout(cell)
            cl.setContentsMargins(6, 8, 6, 6)
            cl.setSpacing(4)
            e = QLabel(emoji)
            e.setStyleSheet("font-size:24px;")
            e.setAlignment(Qt.AlignCenter)
            n = QLabel(name)
            n.setObjectName("HintLabel")
            n.setAlignment(Qt.AlignCenter)
            cl.addWidget(e)
            cl.addWidget(n)
            cell.mousePressEvent = lambda _=None, t=emoji: self._copy(t)
            grid.addWidget(cell, i // 8, i % 8)
        holder = QWidget()
        holder.setLayout(grid)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidget(holder)
        l.addWidget(sa, 1)
        lay.addWidget(card, 1)
        return w

    # ------------------------------------------------ 常用正则
    def _tab_regex(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        card = Card()
        l = card.layout_()
        tip = QLabel("点击「复制」拿去「正则测试」里直接用；示例文本用于核对")
        tip.setObjectName("HintLabel")
        l.addWidget(tip)
        for name, pattern, sample in cheatsheet.COMMON_PATTERNS:
            row = QHBoxLayout()
            lab = QLabel(name)
            lab.setMinimumWidth(150)
            lab.setStyleSheet("font-weight:600;")
            row.addWidget(lab)
            pat = QLineEdit(pattern)
            pat.setReadOnly(True)
            pat.setStyleSheet('font-family:Consolas,monospace;font-size:12px;')
            row.addWidget(pat, 1)
            row.addWidget(copy_btn(lambda p=pattern: p, self.toast, "复制正则"))
            l.addLayout(row)
        lay.addWidget(card)
        lay.addStretch(1)
        return w

    def _copy(self, text: str):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(text)
        self.toast("已复制", "success")
