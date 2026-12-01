# -*- coding: utf-8 -*-
"""汉字转拼音：全拼 / 首字母 / 带声调符号 / 带声调数字，多音字按词组处理（pypinyin）"""
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QRadioButton, QButtonGroup, QVBoxLayout)

from pypinyin import lazy_pinyin, pinyin, Style

from PySide6.QtCore import Qt
MONO = 'font-family:Consolas,monospace;font-size:12.5px;'
from app.ui.theme import ThemeManager
from app.ui.widgets import (Card, PageTemplate, ghost_btn, copy_btn, note_card,
                            primary_btn, sample_btn)


class PinyinPage(PageTemplate):
    def __init__(self):
        super().__init__("汉字转拼音", "全拼 / 首字母 / 带声调，多音字按词组智能处理（pypinyin）",
                         max_width=1400)
        self._style = Style.NORMAL
        self._splitter = False

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        c1 = Card()
        l1 = c1.layout()
        row1 = QHBoxLayout()
        t1 = QLabel("中文原文")
        t1.setObjectName("CardTitle")
        row1.addWidget(t1)
        row1.addStretch(1)
        row1.addWidget(copy_btn(lambda: self.input.toPlainText(), self.toast, "复制原文"))
        row1.addWidget(sample_btn(self._load_example))
        l1.addLayout(row1)
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("输入中文，支持整段文字（自动保留非汉字字符）…")
        l1.addWidget(self.input, 1)
        cols.addWidget(c1, 1)

        c2 = Card()
        l2 = c2.layout()
        row2 = QHBoxLayout()
        t2 = QLabel("拼音结果")
        t2.setObjectName("CardTitle")
        row2.addWidget(t2)
        row2.addStretch(1)
        l2.addLayout(row2)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        l2.addWidget(self.output, 1)
        cols.addWidget(c2, 1)

        # 配置
        c3 = Card()
        l3 = c3.layout()
        row3 = QHBoxLayout()
        row3.addWidget(QLabel("风格"))
        self.style_group = QButtonGroup(self)
        for i, name in enumerate(("全拼", "首字母", "带声调符号", "带声调数字")):
            b = QRadioButton(name)
            self.style_group.addButton(b, i)
            row3.addWidget(b)
            if i == 0:
                b.setChecked(True)
        self.style_group.idClicked.connect(lambda idx: self._convert())
        row3.addWidget(QLabel("分隔"))
        self.sep = QComboBox()
        self.sep.addItems(["空格", "无分隔", "连字符 -"])
        self.sep.currentIndexChanged.connect(lambda _i: self._convert())
        row3.addWidget(self.sep)
        row3.addStretch(1)
        l3.addLayout(row3)

        row4 = QHBoxLayout()
        row4.addWidget(QLabel("变量名"))
        self.var_out = QLineEdit()
        self.var_out.setReadOnly(True)
        self.var_out.setStyleSheet(MONO)
        row4.addWidget(self.var_out, 1)
        row4.addWidget(copy_btn(lambda: self.var_out.text(), self.toast, "复制变量名"))
        b_camel = ghost_btn("大写驼峰")
        b_camel.clicked.connect(self._camel)
        row4.addWidget(b_camel)
        b_snake = ghost_btn("小写下划线")
        b_snake.clicked.connect(self._snake)
        row4.addWidget(b_snake)
        l3.addLayout(row4)
        self.body.addWidget(c3)
        self.body.addStretch(1)
        self.input.textChanged.connect(self._convert)
        self._convert()

    def _load_example(self):
        self.input.setPlainText(
            "床前明月光，疑是地上霜。举头望明月，低头思故乡。")

    def _convert(self):
        text = self.input.toPlainText().strip()
        if not text:
            self.output.setPlainText("")
            self.var_out.setText("")
            return
        idx = self.style_group.checkedId()
        styles = {0: Style.NORMAL, 1: Style.FIRST_LETTER,
                  2: Style.TONE, 3: Style.TONE3}
        style = styles.get(idx, Style.NORMAL)
        sep = {0: " ", 1: "", 2: "-"}[self.sep.currentIndex()]
        if idx == 1:
            parts = lazy_pinyin(text, style=Style.FIRST_LETTER, strict=False)
            out = sep.join(parts)
        else:
            parts = pinyin(text, style=style, strict=False)
            out = sep.join(p[0] if p else "" for p in parts)
        self.output.setPlainText(out)
        # 变量名：全拼小写下划线
        words = lazy_pinyin(text, style=Style.NORMAL, strict=False)
        var = "_".join(w for w in words if w.isalnum())
        self.var_out.setText(var)

    def _camel(self):
        words = [w for w in self.var_out.text().split("_") if w]
        camel = words[0] + "".join(w.capitalize() for w in words[1:]) if words else ""
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(camel)
        self.toast(f"已复制：{camel}", "success")

    def _snake(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.var_out.text())
        self.toast("已复制", "success")
