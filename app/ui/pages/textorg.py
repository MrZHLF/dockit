# -*- coding: utf-8 -*-
"""文本整理：去重、排序、提取、格式化等 14 种一键整理操作"""
import os
import re

from PySide6.QtWidgets import (QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QVBoxLayout)

from app.ui.theme import ThemeManager
from app.ui.widgets import (Card, PageTemplate, ghost_btn, copy_btn, primary_btn,
                            sample_btn)

from PySide6.QtCore import Qt
MONO = 'font-family:Consolas,monospace;font-size:12.5px;'

TOOLS = [
    ("去重（保序）", "dedupe"), ("排序 A→Z", "sort"), ("排序 Z→A", "rsort"),
    ("按长度排序", "sortlen"), ("反转行序", "reverse"), ("删除空行", "noempty"),
    ("去行首尾空白", "trim"), ("加行号", "number"), ("去掉行号", "denumber"),
    ("全角→半角", "full_half"), ("大小写互换", "swapcase"), ("去除 HTML 标签", "strip_html"),
    ("提取手机号", "phone"), ("提取邮箱", "email"), ("提取 URL", "url"),
    ("提取身份证号", "idcard"), ("制表符→空格", "tab2sp"), ("合并连续空行", "merge_blank"),
]


def apply_tool(text: str, tool: str) -> str:
    lines = text.splitlines()
    if tool == "dedupe":
        # 无换行的单行清单（如「苹果、香蕉、苹果」）→ 按分隔符切词去重后原样拼接
        if "\n" not in text.strip():
            parts = [p for p in re.split(r"[、,，;；|]|\s+", text) if p]
            if len(parts) > 1:
                seen, out = set(), []
                for p in parts:
                    if p not in seen:
                        seen.add(p)
                        out.append(p)
                m = re.search(r"[、,，;；|]\s*|\s+", text)   # 保留原分隔符样式（如「, 」）
                return (m.group(0) if m else " ").join(out)
            return text
        # 行去重：按「strip 后相同」判重（复制来的文本常带尾随空格，
        # 严格按原文比较会看起来"没生效"），保留首次出现的原始行
        seen, out = set(), []
        for ln in lines:
            key = ln.strip()
            if not key:
                out.append(ln)          # 空行不参与判重
            elif key not in seen:
                seen.add(key)
                out.append(ln)
        return "\n".join(out)
    if tool == "sort":
        return "\n".join(sorted(lines))
    if tool == "rsort":
        return "\n".join(sorted(lines, reverse=True))
    if tool == "sortlen":
        return "\n".join(sorted(lines, key=lambda s: (len(s), s)))
    if tool == "reverse":
        return "\n".join(reversed(lines))
    if tool == "noempty":
        return "\n".join(ln for ln in lines if ln.strip())
    if tool == "trim":
        return "\n".join(ln.strip() for ln in lines)
    if tool == "number":
        return "\n".join(f"{i}. {ln}" for i, ln in enumerate(lines, 1))
    if tool == "denumber":
        return "\n".join(re.sub(r"^\s*\d+[.、）)]\s*", "", ln) for ln in lines)
    if tool == "full_half":
        table = {0x3000: 0x20}
        table.update({c: c - 0xFEE0 for c in range(0xFF01, 0xFF5F)})
        return text.translate(table)
    if tool == "swapcase":
        return text.swapcase()
    if tool == "strip_html":
        return re.sub(r"<[^>]+>", "", text)
    if tool == "phone":
        return "\n".join(re.findall(r"1[3-9]\d{9}", text))
    if tool == "email":
        # \w 会匹配中文（"邮件a@b.com"整体算一个），必须限定 ASCII
        return "\n".join(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text))
    if tool == "url":
        # 排除中文与全角标点，避免 URL 一直连到后面的中文
        return "\n".join(re.findall(r"https?://[^\s，,。；：！？\"'<>（）【】,;()\u4e00-\u9fff]+", text))
    if tool == "idcard":
        return "\n".join(re.findall(r"\d{6}(?:18|19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx]", text))
    if tool == "tab2sp":
        return text.replace("\t", "    ")
    if tool == "merge_blank":
        return re.sub(r"\n{3,}", "\n\n", text)
    return text


class TextOrgPage(PageTemplate):
    def __init__(self):
        super().__init__("文本整理", "18 种一键整理：去重排序、提取手机号/邮箱/URL、格式转换——双栏对照",
                         max_width=None)
        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        c1 = Card()
        l1 = c1.layout()
        row1 = QHBoxLayout()
        t1 = QLabel("原文")
        t1.setObjectName("CardTitle")
        row1.addWidget(t1)
        row1.addStretch(1)
        row1.addWidget(copy_btn(lambda: self.input.toPlainText(), self.toast, "复制原文"))
        row1.addWidget(sample_btn(self._load_example))
        b_clear = ghost_btn("清空", "clear")
        b_clear.clicked.connect(lambda: (self.input.setPlainText(""),
                                         self.output.setPlainText("")))
        row1.addWidget(b_clear)
        l1.addLayout(row1)
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("粘贴需要整理的文本…")
        self.input.setStyleSheet(MONO)
        l1.addWidget(self.input, 1)
        cols.addWidget(c1, 1)

        c2 = Card()
        l2 = c2.layout()
        row2 = QHBoxLayout()
        t2 = QLabel("结果")
        t2.setObjectName("CardTitle")
        row2.addWidget(t2)
        row2.addStretch(1)
        row2.addWidget(copy_btn(lambda: self.output.toPlainText(), self.toast, "复制结果"))
        l2.addLayout(row2)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setStyleSheet(MONO)
        l2.addWidget(self.output, 1)
        cols.addWidget(c2, 1)

        c3 = Card()
        l3 = c3.layout()
        t3 = QLabel("一键整理（点击即对原文执行，结果写入右侧）")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        grid_rows = [TOOLS[i:i + 6] for i in range(0, len(TOOLS), 6)]
        for row_items in grid_rows:
            h = QHBoxLayout()
            h.setSpacing(6)
            for name, key in row_items:
                b = QPushButton(name)
                b.setCursor(Qt.PointingHandCursor)
                b.clicked.connect(lambda _=False, k=key: self._apply(k))
                h.addWidget(b)
            h.addStretch(1)
            l3.addLayout(h)
        self.stat = QLabel("")
        self.stat.setObjectName("HintLabel")
        l3.addWidget(self.stat)
        self.body.addWidget(c3)
        self.body.addStretch(1)

    def _load_example(self):
        """示例文本：含重复行/手机号/邮箱/URL/全角/空行，去重效果一眼可见"""
        self.input.setPlainText(
            "会议时间：本周五 14:00\n"
            "联系人：王经理 13812345678\n"
            "报名邮箱：hr@example.com\n"
            "资料下载 https://docs.example.com/meeting\n"
            "会议时间：本周五 14:00\n"
            "备用电话１３９８７６５４３２１（全角数字）\n"
            "\n"
            "联系人：王经理 13812345678\n")
        self._apply("dedupe")

    def _apply(self, key: str):
        try:
            self._apply_impl(key)
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.toast(f"整理出错：{type(e).__name__}: {e}", "error")

    def _apply_impl(self, key: str):
        text = self.input.toPlainText()
        if not text:
            self.toast("请先输入文本", "warn")
            return
        out = apply_tool(text, key)
        self.output.setPlainText(out)
        name = dict(TOOLS).get(key, key)
        extra = ""
        if key == "dedupe":
            sep_re = "[、,，;；|]|\\s+"
            if "\n" not in text.strip():
                n_before = len(re.split(sep_re, text))
                n_after = len(re.split(sep_re, out))
                extra = (f"（去重 {n_before - n_after} 个重复项）"
                         if n_before > n_after else "（未发现重复项）")
            else:
                before = len([ln for ln in text.splitlines() if ln.strip()])
                after = len([ln for ln in out.splitlines() if ln.strip()])
                extra = (f"（去除 {before - after} 行重复）"
                         if before > after else "（未发现重复行）")
        self.stat.setText(f"✓ 已执行「{name}」：{len(text):,} → {len(out):,} 字符{extra}")
