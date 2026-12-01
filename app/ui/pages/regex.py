# -*- coding: utf-8 -*-
"""正则测试：实时匹配、分组提取、替换预览"""
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QVBoxLayout)

from app.ui.widgets import Card, PageTemplate, copy_btn, primary_btn, sample_btn


class RegexPage(PageTemplate):
    def __init__(self):
        super().__init__("正则测试", "输入正则与测试文本，实时查看匹配结果、分组与替换效果", max_width=1400)

        c = Card()
        l = c.layout_()
        row = QHBoxLayout()
        lab = QLabel("正则表达式")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.pattern = QLineEdit()
        self.pattern.setPlaceholderText(r"例如：\d{4}-\d{2}-\d{2} 或 (?P<year>\d+)年")
        self.pattern.setFixedHeight(34)
        row.addWidget(self.pattern, 1)
        self.flags_box = QHBoxLayout()
        self.flag_i = QCheckBox("忽略大小写")
        self.flag_m = QCheckBox("多行模式")
        self.flag_s = QCheckBox("点号匹配换行")
        self.flags_box.addWidget(self.flag_i)
        self.flags_box.addWidget(self.flag_m)
        self.flags_box.addWidget(self.flag_s)
        row.addLayout(self.flags_box)
        l.addLayout(row)
        self.err = QLabel("")
        self.err.setObjectName("HintLabel")
        l.addWidget(self.err)
        self.body.addWidget(c)

        cols = QHBoxLayout()
        cols.setSpacing(14)

        c2 = Card()
        l2 = c2.layout_()
        rowh = QHBoxLayout()
        t2 = QLabel("测试文本")
        t2.setObjectName("CardTitle")
        rowh.addWidget(t2)
        rowh.addStretch(1)
        rowh.addWidget(sample_btn(self._load_example))
        l2.addLayout(rowh)
        self.text_in = QPlainTextEdit()
        self.text_in.setPlaceholderText("粘贴测试文本…\n例如一段日志、一份名单、一篇文档片段")
        l2.addWidget(self.text_in)
        cols.addWidget(c2, 1)

        c3 = Card()
        l3 = c3.layout_()
        head = QHBoxLayout()
        self.match_stat = QLabel("0 处匹配")
        self.match_stat.setObjectName("CardTitle")
        head.addWidget(self.match_stat)
        head.addStretch(1)
        head.addWidget(copy_btn(self._all_matches, self.toast, "复制全部匹配"))
        l3.addLayout(head)
        self.matches = QPlainTextEdit()
        self.matches.setReadOnly(True)
        l3.addWidget(self.matches)
        cols.addWidget(c3, 1)
        self.body.addLayout(cols, 1)

        c4 = Card()
        l4 = c4.layout_()
        row4 = QHBoxLayout()
        lab4 = QLabel("替换为")
        lab4.setObjectName("CardDesc")
        row4.addWidget(lab4)
        self.replace = QLineEdit()
        self.replace.setPlaceholderText("支持 \\1 \\2 反向引用，例如：[\\1]")
        row4.addWidget(self.replace, 1)
        l4.addLayout(row4)
        row5 = QHBoxLayout()
        lab5 = QLabel("替换预览")
        lab5.setObjectName("CardDesc")
        row5.addWidget(lab5)
        self.preview = QLineEdit()
        self.preview.setReadOnly(True)
        row5.addWidget(self.preview, 1)
        row5.addWidget(copy_btn(lambda: self.preview.text(), self.toast, "复制替换结果"))
        l4.addLayout(row5)
        self.body.addWidget(c4)

        for w in (self.pattern, self.text_in, self.replace, self.flag_i, self.flag_m, self.flag_s):
            if hasattr(w, "textChanged"):
                w.textChanged.connect(self._run)
            else:
                w.toggled.connect(self._run)
        self._run()

    def _flags(self) -> int:
        f = 0
        if self.flag_i.isChecked():
            f |= re.IGNORECASE
        if self.flag_m.isChecked():
            f |= re.MULTILINE
        if self.flag_s.isChecked():
            f |= re.DOTALL
        return f

    def _all_matches(self) -> str:
        return "\n".join(self._match_values) if getattr(self, "_match_values", None) else ""

    def _load_example(self):
        # 手机号脱敏示例：匹配 + 分组 + 替换一次看全
        self.pattern.setText(r"(1[3-9]\d)\d{4}(\d{4})")
        self.replace.setText(r"\1****\2")
        self.text_in.setPlainText(
            "王经理 13812345678 提交了订单\n"
            "李会计 15987654321 审核通过\n"
            "备用号 19911112222 已停用")
        self._run()

    def _run(self):
        pat = self.pattern.text()
        text = self.text_in.toPlainText()
        if not pat or not text:
            self.err.setText("输入正则与测试文本后自动开始匹配")
            self.matches.setPlainText("")
            self.match_stat.setText("0 处匹配")
            return
        try:
            rx = re.compile(pat, self._flags())
        except re.error as e:
            self.err.setText(f"✗ 正则语法错误：{e}")
            self.matches.setPlainText("")
            return
        self.err.setText("✓ 正则合法")
        ms = list(rx.finditer(text))
        self.match_stat.setText(f"{len(ms)} 处匹配")
        self._match_values = [m.group(0) for m in ms[:500]]
        lines = []
        for i, m in enumerate(ms[:200], 1):
            groups = [g if g is not None else "—" for g in m.groups()]
            gd = f" | 分组: {groups}" if rx.groups else ""
            lines.append(f"#{i} [{m.start()}~{m.end()}] {m.group(0)!r}{gd}")
        if len(ms) > 200:
            lines.append(f"… 共 {len(ms)} 处，仅显示前 200 处")
        self.matches.setPlainText("\n".join(lines))
        try:
            self.preview.setText(rx.sub(self.replace.text(), text)[:2000])
        except re.error:
            self.preview.setText("")
