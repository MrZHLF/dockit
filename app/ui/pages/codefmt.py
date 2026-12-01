# -*- coding: utf-8 -*-
"""代码格式化：SQL / XML / HTML / JS / CSS 美化与压缩"""
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
                               QVBoxLayout, QWidget)

from app.core import devtools
from app.ui.theme import ThemeManager
from app.ui.widgets import Card, PageTemplate, copy_btn, ghost_btn, primary_btn

MONO = 'font-family:Consolas,monospace;font-size:12.5px;'
LANGS = ["SQL", "XML", "HTML", "JavaScript", "CSS"]

SAMPLES = {
    "SQL": "select u.id,u.name,count(o.id) as cnt from users u left join orders o on o.user_id=u.id where u.status=1 and u.created_at>='2026-01-01' group by u.id,u.name having count(o.id)>3 order by cnt desc limit 20;",
    "XML": '<?xml version="1.0"?><catalog><book id="1"><title>入门教程</title><price>59.00</price></book><book id="2"><title>进阶指南</title><price>79.00</price></book></catalog>',
    "HTML": "<!DOCTYPE html><html><head><title>示例</title></head><body><h1>标题</h1><p>段落一</p><ul><li>列表项</li></ul></body></html>",
    "JavaScript": "function calc(a,b){const s=a+b;const m=a*b;if(m>100){return s*m}else{return s-m}}const r=calc(3,5);console.log(r);",
    "CSS": "body{margin:0;font-family:sans-serif}.card{padding:16px;border:1px solid #eee;border-radius:8px}.card:hover{background:#f7f9fc}",
}
FORMATTERS = {"SQL": devtools.format_sql, "XML": devtools.format_xml,
              "HTML": devtools.format_html, "JavaScript": devtools.format_js,
              "CSS": devtools.format_css}


class _FmtPane(QWidget):
    """单语言格式化面板：输入 | 输出"""

    def __init__(self, lang: str, toast):
        super().__init__()
        self.lang = lang
        self._toast = toast
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)

        row = QHBoxLayout()
        self.indent = QComboBox()
        self.indent.addItems(["缩进 2", "缩进 4"])
        row.addWidget(self.indent)
        fmt = primary_btn("格式化", "check")
        fmt.clicked.connect(self._format)
        row.addWidget(fmt)
        minify = ghost_btn("压缩" if lang == "SQL" else "整理", "clear")
        if lang != "SQL":
            minify.hide()
        minify.clicked.connect(self._minify)
        row.addWidget(minify)
        sample = ghost_btn("填入示例", "eye")
        sample.clicked.connect(self._sample)
        row.addWidget(sample)
        row.addStretch(1)
        row.addWidget(QLabel("语法错误会以红色提示，不会修改原文"))
        lay.addLayout(row)

        cols = QHBoxLayout()
        cols.setSpacing(14)
        c1 = Card()
        l1 = c1.layout_()
        t1 = QLabel("输入")
        t1.setObjectName("CardTitle")
        l1.addWidget(t1)
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText(f"粘贴 {lang} 代码…")
        self.input.setStyleSheet(MONO)
        l1.addWidget(self.input, 1)
        cols.addWidget(c1, 1)

        c2 = Card()
        l2 = c2.layout_()
        row2 = QHBoxLayout()
        t2 = QLabel("结果")
        t2.setObjectName("CardTitle")
        row2.addWidget(t2)
        row2.addStretch(1)
        row2.addWidget(copy_btn(lambda: self.output.toPlainText(), self._toast, "复制结果"))
        l2.addLayout(row2)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setStyleSheet(MONO)
        l2.addWidget(self.output, 1)
        cols.addWidget(c2, 1)
        lay.addLayout(cols, 1)
        self._sample()

    def _toast_err(self, msg):
        self._toast(msg, "error")

    def _sample(self):
        self.input.setPlainText(SAMPLES[self.lang])
        self._format()

    def _format(self):
        fn = FORMATTERS[self.lang]
        indent = 4 if self.indent.currentIndex() == 1 else 2
        try:
            self.output.setPlainText(fn(self.input.toPlainText(), indent))
            self._toast("格式化完成", "success")
        except devtools.FormatError as e:
            self.output.setPlainText("")
            self._toast(str(e), "error")

    def _minify(self):
        try:
            self.output.setPlainText(devtools.compress_sql(self.input.toPlainText()))
            self._toast("压缩完成", "success")
        except devtools.FormatError as e:
            self._toast(str(e), "error")


class CodeFmtPage(PageTemplate):
    def __init__(self):
        super().__init__("代码格式化", "SQL / XML / HTML / JavaScript / CSS 一键美化与压缩，全部本地处理",
                         max_width=1400)
        from PySide6.QtWidgets import QTabWidget
        tabs = QTabWidget()
        self.body.addWidget(tabs, 1)
        for lang in LANGS:
            tabs.addTab(_FmtPane(lang, lambda msg, tone="info": self.toast(msg, tone)), lang)
