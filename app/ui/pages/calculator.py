# -*- coding: utf-8 -*-
"""全能计算器：标准 + 科学双键盘、安全表达式引擎、度/弧度、进制实时显示、
历史记录（点击复用）、内存 M+/M-/MR/MC、全键盘快捷输入。"""
import math

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPushButton,
                               QVBoxLayout, QWidget)

from app.core.calc_engine import CalcError, evaluate, fmt
from app.ui.theme import ThemeManager
def _TM(): return ThemeManager.instance()
from app.ui.widgets import Card, PageTemplate, ghost_btn, sample_btn

_MONO = "font-family:Cascadia Mono,Consolas,monospace;"


class CalcButton(QPushButton):
    def __init__(self, text: str, kind: str, parent=None):
        super().__init__(text, parent)
        self.kind = kind          # num / op / fn / eq / clr
        self.setMinimumSize(44, 40)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.NoFocus)   # 键盘事件统一由页面处理

    def refresh_theme(self):
        pal = ThemeManager.instance().pal
        if self.kind == "eq":
            self.setStyleSheet(
                f"QPushButton{{background:{pal['accent']};color:white;border:none;"
                f"border-radius:8px;font-size:15px;font-weight:700;}}"
                f"QPushButton:hover{{background:{pal['accent_hover']};}}")
        elif self.kind == "num":
            self.setStyleSheet(
                f"QPushButton{{background:{pal['card']};color:{pal['text']};border:1px solid "
                f"{pal['border']};border-radius:8px;font-size:15px;}}"
                f"QPushButton:hover{{background:{pal['chip_bg']};}}")
        elif self.kind == "clr":
            self.setStyleSheet(
                f"QPushButton{{background:transparent;color:{pal['danger']};"
                f"border:1px solid {pal['danger']};border-radius:8px;font-size:13px;}}"
                f"QPushButton:hover{{background:{pal['danger']}18;}}")
        else:
            self.setStyleSheet(
                f"QPushButton{{background:{pal['chip_bg']};color:{pal['text']};"
                f"border:none;border-radius:8px;font-size:13px;}}"
                f"QPushButton:hover{{background:{pal['border']};}}")


class CalculatorPage(PageTemplate):
    def __init__(self):
        super().__init__("计算器", "标准 + 科学双模式：函数/阶乘/进制实时显示/历史记录，全键盘操作",
                         max_width=1400)
        self.deg = True
        self.memory = 0.0
        self._just_eval = False
        self._sci_on = False

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---------- 左：显示器 + 键盘 ----------
        left = QVBoxLayout()
        left.setSpacing(10)
        cols.addLayout(left, 7)

        disp = Card()
        dl = disp.layout()
        dl.setContentsMargins(16, 10, 16, 12)
        self.expr_edit = QLineEdit()
        self.expr_edit.setStyleSheet(f"{_MONO}font-size:17px;padding:6px 8px;"
                                     "border:1px solid #E4E8EF;border-radius:8px;")
        self.expr_edit.setPlaceholderText("输入表达式，如：2sin(30)+3^2 · 也支持 50+10%")
        self.expr_edit.returnPressed.connect(self._equals)
        self.expr_edit.textChanged.connect(lambda _t: self._live_update())
        dl.addWidget(self.expr_edit)
        row0 = QHBoxLayout()
        row0.addStretch(1)
        row0.addWidget(sample_btn(self._load_example))
        dl.addLayout(row0)
        res_row = QHBoxLayout()
        self.result_label = QLabel("0")
        self.result_label.setStyleSheet(f"{_MONO}font-size:26px;font-weight:800;")
        self.result_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        res_row.addWidget(self.result_label, 1)
        self.alt_label = QLabel("")
        self.alt_label.setObjectName("HintLabel")
        self.alt_label.setAlignment(Qt.AlignBottom | Qt.AlignRight)
        self.alt_label.setStyleSheet(_MONO)
        res_row.addWidget(self.alt_label)
        dl.addLayout(res_row)
        left.addWidget(disp)

        # 模式/度弧度/进制行
        opt_row = QHBoxLayout()
        opt_row.setSpacing(6)
        self.mode_btn = ghost_btn("科学键盘：关", None)
        self.mode_btn.clicked.connect(self._toggle_mode)
        opt_row.addWidget(self.mode_btn)
        self.deg_btn = ghost_btn("角度制 DEG", None)
        self.deg_btn.setToolTip("三角函数角度/弧度切换")
        self.deg_btn.clicked.connect(self._toggle_deg)
        opt_row.addWidget(self.deg_btn)
        opt_row.addStretch(1)
        opt_row.addWidget(QLabel("进制："))
        self.hex_label = QLabel("")
        self.hex_label.setStyleSheet(_MONO)
        for lab in (self.hex_label,):
            opt_row.addWidget(lab)
        left.addLayout(opt_row)

        kb = Card()
        kbl = kb.layout()
        kbl.setContentsMargins(10, 10, 10, 10)
        self.grid = QGridLayout()
        self.grid.setSpacing(6)
        kbl.addLayout(self.grid)
        self._build_keys()
        left.addWidget(kb, 1)
        cols.addLayout(left, 6)

        # ---------- 右：历史 ----------
        hcard = Card()
        hl = hcard.layout()
        head = QHBoxLayout()
        ht = QLabel("历史记录")
        ht.setObjectName("CardTitle")
        head.addWidget(ht)
        head.addStretch(1)
        copy_btn = ghost_btn("复制结果", "copy")
        copy_btn.clicked.connect(self._copy_result)
        head.addWidget(copy_btn)
        clear_btn = ghost_btn("清空", "clear")
        clear_btn.clicked.connect(self._clear_history)
        head.addWidget(clear_btn)
        hl.addLayout(head)
        self.history_list = QListWidget()
        self.history_list.setUniformItemSizes(True)
        self.history_list.itemClicked.connect(self._use_history)
        hl.addWidget(self.history_list, 1)
        mem_row = QHBoxLayout()
        mem_row.setSpacing(4)
        for text, fn in (("MC", self._mem_clear), ("MR", self._mem_recall),
                         ("M+", self._mem_add), ("M−", self._mem_sub)):
            b = CalcButton(text, "op")
            b.setMaximumWidth(52)
            b.clicked.connect(fn)
            mem_row.addWidget(b)
        self.mem_label = QLabel("M：0")
        self.mem_label.setObjectName("HintLabel")
        mem_row.addStretch(1)
        mem_row.addWidget(self.mem_label)
        hl.addLayout(mem_row)
        note = QLabel("点击历史条目可把结果填回输入框")
        note.setObjectName("HintLabel")
        hl.addWidget(note)
        cols.addWidget(hcard, 3)

        self._bind_keys()
        self._apply_theme()

    # ---------------- 键盘构建 ----------------
    def _build_keys(self):
        while self.grid.count():
            it = self.grid.takeAt(0)
            if it and it.widget():
                it.widget().deleteLater()
            elif it is not None:
                pass
        sci = self._sci_on
        rows: list[list[tuple[str, str]]] = [
            [("C", "clr"), ("(", "op"), (")", "op"), ("⌫", "clr"), ("÷", "op")],
            [("7", "num"), ("8", "num"), ("9", "num"), ("^", "op"), ("×", "op")],
            [("4", "num"), ("5", "num"), ("6", "num"), ("%", "op"), ("−", "op")],
            [("1", "num"), ("2", "num"), ("3", "num"), ("mod", "fn"), ("+", "op")],
            [("0", "num"), (".", "num"), ("π", "op"), ("e", "op"), ("=", "eq")],
        ]
        if sci:
            rows = [
                [("sin", "fn"), ("cos", "fn"), ("tan", "fn"), ("C", "clr"), ("(", "op"),
                 (")", "op"), ("⌫", "clr"), ("÷", "op")],
                [("asin", "fn"), ("acos", "fn"), ("atan", "fn"), ("7", "num"),
                 ("8", "num"), ("9", "num"), ("^", "op"), ("×", "op")],
                [("ln", "fn"), ("log", "fn"), ("log2", "fn"), ("4", "num"),
                 ("5", "num"), ("6", "num"), ("!", "fn"), ("−", "op")],
                [("sqrt", "fn"), ("cbrt", "fn"), ("abs", "fn"), ("1", "num"),
                 ("2", "num"), ("3", "num"), ("mod", "fn"), ("+", "op")],
                [("π", "op"), ("e", "op"), ("exp", "fn"), ("0", "num"), (".", "num"),
                 ("round", "fn"), ("1/x", "fn"), ("=", "eq")],
            ]
        for r, row in enumerate(rows):
            for c, (text, kind) in enumerate(row):
                b = CalcButton(text, kind)
                b.clicked.connect(lambda _=False, t=text: self._press(t))
                self.grid.addWidget(b, r, c)
        for i in range(self.grid.columnCount()):
            self.grid.setColumnStretch(i, 1)

    def _toggle_mode(self):
        self._sci_on = not getattr(self, "_sci_on", False)
        self.mode_btn.setText(f"科学键盘：{'开' if self._sci_on else '关'}")
        self._build_keys()
        self._apply_theme()

    # ---------------- 按键处理 ----------------
    def _press(self, t: str):
        e = self.expr_edit
        cur = e.text()
        if t == "C":
            e.clear()
            self._live_update()
            return
        if t == "⌫":
            e.setText(cur[:-1])
            return
        if t == "1/x" and self.result_label.text():
            e.setText(f"1/({self.result_label.text()})")
            self._live_update()
            return
        if t == "=":
            self._equals()
            return
        if self._just_eval:
            # 刚算完：数字/函数开启新表达式，运算符续算
            if t in ("+", "−", "×", "÷", "^", "mod", "%"):
                e.setText(self.result_label.text() + t)
            else:
                e.setText("" if t in ("sin", "cos", "tan", "ln", "log", "log2",
                                      "sqrt", "cbrt", "abs", "exp", "round",
                                      "asin", "acos", "atan") else t)
            self._just_eval = False
        e.insert(t)
        self._live_update()

    def _load_example(self):
        """计算器示例：科学函数 + 百分比，回车即算"""
        self.expr_edit.setText("2sin(30)+3^2")
        self._equals()

    def _equals(self):
        expr = self.expr_edit.text().strip()
        if not expr:
            return
        try:
            result = evaluate(expr, deg=self.deg)
        except CalcError as e:
            self.result_label.setText(str(e))
            self.result_label.setStyleSheet(
                f"{_MONO}font-size:22px;font-weight:700;color:#E5484D;")
            return
        text = fmt(result)
        self.result_label.setStyleSheet(f"{_MONO}font-size:26px;font-weight:800;")
        self.result_label.setText(text)
        self._push_history(expr, text)
        self._just_eval = True
        self._live_update()

    def _live_update(self):
        """输入时实时求值 + 进制显示"""
        expr = self.expr_edit.text().strip()
        if not expr:
            self.result_label.setText("0")
            self.result_label.setStyleSheet(
                f"{_MONO}font-size:26px;font-weight:800;color:{ThemeManager.instance().pal['text']};")
            self.alt_label.setText("")
            return
        try:
            v = evaluate(expr, deg=self.deg)
            text = fmt(v)
            self.result_label.setText(text)
            self.result_label.setStyleSheet(
                f"{_MONO}font-size:26px;font-weight:800;color:{ThemeManager.instance().pal['text']};")
            self.alt_label.setText(self._bases(v))
        except (CalcError, Exception):
            self.result_label.setText("…")
            self.alt_label.setText("")

    def _bases(self, v: float) -> str:
        iv = int(v)
        if iv != v or abs(iv) > 2 ** 52:
            return ""
        if iv == 0:
            return "HEX 0 · OCT 0 · BIN 0"
        neg = iv < 0
        a = abs(iv)
        s = f"HEX {'-' if neg else ''}{a:X} · OCT {'-' if neg else ''}{a:o} · BIN {'-' if neg else ''}{a:b}"
        return s

    # ---------------- 历史 / 内存 ----------------
    def _push_history(self, expr: str, result: str):
        it = QListWidgetItem(f"{expr} = {result}")
        it.setData(Qt.UserRole, result)
        self.history_list.insertItem(0, it)
        while self.history_list.count() > 100:
            self.history_list.takeItem(self.history_list.count() - 1)

    def _use_history(self, item: QListWidgetItem):
        self.expr_edit.setText(item.data(Qt.UserRole))
        self._just_eval = False
        self._live_update()

    def _clear_history(self):
        self.history_list.clear()

    def _copy_result(self):
        from PySide6.QtWidgets import QApplication
        QApplication.clipboard().setText(self.result_label.text())
        self.toast("结果已复制", "success")

    def _mem_clear(self):
        self.memory = 0.0
        self.mem_label.setText("M：0")

    def _mem_recall(self):
        self.expr_edit.insert(fmt(self.memory))
        self._live_update()

    def _mem_add(self):
        self._mem_op(1)

    def _mem_sub(self):
        self._mem_op(-1)

    def _mem_op(self, sign: int):
        try:
            v = evaluate(self.result_label.text() if self.expr_edit.text().strip() == ""
                         else self.expr_edit.text(), deg=self.deg)
        except CalcError:
            self.toast("当前表达式无效，无法存入内存", "warn")
            return
        self.memory += sign * v
        self.mem_label.setText(f"M：{fmt(self.memory)}")

    def _toggle_deg(self):
        self.deg = not self.deg
        self.deg_btn.setText("角度制 DEG" if self.deg else "弧度制 RAD")
        self._live_update()

    # ---------------- 主题 ----------------
    def _apply_theme(self):
        pal = ThemeManager.instance().pal
        self.result_label.setStyleSheet(
            f"{_MONO}font-size:26px;font-weight:800;color:{pal['text']};")
        for b in self.findChildren(CalcButton):
            b.refresh_theme()

    # ---------------- 键盘快捷 ----------------
    def _bind_keys(self):
        seqs = {
            "0": "0", "1": "1", "2": "2", "3": "3", "4": "4", "5": "5",
            "6": "6", "7": "7", "8": "8", "9": "9", ".": ".",
            "+": "+", "-": "−", "*": "×", "/": "÷", "^": "^",
            "(": "(", ")": ")", "=": "=", "Return": "=", "Enter": "=",
            "Backspace": "⌫", "Esc": "C", "c": "C",
        }
        for key, act in seqs.items():
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda a=act: self._press(a))
