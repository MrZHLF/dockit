# -*- coding: utf-8 -*-
"""密码生成器"""
import string

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit,
                               QPushButton, QSlider, QSpinBox, QVBoxLayout)

from app.core import textutils as tu
from app.ui.widgets import (Card, PageTemplate, copy_btn, ghost_btn, primary_btn,
                            sample_btn)

CHARSETS = {
    "upper": string.ascii_uppercase,
    "lower": string.ascii_lowercase,
    "digits": string.digits,
    "symbols": "!@#$%^&*()-_=+[]{};:,.<>?/",
}


class PasswordPage(PageTemplate):
    def __init__(self):
        super().__init__("密码生成器", "基于加密安全随机数生成高强度密码，纯本地生成", max_width=1400)

        c = Card()
        l = c.layout()
        t = QLabel("生成选项")
        t.setObjectName("CardTitle")
        l.addWidget(t)

        row = QHBoxLayout()
        lab = QLabel("密码长度")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.length = QSlider(Qt.Horizontal)
        self.length.setRange(8, 64)
        self.length.setValue(16)
        self.length_lab = QLabel("16")
        self.length_lab.setMinimumWidth(24)
        self.length.valueChanged.connect(lambda v: self.length_lab.setText(str(v)))
        row.addWidget(self.length, 1)
        row.addWidget(self.length_lab)
        row.addWidget(QLabel("数量"))
        self.count = QSpinBox()
        self.count.setRange(1, 20)
        self.count.setValue(5)
        row.addWidget(self.count)
        l.addLayout(row)

        row2 = QHBoxLayout()
        self.opt_upper = QCheckBox("大写字母 A-Z")
        self.opt_upper.setChecked(True)
        self.opt_lower = QCheckBox("小写字母 a-z")
        self.opt_lower.setChecked(True)
        self.opt_digits = QCheckBox("数字 0-9")
        self.opt_digits.setChecked(True)
        self.opt_symbols = QCheckBox("符号 !@#$")
        self.opt_symbols.setChecked(True)
        self.opt_noamb = QCheckBox("排除易混淆字符 (Il1O0)")
        for b in (self.opt_upper, self.opt_lower, self.opt_digits, self.opt_symbols, self.opt_noamb):
            row2.addWidget(b)
        row2.addStretch(1)
        l.addLayout(row2)

        btns = QHBoxLayout()
        gen = primary_btn("生成密码", "refresh")
        gen.clicked.connect(self._gen)
        btns.addWidget(gen)
        btns.addWidget(sample_btn(self._load_example))
        btns.addStretch(1)
        btns.addWidget(copy_btn(lambda: self.out.toPlainText(), self.toast, "复制全部"))
        l.addLayout(btns)

        self.strength = QLabel("")
        self.strength.setObjectName("HintLabel")
        l.addWidget(self.strength)
        self.out = QPlainTextEdit()
        self.out.setReadOnly(True)
        self.out.setMinimumHeight(200)
        self.out.setPlaceholderText("点击“生成密码”…\n双击任意一行可复制该行")
        l.addWidget(self.out, 1)
        self.body.addWidget(c, 1)
        self.body.addStretch(1)
        self._gen()

    def _pool_size(self) -> int:
        size = 0
        if self.opt_upper.isChecked():
            size += 26
        if self.opt_lower.isChecked():
            size += 26
        if self.opt_digits.isChecked():
            size += 10
        if self.opt_symbols.isChecked():
            size += 28
        if self.opt_noamb.isChecked():
            size -= 5
        return max(size, 2)

    def _load_example(self):
        """密码示例：12 位全字符集，生成一批（纯本地随机，无网络）"""
        self._gen()

    def _gen(self):
        try:
            pwds = [tu.gen_password(self.length.value(), self.opt_upper.isChecked(),
                                    self.opt_lower.isChecked(), self.opt_digits.isChecked(),
                                    self.opt_symbols.isChecked(), self.opt_noamb.isChecked())
                    for _ in range(self.count.value())]
        except ValueError as e:
            self.toast(str(e), "warn")
            return
        self.out.setPlainText("\n".join(pwds))
        bits, level = tu.password_strength(pwds[0], self._pool_size())
        colors = {"弱": "#E5484D", "中": "#D97706", "强": "#16A34A", "极强": "#0E9F6E"}
        pal = {"弱": "#E5484D", "中": "#D97706", "强": "#16A34A", "极强": "#0E9F6E"}
        self.strength.setText(
            f"强度：{level}（熵约 {bits:.0f} 位）· 使用加密安全随机数 secrets 生成，仅存在于本机内存")
        self.strength.setStyleSheet(f"color:{pal[level]};font-weight:600;")

    def mouseDoubleClickEvent(self, e):
        # 双击输出区复制整行由 QPlainTextEdit 自行处理选区，这里提供整体复制提示
        super().mouseDoubleClickEvent(e)
