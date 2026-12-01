# -*- coding: utf-8 -*-
"""UUID 与进制转换"""
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout)

from app.core import textutils as tu
from app.ui.widgets import (Card, PageTemplate, copy_btn, primary_btn,
                            sample_btn)


class UuidPage(PageTemplate):
    def __init__(self):
        super().__init__("UUID 与进制", "批量生成 UUID v4、任意进制互转，开发测试常备", max_width=1400)

        # ---------- UUID ----------
        c1 = Card()
        l1 = c1.layout_()
        head = QHBoxLayout()
        t = QLabel("UUID 生成器（v4 随机）")
        t.setObjectName("CardTitle")
        head.addWidget(t)
        head.addStretch(1)
        head.addWidget(sample_btn(self._load_example))
        l1.addLayout(head)
        row = QHBoxLayout()
        row.addWidget(QLabel("数量"))
        self.count = QSpinBox()
        self.count.setRange(1, 100)
        self.count.setValue(5)
        row.addWidget(self.count)
        self.upper = QCheckBox("大写")
        self.nodash = QCheckBox("去连字符")
        self.braces = QCheckBox("花括号")
        row.addWidget(self.upper)
        row.addWidget(self.nodash)
        row.addWidget(self.braces)
        gen = primary_btn("生成", "refresh")
        gen.clicked.connect(self._gen_uuid)
        row.addWidget(gen)
        row.addStretch(1)
        row.addWidget(copy_btn(lambda: self.uuid_out.toPlainText(), self.toast, "复制全部"))
        l1.addLayout(row)
        self.uuid_out = QPlainTextEdit()
        self.uuid_out.setReadOnly(True)
        self.uuid_out.setMinimumHeight(170)
        self.uuid_out.setPlaceholderText("点击“生成”产出 UUID，每行一个")
        l1.addWidget(self.uuid_out, 1)
        self.body.addWidget(c1, 1)

        # ---------- 进制 ----------
        c2 = Card()
        l2 = c2.layout_()
        t2 = QLabel("进制转换（支持大整数）")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        row2 = QHBoxLayout()
        lab2 = QLabel("输入数值")
        lab2.setObjectName("CardDesc")
        row2.addWidget(lab2)
        self.bin_in = QLineEdit()
        self.bin_in.setPlaceholderText("例如：255、0xFF、0b1010、0o377")
        row2.addWidget(self.bin_in, 1)
        self.base_box = QComboBox()
        self.base_box.addItems(["自动识别", "二进制", "八进制", "十进制", "十六进制"])
        row2.addWidget(self.base_box)
        conv = primary_btn("转换", "play")
        conv.clicked.connect(self._conv)
        row2.addWidget(conv)
        l2.addLayout(row2)
        self.bin_err = QLabel("")
        self.bin_err.setObjectName("HintLabel")
        l2.addWidget(self.bin_err)
        self._base_rows: list[tuple[str, QLineEdit]] = []
        for name in ("二进制", "八进制", "十进制", "十六进制"):
            row3 = QHBoxLayout()
            lab3 = QLabel(name)
            lab3.setObjectName("CardDesc")
            lab3.setMinimumWidth(70)
            val = QLineEdit()
            val.setReadOnly(True)
            row3.addWidget(lab3)
            row3.addWidget(val, 1)
            row3.addWidget(copy_btn(lambda v=val: v.text(), self.toast))
            l2.addLayout(row3)
            self._base_rows.append((name, val))
        self.body.addWidget(c2)
        self.body.addStretch(1)
        self.bin_in.returnPressed.connect(self._conv)

    def _load_example(self):
        """UUID 示例：直接生成 5 个（纯本地随机，无网络）"""
        self.count.setValue(5)
        self._gen_uuid()

    def _gen_uuid(self):
        out = tu.gen_uuids(self.count.value(), self.upper.isChecked(),
                           self.nodash.isChecked(), self.braces.isChecked())
        self.uuid_out.setPlainText("\n".join(out))

    def _conv(self):
        base_map = {0: 0, 1: 2, 2: 8, 3: 10, 4: 16}
        base = base_map[self.base_box.currentIndex()]
        try:
            v = tu.convert_base(self.bin_in.text(), base)
        except ValueError as e:
            self.bin_err.setText(f"✗ 无法解析：{e}")
            return
        self.bin_err.setText("")
        for (name, val), (n2, text) in zip(self._base_rows, tu.int_to_bases(v)):
            val.setText(text)
