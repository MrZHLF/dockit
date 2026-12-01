# -*- coding: utf-8 -*-
"""倒计时 / 秒表：毫秒级精度（QElapsedTimer 计时 + 60fps 刷新），圆环进度大屏显示"""
from PySide6.QtCore import QRectF, Qt, QTimer, QElapsedTimer
from PySide6.QtGui import QColor, QFont, QPen, QLinearGradient, QBrush, QPainter
from PySide6.QtWidgets import (QApplication, QHBoxLayout, QLabel, QListWidget,
                               QListWidgetItem, QPushButton, QSpinBox, QTabWidget,
                               QVBoxLayout, QWidget)

from app.ui.theme import ThemeManager
from app.ui.widgets import Card, PageTemplate, ghost_btn, primary_btn

MONO_BIG = "Cascadia Mono"


def fmt_ms(ms: int, with_hours: bool = True) -> str:
    ms = max(0, int(ms))
    h, rem = divmod(ms, 3600_000)
    m, rem = divmod(rem, 60_000)
    s, milli = divmod(rem, 1000)
    if with_hours or h > 0:
        return f"{h:02d}:{m:02d}:{s:02d}.{milli:03d}"
    return f"{m:02d}:{s:02d}.{milli:03d}"


class RingDisplay(QWidget):
    """圆环进度 + 中央毫秒大字（主文本/副文本），高大上计时显示"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(330)
        self._frac = 0.0
        self._main = "00:00.000"
        self._sub = ""
        self._alert = False

    def set_display(self, frac: float, main: str, sub: str = "", alert: bool = False):
        self._frac = max(0.0, min(1.0, frac))
        self._main = main
        self._sub = sub
        self._alert = alert
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = ThemeManager.instance().pal
        w, h = self.width(), self.height()
        side = min(w, h) - 24
        rect = QRectF((w - side) / 2, (h - side) / 2, side, side)
        pen_w = max(10, int(side * 0.048))
        # 背景环
        p.setPen(QPen(QColor(pal["chip_bg"]), pen_w, Qt.SolidLine, Qt.RoundCap))
        p.setBrush(Qt.NoBrush)
        p.drawArc(rect, 0, 360 * 16)
        # 进度环（渐变，从 12 点方向顺时针）
        frac = self._frac
        if frac > 0.001:
            grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
            grad.setColorAt(0.0, QColor(pal["grad_top"]))
            grad.setColorAt(1.0, QColor(pal["accent_press"]))
            p.setPen(QPen(QBrush(grad), pen_w, Qt.SolidLine, Qt.RoundCap))
            p.drawArc(rect, 90 * 16, round(-360 * 16 * frac))
        # 中央主文本：字号按内径自适应，保证不出环
        inner = side - pen_w * 2 - 20
        ring_color = QColor(pal["danger"]) if self._alert else QColor(pal["accent"])
        f = QFont(MONO_BIG)
        f.setBold(True)
        n = max(len(self._main), 5)
        f.setPixelSize(max(18, int(inner / (n * 0.62))))
        p.setFont(f)
        p.setPen(QColor(ring_color))
        p.drawText(rect, Qt.AlignCenter, self._main)
        # 副文本：圆环内下部
        if self._sub:
            f2 = QFont("Microsoft YaHei UI")
            f2.setPixelSize(max(12, int(side * 0.05)))
            p.setFont(f2)
            p.setPen(QColor(pal["text_sub"]))
            sub_rect = QRectF(rect.x(), rect.center().y() + inner * 0.16,
                              rect.width(), inner * 0.22)
            p.drawText(sub_rect, Qt.AlignHCenter | Qt.AlignTop, self._sub)
        p.end()


def _preset_chips(lay, presets, on_click):
    row = QHBoxLayout()
    row.setSpacing(8)
    for sec, label in presets:
        b = ghost_btn(label)
        b.clicked.connect(lambda _=False, s=sec: on_click(s))
        row.addWidget(b)
    row.addStretch(1)
    lay.addLayout(row)


class TimerPage(PageTemplate):
    def __init__(self):
        super().__init__("倒计时 / 秒表", "毫秒级精度计时，圆环进度大屏显示——可当会议/番茄钟计时器，也可精确测耗时",
                         max_width=1400)
        self.tabs = QTabWidget()
        self.body.addWidget(self.tabs, 1)
        self.tabs.addTab(self._tab_countdown(), "倒计时")
        self.tabs.addTab(self._tab_stopwatch(), "秒表")

        # 计时引擎：QElapsedTimer 提供毫秒精度，QTimer 仅负责刷新
        self._elapsed = QElapsedTimer()
        self._tick = QTimer(self)
        self._tick.setInterval(16)
        self._tick.timeout.connect(self._refresh)
        self._cd_total = 0          # 倒计时总时长 ms
        self._cd_left_cache = 0     # 暂停时缓存
        self._cd_running = False
        self._cd_finished = False
        self._sw_running = False
        self._sw_acc = 0            # 秒表累计 ms
        self._sw_lap_last = 0
        self._sw_lap_count = 0
        self._beep_timer = QTimer(self)
        self._beep_timer.setInterval(600)
        self._beep_count = 0

    # ================================================================ 倒计时
    def _tab_countdown(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(14)

        c1 = Card()
        l1 = c1.layout()
        row = QHBoxLayout()
        for label, lo, hi in (("时", 0, 23), ("分", 0, 59), ("秒", 0, 59), ("毫秒", 0, 999)):
            holder = QWidget()
            col = QVBoxLayout(holder)
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(4)
            s = QSpinBox()
            s.setRange(lo, hi)
            s.setValue({"时": 0, "分": 5, "秒": 0, "毫秒": 0}[label])
            s.setAlignment(Qt.AlignCenter)
            s.setStyleSheet("font-size:16px;font-weight:700;")
            if label == "时":
                self.cd_h = s
            elif label == "分":
                self.cd_m = s
            elif label == "秒":
                self.cd_s = s
            else:
                self.cd_ms = s
            lab = QLabel(label)
            lab.setObjectName("CardDesc")
            lab.setAlignment(Qt.AlignCenter)
            col.addWidget(s)
            col.addWidget(lab)
            row.addWidget(holder)
        row.addSpacing(16)
        self.cd_set_btn = primary_btn("设定时长", "check")
        self.cd_set_btn.clicked.connect(self._cd_set)
        row.addWidget(self.cd_set_btn)
        row.addStretch(1)
        l1.addLayout(row)
        _preset_chips(l1, [(60, "1 分钟"), (180, "3 分钟"), (300, "5 分钟"),
                           (600, "10 分钟"), (1800, "30 分钟"), (3600, "1 小时")],
                       self._cd_preset)
        self.body.addWidget(c1)

        c2 = Card()
        l2 = c2.layout()
        self.ring = RingDisplay()
        self.ring.set_display(0.0, "05:00.000", "尚未开始 · 设定时长后点击开始")
        l2.addWidget(self.ring, 1)
        btns = QHBoxLayout()
        btns.addStretch(1)
        self.cd_start_btn = primary_btn("开始", "play")
        self.cd_start_btn.setFixedSize(150, 46)
        self.cd_start_btn.clicked.connect(self._cd_toggle)
        btns.addWidget(self.cd_start_btn)
        reset = ghost_btn("重置", "refresh")
        reset.setFixedHeight(46)
        reset.clicked.connect(self._cd_reset)
        btns.addWidget(reset)
        btns.addStretch(1)
        l2.addLayout(btns)
        self.body.addWidget(c2, 1)
        return w

    def _cd_preset(self, sec: int):
        self.cd_h.setValue(sec // 3600)
        self.cd_m.setValue(sec % 3600 // 60)
        self.cd_s.setValue(sec % 60)
        self.cd_ms.setValue(0)
        self._cd_set()

    def _cd_target_ms(self) -> int:
        return (self.cd_h.value() * 3600 + self.cd_m.value() * 60 +
                self.cd_s.value()) * 1000 + self.cd_ms.value()

    def _cd_set(self):
        if self._cd_running:
            self.toast("请先重置再设定", "warn")
            return
        self._cd_total = self._cd_target_ms()
        self._cd_left_cache = self._cd_total
        self._cd_finished = False
        if self._cd_total <= 0:
            self.ring.set_display(0.0, "00:00.000", "请设定大于 0 的时长")
            return
        self.ring.set_display(1.0, fmt_ms(self._cd_total),
                              f"已设定 {fmt_ms(self._cd_total, with_hours=False)} · 点击开始")

    def _cd_toggle(self):
        from PySide6.QtWidgets import QApplication
        if self._cd_finished:
            self._cd_reset()
            return
        if self._cd_running:
            # 暂停
            self._cd_left_cache = self._cd_total - self._elapsed.elapsed()
            self._cd_running = False
            self._tick.stop()
            self.cd_start_btn.setText("继续")
            self.ring.set_display(self._cd_left_cache / max(self._cd_total, 1),
                                  fmt_ms(self._cd_left_cache), "已暂停")
            return
        # 开始 / 继续
        if self._cd_left_cache <= 0:
            self.toast("请先设定时长", "warn")
            return
        self._elapsed.restart()
        self._cd_running = True
        self._tick.start()
        self.cd_start_btn.setText("暂停")

    def _cd_reset(self):
        self._cd_running = False
        self._cd_finished = False
        self._tick.stop()
        self._beep_timer.stop()
        self._cd_left_cache = self._cd_total
        self.cd_start_btn.setText("开始")
        if self._cd_total > 0:
            self.ring.set_display(1.0, fmt_ms(self._cd_total), "已重置 · 点击开始")
        else:
            self.ring.set_display(0.0, "00:00.000", "尚未开始 · 设定时长后点击开始")

    def _refresh(self):
        if self._cd_running:
            left = self._cd_total - self._elapsed.elapsed()
            if left <= 0:
                left = 0
                self._cd_running = False
                self._cd_finished = True
                self._tick.stop()
                self.cd_start_btn.setText("完成 · 点击重置")
                self.ring.set_display(0.0, "00:00.000", "⏰ 时间到！", alert=True)
                self.toast("⏰ 倒计时结束！", "warn")
                QApplication.beep()
                self._beep_count = 0
                self._beep_timer.timeout.connect(self._beep_again)
                self._beep_timer.start()
                return
            self.ring.set_display(left / max(self._cd_total, 1), fmt_ms(left), "倒计时进行中")
        elif self._sw_running:
            total = self._sw_acc + self._elapsed.elapsed()
            self.sw_ring.set_display(1.0, fmt_ms(total), f"计次 {self._sw_lap_count} 次 · 计时中")

    def _beep_again(self):
        QApplication.beep()
        self._beep_count += 1
        if self._beep_count >= 3:
            self._beep_timer.stop()

    # ================================================================ 秒表
    def _tab_stopwatch(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(14)

        c1 = Card()
        l1 = c1.layout()
        self.sw_ring = RingDisplay()
        self.sw_ring.set_display(1.0, "00:00.000", "点击开始计时 · 可计次")
        l1.addWidget(self.sw_ring, 1)
        btns = QHBoxLayout()
        btns.addStretch(1)
        self.sw_start_btn = primary_btn("开始", "play")
        self.sw_start_btn.setFixedSize(150, 46)
        self.sw_start_btn.clicked.connect(self._sw_toggle)
        btns.addWidget(self.sw_start_btn)
        self.sw_lap_btn = ghost_btn("计次", "add")
        self.sw_lap_btn.setFixedHeight(46)
        self.sw_lap_btn.setEnabled(False)
        self.sw_lap_btn.clicked.connect(self._sw_lap)
        btns.addWidget(self.sw_lap_btn)
        sw_reset = ghost_btn("重置", "refresh")
        sw_reset.setFixedHeight(46)
        sw_reset.clicked.connect(self._sw_reset)
        btns.addWidget(sw_reset)
        btns.addStretch(1)
        l1.addLayout(btns)
        self.body.addWidget(c1, 1)

        c2 = Card()
        l2 = c2.layout()
        t = QLabel("计次记录（分段用时 / 累计用时）")
        t.setObjectName("CardTitle")
        l2.addWidget(t)
        self.sw_list = QListWidget()
        self.sw_list.setMinimumHeight(140)
        self.sw_list.setStyleSheet(
            'QListWidget{background:transparent;}'
            'QListWidget::item{padding:5px 8px;font-family:Consolas,monospace;'
            'font-size:13px;border-bottom:1px solid rgba(128,128,128,40);}')
        l2.addWidget(self.sw_list)
        self.body.addWidget(c2)
        return w

    def _sw_toggle(self):
        if self._sw_running:
            self._sw_acc += self._elapsed.elapsed()
            self._sw_running = False
            self._tick.stop()
            self.sw_start_btn.setText("继续")
            self.sw_ring.set_display(1.0, fmt_ms(self._sw_acc), "已暂停")
        else:
            self._elapsed.restart()
            self._sw_running = True
            self._tick.start()
            self.sw_start_btn.setText("暂停")
            self.sw_lap_btn.setEnabled(True)

    def _sw_lap(self):
        total = self._sw_acc + self._elapsed.elapsed()
        lap = total - self._sw_lap_last
        self._sw_lap_last = total
        self._sw_lap_count += 1
        item = QListWidgetItem(
            f"第 {self._sw_lap_count:>2} 次    +{fmt_ms(lap, with_hours=False)}    累计 {fmt_ms(total)}")
        self.sw_list.insertItem(0, item)
        self.sw_list.setCurrentRow(0)

    def _sw_reset(self):
        self._sw_running = False
        self._tick.stop()
        self._sw_acc = 0
        self._sw_lap_last = 0
        self._sw_lap_count = 0
        self.sw_list.clear()
        self.sw_lap_btn.setEnabled(False)
        self.sw_start_btn.setText("开始")
        self.sw_ring.set_display(1.0, "00:00.000", "点击开始计时 · 可计次")
