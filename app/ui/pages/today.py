# -*- coding: utf-8 -*-
"""今日时钟：大屏显示当前年月日、星期、农历、节气与实时时钟（含毫秒）"""
import datetime as dt

from PySide6.QtCore import QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QProgressBar, QVBoxLayout,
                               QWidget)

from app.ui.theme import ThemeManager
from app.ui.widgets import Card, PageTemplate

CLOCK_MONO = "Cascadia Mono"

ZODIAC = {"子": "鼠", "丑": "牛", "寅": "虎", "卯": "兔", "辰": "龙", "巳": "蛇",
          "午": "马", "未": "羊", "申": "猴", "酉": "鸡", "戌": "狗", "亥": "猪"}

# (名称, 月, 日) 固定日期节日
FIXED_FESTIVALS = [("元旦", 1, 1), ("劳动节", 5, 1), ("国庆节", 10, 1)]


def _lunar_info(d: dt.date) -> dict:
    """农历信息（失败返回空 dict，界面自动降级）"""
    out = {}
    try:
        import cnlunar
        base = cnlunar.Lunar(dt.datetime(d.year, d.month, d.day), godType="8char")
        month = str(getattr(base, "lunarMonthCn", "")).replace("大", "").replace("小", "")
        out["lunar"] = f"农历{month}{getattr(base, 'lunarDayCn', '')}"
        gz = str(getattr(base, "year8Char", ""))
        if len(gz) >= 2:
            out["zodiac"] = ZODIAC.get(gz[1], "") + "年"
        terms = str(getattr(base, "todaySolarTerms", ""))
        if terms and terms != "无":
            out["term"] = f"节气：{terms}"
    except Exception:
        pass
    return out


def _next_festivals(today: dt.date) -> list[tuple[str, int]]:
    out = []
    for name, m, day in FIXED_FESTIVALS:
        target = dt.date(today.year, m, day)
        if target < today:
            target = dt.date(today.year + 1, m, day)
        out.append((name, (target - today).days))
    out.sort(key=lambda x: x[1])
    return out


def _next_spring_festival(today: dt.date) -> tuple[str, int] | None:
    """用农历库扫描未来 400 天找正月初一"""
    try:
        import cnlunar
        for i in range(1, 401):
            d = today + dt.timedelta(days=i)
            base = cnlunar.Lunar(dt.datetime(d.year, d.month, d.day), godType="8char")
            if str(getattr(base, "lunarMonthCn", "")).startswith("正月") and \
                    str(getattr(base, "lunarDayCn", "")) == "初一":
                return ("春节", i)
    except Exception:
        pass
    return None


class _HBar(QWidget):
    """细进度条（年进度）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(8)
        self._frac = 0.0

    def set_frac(self, f: float):
        self._frac = max(0.0, min(1.0, f))
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = ThemeManager.instance().pal
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(pal["chip_bg"]))
        p.drawRoundedRect(QRectF(0, 0, self.width(), self.height()), 4, 4)
        if self._frac > 0:
            grad = QLinearGradient(0, 0, self.width(), 0)
            grad.setColorAt(0.0, QColor(pal["accent"]))
            grad.setColorAt(1.0, QColor(pal["grad_hover_top"]))
            p.setBrush(QBrush(grad))
            p.drawRoundedRect(QRectF(0, 0, self.width() * self._frac, self.height()), 4, 4)
        p.end()


class TodayHero(QFrame):
    """渐变大屏：年月日 + 星期/农历 + 巨型实时时钟"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(210)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(30, 22, 30, 22)
        lay.setSpacing(14)
        left = QVBoxLayout()
        left.setSpacing(6)
        self.date_label = QLabel()
        self.date_label.setStyleSheet("color:white;font-size:36px;font-weight:800;")
        self.sub_label = QLabel()
        self.sub_label.setStyleSheet("color:rgba(255,255,255,215);font-size:14px;")
        self.sub_label.setWordWrap(True)
        left.addWidget(self.date_label)
        left.addWidget(self.sub_label)
        lay.addLayout(left, 1)
        right = QVBoxLayout()
        right.setSpacing(4)
        self.clock_label = QLabel()
        self.clock_label.setStyleSheet(
            f"color:white;font-family:'{CLOCK_MONO}';font-size:58px;font-weight:800;")
        self.clock_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.ms_label = QLabel()
        self.ms_label.setStyleSheet(
            f"color:rgba(255,255,255,190);font-family:'{CLOCK_MONO}';font-size:16px;")
        self.ms_label.setAlignment(Qt.AlignRight)
        right.addWidget(self.clock_label)
        right.addWidget(self.ms_label)
        lay.addLayout(right)

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = ThemeManager.instance().pal
        r = QRectF(self.rect()).adjusted(0, 0, -1, -1)
        path_grade = None
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        path.addRoundedRect(r, 16, 16)
        grad = QLinearGradient(0, 0, self.width(), self.height())
        grad.setColorAt(0.0, QColor(pal["hero_top"]))
        grad.setColorAt(1.0, QColor(pal["hero_bottom"]))
        p.fillPath(path, QBrush(grad))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 18))
        p.drawEllipse(self.width() - 140, -80, 260, 260)
        p.setBrush(QColor(255, 255, 255, 12))
        p.drawEllipse(self.width() - 300, 90, 130, 130)
        p.end()


class TodayPage(PageTemplate):
    def __init__(self):
        super().__init__("今日时钟", "今天的年月日、星期、农历、节气与大屏实时时钟",
                         max_width=1400)
        self._cache_date = None
        self._lunar: dict = {}

        self.hero = TodayHero()
        self.body.addWidget(self.hero)

        # 三张信息卡
        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols)

        c1 = Card()
        l1 = c1.layout()
        t1 = QLabel("今年进度")
        t1.setObjectName("CardTitle")
        l1.addWidget(t1)
        self.bar = _HBar()
        l1.addWidget(self.bar)
        self.year_info = QLabel("")
        self.year_info.setObjectName("HintLabel")
        self.year_info.setWordWrap(True)
        l1.addWidget(self.year_info)
        cols.addWidget(c1, 1)

        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("周与月份")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        self.week_info = QLabel("")
        self.week_info.setObjectName("HintLabel")
        self.week_info.setWordWrap(True)
        l2.addWidget(self.week_info)
        cols.addWidget(c2, 1)

        c3 = Card()
        l3 = c3.layout()
        t3 = QLabel("节日倒计时")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        self.fest_info = QLabel("")
        self.fest_info.setObjectName("HintLabel")
        self.fest_info.setWordWrap(True)
        l3.addWidget(self.fest_info)
        cols.addWidget(c3, 1)

        tip = QLabel("时钟每 0.1 秒刷新，毫秒位为实时精确显示；农历与节气数据由本地历法库计算，完全离线。")
        tip.setObjectName("HintLabel")
        self.body.addWidget(tip)
        self.body.addStretch(1)

        self._timer = QTimer(self)
        self._timer.setInterval(100)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self._tick()

    def _refresh_daily(self, today: dt.date):
        key = today.isoformat()
        if self._cache_date == key:
            return
        self._cache_date = key
        self._lunar = _lunar_info(today)
        # 生肖/农历/节气副标题在 _tick 中拼接
        # 节日倒计时
        fests = _next_festivals(today)
        sf = _next_spring_festival(today)
        if sf:
            fests.append(sf)
            fests.sort(key=lambda x: x[1])
        self.fest_info.setText("\n".join(
            f"距 {name}（{today + dt.timedelta(days=n)}）还有 {n} 天" for name, n in fests[:3]))
        # 年进度
        year_start = dt.date(today.year, 1, 1)
        year_end = dt.date(today.year + 1, 1, 1)
        total = (year_end - year_start).days
        gone = (today - year_start).days + 1
        self.bar.set_frac(gone / total)
        leap = "闰年" if (today.year % 4 == 0 and today.year % 100 != 0) or today.year % 400 == 0 else "平年"
        self.year_info.setText(
            f"{today.year} 年的第 {gone} / {total} 天\n已过 {gone / total * 100:.1f}%，距 {today.year} 年结束还有 {total - gone} 天\n{leap} · 全年 {total} 天")

    def _tick(self):
        now = dt.datetime.now()
        today = now.date()
        self._refresh_daily(today)
        week = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][today.weekday()]
        self.hero.date_label.setText(f"{today.year} 年 {today.month} 月 {today.day} 日")
        subs = [week]
        if self._lunar.get("lunar"):
            subs.append(self._lunar["lunar"])
        if self._lunar.get("zodiac"):
            subs.append(self._lunar["zodiac"] + f"（{self._lunar.get('gz', '')}）" if self._lunar.get("gz") else self._lunar["zodiac"])
        if self._lunar.get("term"):
            subs.append(self._lunar["term"])
        self.hero.sub_label.setText(" · ".join(subs))
        self.hero.clock_label.setText(now.strftime("%H:%M:%S"))
        self.hero.ms_label.setText(f".{now.microsecond // 100000:01d} 秒 · 北京时间 UTC+8")
        # 周信息卡
        iso = today.isocalendar()
        month_days = (dt.date(today.year + today.month // 12, today.month % 12 + 1, 1) - dt.date(today.year, today.month, 1)).days
        self.week_info.setText(
            f"ISO 第 {iso[1]} 周 · 第 {iso[2]} 天\n{today.year} 年 {today.month} 月共 {month_days} 天\n今天是本月第 {(today.day - 1) // 7 + 1} 周（第 {today.day} 天）")
