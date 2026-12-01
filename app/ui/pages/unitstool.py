# -*- coding: utf-8 -*-
"""单位换算：长度 / 重量 / 温度 / 面积 / 体积 / 速度 / 数据大小"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QVBoxLayout, QWidget)

from app.core import units
from app.ui.widgets import (Card, PageTemplate, copy_btn, ghost_btn, sample_btn)


class UnitsPage(PageTemplate):
    def __init__(self):
        super().__init__("单位换算",
                         "长度 · 重量 · 面积 · 体积 · 速度 · 数据 · 压力 · 功率 · 能量 · 时间 · 温度，输入即换算",
                         max_width=1400)
        # 顶部分类选择
        cat_card = Card()
        cl = cat_card.layout()
        cl.setContentsMargins(12, 8, 12, 8)
        cat_row = QHBoxLayout()
        cat_row.setSpacing(6)
        self.cat = QComboBox()
        self.cat.addItems(list(units.UNIT_CATEGORIES.keys()) + ["温度"])
        self.cat.setMinimumHeight(36)
        self.cat.setStyleSheet("font-size:14px;font-weight:600;")
        cat_row.addWidget(QLabel("分类"))
        cat_row.addWidget(self.cat, 1)
        self.swap = ghost_btn("⇄ 交换单位", "swap")
        self.swap.clicked.connect(self._swap)
        cat_row.addWidget(self.swap)
        cat_row.addWidget(sample_btn(self._load_example))
        cl.addLayout(cat_row)
        self.body.addWidget(cat_card)

        # 输入区
        in_card = Card()
        il = in_card.layout()
        il.setContentsMargins(12, 10, 12, 10)
        row2 = QHBoxLayout()
        row2.setSpacing(8)
        self.value = QLineEdit()
        self.value.setPlaceholderText("输入数值，如 100")
        self.value.setFixedHeight(42)
        self.value.setStyleSheet("font-size:16px;")
        row2.addWidget(self.value, 1)
        self.from_unit = QComboBox()
        self.from_unit.setMinimumWidth(150)
        self.from_unit.setMinimumHeight(38)
        row2.addWidget(self.from_unit)
        arrow = QLabel("→")
        arrow.setStyleSheet("font-size:16px;font-weight:700;")
        row2.addWidget(arrow)
        self.to_unit = QComboBox()
        self.to_unit.setMinimumWidth(150)
        self.to_unit.setMinimumHeight(38)
        row2.addWidget(self.to_unit)
        il.addLayout(row2)
        self.result = QLineEdit()
        self.result.setReadOnly(True)
        self.result.setObjectName("BigLabel")
        self.result.setFixedHeight(48)
        il.addWidget(self.result)
        self.body.addWidget(in_card)

        # 全单位结果（网格，每行 2 个，避免长列表）
        res_card = Card()
        rl2 = res_card.layout()
        rt = QLabel("全部单位换算结果")
        rt.setObjectName("CardTitle")
        rl2.addWidget(rt)
        self.grid_holder = QVBoxLayout()
        rl2.addLayout(self.grid_holder)
        self.body.addWidget(res_card)
        self.body.addStretch(1)

        self.cat.currentIndexChanged.connect(self._rebuild_units)
        self.value.textChanged.connect(self._calc)
        self.from_unit.currentIndexChanged.connect(self._calc)
        self.to_unit.currentIndexChanged.connect(self._calc)
        self._rebuild_units()

    def _rebuild_units(self):
        cat = self.cat.currentText()
        unit_names = (units.TEMPERATURE_UNITS if cat == "温度"
                      else [u for u, _f in units.UNIT_CATEGORIES[cat]])
        self.from_unit.blockSignals(True)
        self.to_unit.blockSignals(True)
        self.from_unit.clear()
        self.from_unit.addItems(unit_names)
        self.to_unit.clear()
        self.to_unit.addItems(unit_names)
        self.to_unit.setCurrentIndex(1 if len(unit_names) > 1 else 0)
        self.from_unit.blockSignals(False)
        self.to_unit.blockSignals(False)
        self._calc()

    def _swap(self):
        i, j = self.from_unit.currentIndex(), self.to_unit.currentIndex()
        self.from_unit.setCurrentIndex(j)
        self.to_unit.setCurrentIndex(i)

    def _load_example(self):
        """一键示例：100 米 → 英尺，展示输入即换算"""
        self.cat.setCurrentIndex(0)          # 长度
        self._rebuild_units()
        self.value.setText("100")
        i_from = self.from_unit.findText("米 m")
        i_to = self.to_unit.findText("英尺 ft")
        if i_from >= 0:
            self.from_unit.setCurrentIndex(i_from)
        if i_to >= 0:
            self.to_unit.setCurrentIndex(i_to)

    def _calc(self):
        cat = self.cat.currentText()
        try:
            v = float(self.value.text().replace(",", "").replace("，", ""))
        except ValueError:
            self.result.setText("等待输入…")
            self._fill_grid([], 0)
            return
        fu = self.from_unit.currentText()
        tu = self.to_unit.currentText()
        try:
            r = units.convert(cat, fu, tu, v)
        except (ValueError, ZeroDivisionError):
            self.result.setText("—")
            return
        self.result.setText(f"{units.fmt(r)}  {tu}")
        self.result.setStyleSheet(
            f"font-size:22px;font-weight:800;font-family:Consolas,monospace;"
            f"color:{self._accent()};")
        cat_units = (units.TEMPERATURE_UNITS if cat == "温度"
                     else units.UNIT_CATEGORIES.get(cat, []))
        self._fill_grid(cat_units, v)

    def _accent(self) -> str:
        from app.ui.theme import ThemeManager
        return ThemeManager.instance().pal["accent"]

    def _fill_grid(self, source, value):
        while self.grid_holder.count():
            item = self.grid_holder.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        if not source:
            return
        grid = QGridLayout()
        grid.setSpacing(4)
        for i, item in enumerate(source):
            u = item[0] if isinstance(item, (tuple, list)) else item
            row, col = i // 2, i % 2
            try:
                out_v = units.convert(self.cat.currentText(),
                                      self.from_unit.currentText(), u, value)
                text = f"{u}：{units.fmt(out_v)}"
            except Exception:
                text = f"{u}：—"
            cell = QLabel(text)
            cell.setStyleSheet(
                "background:rgba(46,107,230,0.04);border-radius:6px;"
                "padding:6px 10px;font-size:12px;")
            grid.addWidget(cell, row, col)
        self.grid_holder.addLayout(grid)

