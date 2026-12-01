# -*- coding: utf-8 -*-
"""时间戳工具：时间戳 ⇄ 日期互转 + 时间格式速查（实时时钟）"""
import datetime as dt

from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateTimeEdit, QGridLayout, QHBoxLayout,
                               QLabel, QLineEdit, QPushButton, QTabWidget, QVBoxLayout,
                               QWidget)

from app.core import textutils as tu
from app.ui.widgets import (Card, PageTemplate, copy_btn, ghost_btn, primary_btn,
                            sample_btn)


class TimestampPage(PageTemplate):
    def __init__(self):
        super().__init__("时间戳工具", "Unix 时间戳与日期互转（自动识别秒/毫秒），世界时钟与格式速查", max_width=1400)
        self.tabs = QTabWidget()
        self.body.addWidget(self.tabs, 1)
        self.tabs.addTab(self._tab_convert(), "时间戳 ⇄ 日期")
        self.tabs.addTab(self._tab_formats(), "格式速查")
        self.tabs.addTab(self._tab_zones(), "时区转换")

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._tick()

    # ------------------------------------------------ Tab1
    def _tab_convert(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)

        # 左：当前时间（实时）
        left = Card()
        ll = left.layout_()
        lt = QLabel("当前时间（实时）")
        lt.setObjectName("CardTitle")
        ll.addWidget(lt)
        self.now_label = QLabel()
        self.now_label.setObjectName("BigLabel")
        ll.addWidget(self.now_label)
        self.now_sub = QLabel()
        self.now_sub.setObjectName("HintLabel")
        ll.addWidget(self.now_sub)
        row = QHBoxLayout()
        row.addWidget(QLabel("Unix 秒"))
        self.now_ts = QLineEdit()
        self.now_ts.setReadOnly(True)
        row.addWidget(self.now_ts, 1)
        row.addWidget(copy_btn(lambda: self.now_ts.text(), self.toast))
        ll.addLayout(row)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("毫秒"))
        self.now_ts_ms = QLineEdit()
        self.now_ts_ms.setReadOnly(True)
        row2.addWidget(self.now_ts_ms, 1)
        row2.addWidget(copy_btn(lambda: self.now_ts_ms.text(), self.toast))
        ll.addLayout(row2)
        self.live_box = QCheckBox("实时刷新（每秒）")
        self.live_box.setChecked(True)
        self.live_box.toggled.connect(lambda on: self._timer.start() if on else self._timer.stop())
        ll.addWidget(self.live_box)
        ll.addStretch(1)
        lay.addWidget(left, 1)

        # 中：日期 → 时间戳
        mid = Card()
        ml = mid.layout_()
        mt = QLabel("日期 → 时间戳")
        mt.setObjectName("CardTitle")
        ml.addWidget(mt)
        self.dt_edit = QDateTimeEdit()
        self.dt_edit.setCalendarPopup(True)
        self.dt_edit.setDisplayFormat("yyyy-MM-dd HH:mm:ss")
        self.dt_edit.setDateTime(dt.datetime.now())
        ml.addWidget(self.dt_edit)
        btn_row = QHBoxLayout()
        to_ts = primary_btn("转换", "play")
        to_ts.clicked.connect(self._dt_to_ts)
        btn_row.addWidget(to_ts)
        btn_now = ghost_btn("设为现在", "refresh")
        btn_now.clicked.connect(lambda: self.dt_edit.setDateTime(dt.datetime.now()))
        btn_row.addWidget(btn_now)
        btn_row.addStretch(1)
        ml.addLayout(btn_row)
        self.dt_out = QLineEdit()
        self.dt_out.setReadOnly(True)
        ml.addWidget(self.dt_out)
        ml.addWidget(copy_btn(lambda: self.dt_out.text(), self.toast, "复制秒级时间戳"))
        self.dt_out_ms = QLineEdit()
        self.dt_out_ms.setReadOnly(True)
        ml.addWidget(self.dt_out_ms)
        ml.addWidget(copy_btn(lambda: self.dt_out_ms.text(), self.toast, "复制毫秒级时间戳"))
        ml.addStretch(1)
        lay.addWidget(mid, 1)

        # 右：时间戳 → 日期
        right = Card()
        rl = right.layout_()
        head = QHBoxLayout()
        rt = QLabel("时间戳 → 日期")
        rt.setObjectName("CardTitle")
        head.addWidget(rt)
        head.addStretch(1)
        head.addWidget(sample_btn(self._load_example))
        rl.addLayout(head)
        ts_row = QHBoxLayout()
        self.ts_input = QLineEdit()
        self.ts_input.setPlaceholderText("输入时间戳，自动识别秒/毫秒")
        ts_row.addWidget(self.ts_input, 1)
        go = primary_btn("解析", "play")
        go.setStyleSheet("padding:7px 14px;")
        go.clicked.connect(self._ts_to_dt)
        ts_row.addWidget(go)
        rl.addLayout(ts_row)
        self.ts_error = QLabel("")
        self.ts_error.setObjectName("HintLabel")
        rl.addWidget(self.ts_error)
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        self._ts_results: list[tuple[QLabel, QLineEdit]] = []
        for i, name in enumerate(["本地时间", "UTC 时间", "ISO 8601", "星期", "相对现在"]):
            lab = QLabel(name)
            lab.setObjectName("CardDesc")
            val = QLineEdit()
            val.setReadOnly(True)
            grid.addWidget(lab, i, 0)
            grid.addWidget(val, i, 1)
            grid.addWidget(copy_btn(lambda v=val: v.text(), self.toast), i, 2)
            self._ts_results.append((lab, val))
        rl.addLayout(grid)
        rl.addStretch(1)
        lay.addWidget(right, 1)
        # 三卡头部按钮较多，压缩内边距（16px→8px），1360 宽度不再横向溢出
        for _host in (left, mid, right):
            for _b in _host.findChildren(QPushButton):
                if _b.text().strip() and not _b.styleSheet():
                    _b.setStyleSheet("padding:5px 8px;")
        self.ts_input.returnPressed.connect(self._ts_to_dt)
        return w

    def _tick(self):
        now = dt.datetime.now()
        self.now_label.setText(now.strftime("%Y-%m-%d %H:%M:%S"))
        self.now_sub.setText(tu.weekday_cn(now.date()))
        self.now_ts.setText(str(int(now.timestamp())))
        self.now_ts_ms.setText(str(int(now.timestamp() * 1000)))
        if self.tabs.currentIndex() == 1:
            self._refresh_formats()
        elif self.tabs.currentIndex() == 2:
            self._refresh_zones()

    def _dt_to_ts(self):
        d = self.dt_edit.dateTime().toPython()
        self.dt_out.setText(str(tu.dt_to_ts(d, "s")))
        self.dt_out_ms.setText(str(tu.dt_to_ts(d, "ms")))

    def _load_example(self):
        """时间戳示例：当前时刻（秒级），点「解析」看多种格式输出"""
        import time as _t
        self.ts_input.setText(str(int(_t.time())))
        self._ts_to_dt()

    def _ts_to_dt(self):
        try:
            v, unit = tu.ts_auto(self.ts_input.text())
            d = tu.ts_to_dt(v, unit)
            self.ts_error.setText("")
            vals = [
                d.strftime("%Y-%m-%d %H:%M:%S"),
                d.astimezone(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
                d.isoformat(timespec="seconds"),
                tu.weekday_cn(d.date()),
                tu.relative_desc(d),
            ]
            for (lab, edit), val in zip(self._ts_results, vals):
                edit.setText(val)
        except ValueError as e:
            self.ts_error.setText(str(e))

    # ------------------------------------------------ Tab2
    def _tab_formats(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        head = QHBoxLayout()
        tip = QLabel("以下为当前时刻的各种常用格式，点击右侧按钮复制（实时刷新）")
        tip.setObjectName("CardDesc")
        head.addWidget(tip)
        head.addStretch(1)
        lay.addLayout(head)
        card = Card()
        self.fmt_lay = card.layout_()
        self._fmt_rows: list[tuple[QLabel, QLineEdit]] = []
        lay.addWidget(card)
        lay.addStretch(1)
        self._refresh_formats()
        return w

    def _refresh_formats(self):
        if not hasattr(self, "_fmt_rows"):
            return
        rows = tu.time_formats()
        if not self._fmt_rows:
            for name, _val in rows:
                row = QHBoxLayout()
                lab = QLabel(name)
                lab.setMinimumWidth(150)
                lab.setObjectName("CardDesc")
                val = QLineEdit()
                val.setReadOnly(True)
                row.addWidget(lab)
                row.addWidget(val, 1)
                row.addWidget(copy_btn(lambda v=val: v.text(), self.toast))
                self.fmt_lay.addLayout(row)
                self._fmt_rows.append((lab, val))
        for (lab, val), (_name, text) in zip(self._fmt_rows, rows):
            val.setText(text)

    # ------------------------------------------------ Tab3: 时区转换
    def _tab_zones(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)

        c1 = Card()
        l1 = c1.layout()
        t1 = QLabel("世界时钟（实时）")
        t1.setObjectName("CardTitle")
        l1.addWidget(t1)
        self._zone_rows: list[tuple[str, QLabel]] = []
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        from PySide6.QtGui import QFont
        for i, (label, zone) in enumerate(tu.COMMON_ZONES):
            zlab = QLabel(label)
            zlab.setObjectName("CardDesc")
            vlab = QLabel("--:--:--")
            vlab.setStyleSheet("font-family:Consolas,monospace;font-weight:600;font-size:14px;")
            grid.addWidget(zlab, i % 6, (i // 6) * 2)
            grid.addWidget(vlab, i % 6, (i // 6) * 2 + 1)
            self._zone_rows.append((zone, vlab))
        l1.addLayout(grid)
        lay.addWidget(c1)

        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("时区换算")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        row = QHBoxLayout()
        self.zf = QComboBox()
        self.zt = QComboBox()
        for combo in (self.zf, self.zt):
            combo.addItems([label for label, _z in tu.COMMON_ZONES])
        self.zf.setCurrentIndex(1)
        self.zt.setCurrentIndex(6)
        self.zdt = QDateTimeEdit()
        self.zdt.setCalendarPopup(True)
        self.zdt.setDisplayFormat("yyyy-MM-dd HH:mm")
        self.zdt.setDateTime(dt.datetime.now())
        row.addWidget(self.zdt, 1)
        row.addWidget(QLabel("从"))
        row.addWidget(self.zf)
        row.addWidget(QLabel("到"))
        row.addWidget(self.zt)
        go = primary_btn("换算", "play")
        go.clicked.connect(self._convert_zone)
        row.addWidget(go)
        l2.addLayout(row)
        self.z_result = QLineEdit()
        self.z_result.setReadOnly(True)
        l2.addWidget(self.z_result)
        l2.addWidget(copy_btn(lambda: self.z_result.text(), self.toast, "复制结果"))
        lay.addWidget(c2)
        lay.addStretch(1)
        return w

    def _refresh_zones(self):
        if not hasattr(self, "_zone_rows"):
            return
        for zone, lab in self._zone_rows:
            try:
                lab.setText(tu.zone_now(zone).strftime("%Y-%m-%d %H:%M:%S"))
            except Exception:
                lab.setText("—")

    def _convert_zone(self):
        try:
            src_zone = tu.COMMON_ZONES[self.zf.currentIndex()][1]
            dst_zone = tu.COMMON_ZONES[self.zt.currentIndex()][1]
            d = self.zdt.dateTime().toPython()
            r = tu.convert_zone(d, src_zone, dst_zone)
            src_label = tu.COMMON_ZONES[self.zf.currentIndex()][0]
            dst_label = tu.COMMON_ZONES[self.zt.currentIndex()][0]
            self.z_result.setText(
                f"{src_label} {d.strftime('%Y-%m-%d %H:%M')}  =  {dst_label} {r.strftime('%Y-%m-%d %H:%M')}")
        except Exception as e:
            self.z_result.setText(f"换算失败：{e}")
