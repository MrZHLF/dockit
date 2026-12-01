# -*- coding: utf-8 -*-
"""日期计算器：日期间隔 / 日期推算 / 星期查询"""
import calendar
import datetime as dt

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (QComboBox, QDateEdit, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSpinBox, QVBoxLayout, QWidget)

from app.core import textutils as tu
from app.ui.widgets import Card, PageTemplate, ghost_btn, primary_btn


def _result_row(label: str) -> tuple[QHBoxLayout, QLineEdit]:
    row = QHBoxLayout()
    lab = QLabel(label)
    lab.setObjectName("CardDesc")
    lab.setMinimumWidth(110)
    val = QLineEdit()
    val.setReadOnly(True)
    row.addWidget(lab)
    row.addWidget(val, 1)
    return row, val


class DateCalcPage(PageTemplate):
    def __init__(self):
        super().__init__("日期计算器", "计算日期间隔、推算 N 天前/后日期、查询星期与年内进度", max_width=1400)

        # ---------- 间隔 ----------
        c1 = Card()
        l1 = c1.layout_()
        t = QLabel("日期间隔")
        t.setObjectName("CardTitle")
        l1.addLayout(self._row_with(l1, t))
        row = QHBoxLayout()
        self.d1 = QDateEdit()
        self.d2 = QDateEdit()
        for d in (self.d1, self.d2):
            d.setCalendarPopup(True)
            d.setDisplayFormat("yyyy-MM-dd")
            d.setDate(QDate.currentDate())
            row.addWidget(d, 1)
        swap = ghost_btn("⇄ 交换", "swap")
        swap.clicked.connect(self._swap)
        row.addWidget(swap)
        l1.addLayout(row)
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        self.diff_labels: dict[str, QLineEdit] = {}
        for i, name in enumerate(["相差天数", "相差周数", "相差（年/月/天）", "工作日（周一~五）", "总小时数"]):
            lab = QLabel(name)
            lab.setObjectName("CardDesc")
            val = QLineEdit()
            val.setReadOnly(True)
            grid.addWidget(lab, i % 3, (i // 3) * 2)
            grid.addWidget(val, i % 3, (i // 3) * 2 + 1)
            self.diff_labels[name] = val
        l1.addLayout(grid)
        self.body.addWidget(c1)

        # ---------- 推算 ----------
        c2 = Card()
        l2 = c2.layout_()
        t2 = QLabel("日期推算")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        row2 = QHBoxLayout()
        self.base = QDateEdit()
        self.base.setCalendarPopup(True)
        self.base.setDisplayFormat("yyyy-MM-dd")
        self.base.setDate(QDate.currentDate())
        row2.addWidget(self.base, 1)
        self.dir_box = QComboBox()
        self.dir_box.addItems(["之后", "之前"])
        row2.addWidget(self.dir_box)
        self.n_spin = QSpinBox()
        self.n_spin.setRange(1, 9999)
        self.n_spin.setValue(30)
        row2.addWidget(self.n_spin)
        self.unit_box = QComboBox()
        self.unit_box.addItems(["天", "周", "月", "年"])
        row2.addWidget(self.unit_box)
        calc = primary_btn("计算", "play")
        calc.clicked.connect(self._add_calc)
        row2.addWidget(calc)
        l2.addLayout(row2)
        quick = QHBoxLayout()
        quick.addWidget(QLabel("快捷："))
        quick_lab = quick.itemAt(0).widget()
        quick_lab.setObjectName("CardDesc")
        for n, unit in ((7, "天"), (30, "天"), (90, "天"), (180, "天"), (365, "天")):
            b = ghost_btn(f"+{n}{unit}")
            b.clicked.connect(lambda _=False, n=n, u=unit: self._quick_add(n, u))
            quick.addWidget(b)
        quick.addStretch(1)
        l2.addLayout(quick)
        r, self.add_result = _result_row("结果日期")
        l2.addLayout(r)
        r2, self.add_weekday = _result_row("星期")
        l2.addLayout(r2)
        self.body.addWidget(c2)

        # ---------- 星期 / 信息查询 ----------
        c3 = Card()
        l3 = c3.layout_()
        t3 = QLabel("日期信息查询")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        row3 = QHBoxLayout()
        self.query_date = QDateEdit()
        self.query_date.setCalendarPopup(True)
        self.query_date.setDisplayFormat("yyyy-MM-dd")
        self.query_date.setDate(QDate.currentDate())
        self.query_date.dateChanged.connect(self._query)
        row3.addWidget(self.query_date, 1)
        l3.addLayout(row3)
        grid3 = QGridLayout()
        grid3.setHorizontalSpacing(18)
        grid3.setVerticalSpacing(8)
        self.query_labels: dict[str, QLineEdit] = {}
        for i, name in enumerate(["星期", "今年第几天", "ISO 周数", "是否闰年", "当月天数", "距今"]):
            lab = QLabel(name)
            lab.setObjectName("CardDesc")
            val = QLineEdit()
            val.setReadOnly(True)
            grid3.addWidget(lab, i % 3, (i // 3) * 2)
            grid3.addWidget(val, i % 3, (i // 3) * 2 + 1)
            self.query_labels[name] = val
        l3.addLayout(grid3)
        self.body.addWidget(c3)
        self.body.addStretch(1)

        self.d1.dateChanged.connect(self._diff)
        self.d2.dateChanged.connect(self._diff)
        self._diff()
        self._query()

    def _row_with(self, lay, w):
        h = QHBoxLayout()
        h.addWidget(w)
        h.addStretch(1)
        return h

    def _swap(self):
        d1, d2 = self.d1.date(), self.d2.date()
        self.d1.setDate(d2)
        self.d2.setDate(d1)

    def _diff(self):
        a = self.d1.date().toPython()
        b = self.d2.date().toPython()
        try:
            r = tu.date_diff(a, b)
            y, m, d = r["ymd"]
            self.diff_labels["相差天数"].setText(f"{r['days']} 天")
            self.diff_labels["相差周数"].setText(f"{r['weeks']:.1f} 周")
            self.diff_labels["相差（年/月/天）"].setText(
                (f"{y} 年 {m} 个月 {d} 天" if y else (f"{m} 个月 {d} 天" if m else f"{d} 天")))
            self.diff_labels["工作日（周一~五）"].setText(f"{r['workdays']} 天")
            self.diff_labels["总小时数"].setText(f"{r['hours']:,} 小时")
        except Exception:
            pass

    def _add_calc(self):
        base = self.base.date().toPython()
        n = self.n_spin.value()
        if self.dir_box.currentIndex() == 1:
            n = -n
        try:
            r = tu.add_period(base, n, self.unit_box.currentText())
        except Exception as e:
            return
        self.add_result.setText(r.strftime("%Y-%m-%d"))
        self.add_weekday.setText(tu.weekday_cn(r))

    def _quick_add(self, n, unit):
        self.n_spin.setValue(n)
        self.unit_box.setCurrentText(unit)
        self.dir_box.setCurrentIndex(0)
        self._add_calc()

    def _query(self):
        d = self.query_date.date().toPython()
        y = d.year
        start = dt.date(y, 1, 1)
        days = (d - start).days + 1
        delta = (d - dt.date.today()).days
        dist = "今天" if delta == 0 else (f"已过 {abs(delta)} 天" if delta < 0 else f"{delta} 天后")
        self.query_labels["星期"].setText(tu.weekday_cn(d))
        self.query_labels["今年第几天"].setText(f"第 {days} 天 / 共 {366 if tu.is_leap(y) else 365} 天")
        self.query_labels["ISO 周数"].setText(f"第 {d.isocalendar()[1]} 周")
        self.query_labels["是否闰年"].setText("是" if tu.is_leap(y) else "否")
        self.query_labels["当月天数"].setText(f"{calendar.monthrange(y, d.month)[1]} 天")
        self.query_labels["距今"].setText(dist)
