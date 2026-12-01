# -*- coding: utf-8 -*-
"""JSON 工具：格式化 / 压缩 / 校验 / 排序"""
import json

from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QPlainTextEdit,
                               QPushButton, QVBoxLayout)

from app.ui.widgets import (Card, PageTemplate, copy_btn, ghost_btn, primary_btn,
                            sample_btn)


class JsonPage(PageTemplate):
    def __init__(self):
        super().__init__("JSON 工具", "格式化、压缩、校验、键排序，解析错误精确到行列", max_width=1400)

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # 输入
        c1 = Card()
        l1 = c1.layout_()
        row1 = QHBoxLayout()
        t1 = QLabel("输入 JSON")
        t1.setObjectName("CardTitle")
        row1.addWidget(t1)
        row1.addStretch(1)
        row1.addWidget(copy_btn(lambda: self.input.toPlainText(), self.toast, "复制输入"))
        paste = ghost_btn("粘贴", None)
        def do_paste():
            from PySide6.QtWidgets import QApplication
            self.input.setPlainText(QApplication.clipboard().text())
        paste.clicked.connect(do_paste)
        row1.addWidget(paste)
        row1.addWidget(sample_btn(self._load_example))
        l1.addLayout(row1)
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText('在此粘贴 JSON，例如：{"name": "张三", "age": 25}')
        self.input.setMinimumHeight(300)
        l1.addWidget(self.input)
        cols.addWidget(c1, 1)

        # 输出
        c2 = Card()
        l2 = c2.layout_()
        row2 = QHBoxLayout()
        t2 = QLabel("结果")
        t2.setObjectName("CardTitle")
        row2.addWidget(t2)
        row2.addStretch(1)
        row2.addWidget(copy_btn(lambda: self.output.toPlainText(), self.toast, "复制结果"))
        l2.addLayout(row2)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMinimumHeight(300)
        l2.addWidget(self.output)
        cols.addWidget(c2, 1)

        # 工具条
        c3 = Card()
        l3 = c3.layout_()
        btns = QHBoxLayout()
        self.indent2 = primary_btn("格式化（缩进 2）")
        self.indent2.clicked.connect(lambda: self._format(2))
        btns.addWidget(self.indent2)
        b4 = ghost_btn("缩进 4")
        b4.clicked.connect(lambda: self._format(4))
        btns.addWidget(b4)
        btns.addStretch(1)
        l3.addLayout(btns)

        btns2 = QHBoxLayout()
        minify = ghost_btn("压缩（单行）")
        minify.clicked.connect(self._minify)
        btns2.addWidget(minify)
        sort = ghost_btn("按键排序")
        sort.clicked.connect(lambda: self._format(2, sort_keys=True))
        btns2.addWidget(sort)
        validate = ghost_btn("仅校验", "check")
        validate.clicked.connect(self._validate)
        btns2.addWidget(validate)
        btns2.addStretch(1)
        self.sort_keys = QCheckBox("排序键")
        btns2.addWidget(self.sort_keys)
        self.ensure_ascii = QCheckBox("中文转义 \\uXXXX")
        btns2.addWidget(self.ensure_ascii)
        l3.addLayout(btns2)

        self.err = QLabel("就绪 · 输入 JSON 后点击上方按钮")
        self.err.setObjectName("HintLabel")
        l3.addWidget(self.err)
        self.stats = QLabel("")
        self.stats.setObjectName("HintLabel")
        l3.addWidget(self.stats)
        self.body.addWidget(c3)

        self.input.textChanged.connect(self._live_stats)

    def _parse(self):
        text = self.input.toPlainText().strip()
        if not text:
            raise ValueError("请先输入 JSON 内容")
        try:
            return json.loads(text), text
        except json.JSONDecodeError as e:
            raise ValueError(f"JSON 语法错误（第 {e.lineno} 行 第 {e.colno} 列）：{e.msg}")

    def _load_example(self):
        self.input.setPlainText(
            '{"name":"张三","age":25,"skills":["Python","文档处理"],'
            '"address":{"city":"杭州","zip":"310000"},"vip":true,"score":98.5}')
        self._format(2)

    def _format(self, indent: int, sort_keys: bool = False):
        try:
            data, _ = self._parse()
            out = json.dumps(data, ensure_ascii=self.ensure_ascii.isChecked(),
                             indent=indent, sort_keys=sort_keys or self.sort_keys.isChecked())
            self.output.setPlainText(out)
            self.err.setText(f"✓ 格式化成功（{len(out):,} 字符）")
        except ValueError as e:
            self._show_err(e)

    def _minify(self):
        try:
            data, _ = self._parse()
            out = json.dumps(data, ensure_ascii=self.ensure_ascii.isChecked(),
                             separators=(",", ":"))
            self.output.setPlainText(out)
            self.err.setText(f"✓ 压缩成功（{len(out):,} 字符）")
        except ValueError as e:
            self._show_err(e)

    def _validate(self):
        try:
            data, _ = self._parse()
            depth = self._depth(data)
            self.output.setPlainText(self.input.toPlainText())
            self.err.setText("✓ JSON 合法，未发现问题")
            self.stats.setText(f"顶层类型：{type(data).__name__} · 最大嵌套深度：{depth}")
        except ValueError as e:
            self._show_err(e)

    def _depth(self, d) -> int:
        if isinstance(d, dict):
            return 1 + max((self._depth(v) for v in d.values()), default=0)
        if isinstance(d, list):
            return 1 + max((self._depth(v) for v in d), default=0)
        return 0

    def _show_err(self, e: ValueError):
        self.err.setText(f"✗ {e}")
        self.toast("JSON 解析失败，请检查语法", "error")

    def _live_stats(self):
        text = self.input.toPlainText()
        self.stats.setText(f"输入 {len(text):,} 字符 · {text.count(chr(10)) + 1} 行")
