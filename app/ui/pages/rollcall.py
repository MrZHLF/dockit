# -*- coding: utf-8 -*-
"""随机点名 / 抽签：名单随机抽取（课堂点名、活动抽奖）"""
import random

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QCheckBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem,
                               QPlainTextEdit, QSpinBox, QVBoxLayout, QWidget)

from app.ui.theme import ThemeManager
from app.ui.widgets import Card, PageTemplate, copy_btn, ghost_btn, primary_btn


class RollCallPage(PageTemplate):
    def __init__(self):
        super().__init__("随机点名", "课堂点名、活动抽奖：随机抽取名单成员，支持不重复抽取与滚动动画",
                         max_width=1400)
        self._rolling = False
        self._picked: list[str] = []
        self._pool: list[str] = []

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # 左：名单
        c1 = Card()
        l1 = c1.layout()
        t1 = QLabel("名单（每行一个名字）")
        t1.setObjectName("CardTitle")
        l1.addWidget(t1)
        self.names = QPlainTextEdit()
        self.names.setPlaceholderText("张三\n李四\n王五\n……")
        self.names.setPlainText("张三\n李四\n王五\n赵六\n孙七\n周八\n吴九\n郑十")
        self.names.setStyleSheet("font-size:13px;")
        l1.addWidget(self.names, 1)
        opts = QHBoxLayout()
        opts.addWidget(QLabel("一次抽"))
        self.count = QSpinBox()
        self.count.setRange(1, 20)
        self.count.setValue(1)
        opts.addWidget(self.count)
        self.no_repeat = QCheckBox("不重复抽取")
        self.no_repeat.setChecked(True)
        opts.addWidget(self.no_repeat)
        opts.addStretch(1)
        l1.addLayout(opts)
        cols.addWidget(c1, 2)

        # 右：结果
        c2 = Card()
        l2 = c2.layout()
        row = QHBoxLayout()
        go = primary_btn("开始点名", "play")
        go.setFixedSize(140, 44)
        go.clicked.connect(self._toggle)
        row.addWidget(go)
        reset = ghost_btn("重置记录", "refresh")
        reset.clicked.connect(self._reset)
        row.addWidget(reset)
        row.addStretch(1)
        l2.addLayout(row)
        self.display = QLabel("准备就绪")
        self.display.setAlignment(Qt.AlignCenter)
        self.display.setFixedHeight(120)
        f = QFont("Microsoft YaHei UI", 34)
        f.setBold(True)
        self.display.setFont(f)
        self.display.setStyleSheet(
            f"background:{ThemeManager.instance().pal['accent_tint']};color:"
            f"{ThemeManager.instance().pal['accent']};border-radius:12px;")
        l2.addWidget(self.display)
        row2 = QHBoxLayout()
        t2 = QLabel("抽取记录")
        t2.setObjectName("CardTitle")
        row2.addWidget(t2)
        row2.addStretch(1)
        row2.addWidget(copy_btn(self._history_text, self.toast, "复制记录"))
        l2.addLayout(row2)
        self.log = QListWidget()
        self.log.setMinimumHeight(150)
        self.log.setStyleSheet(
            'QListWidget{background:transparent;}'
            'QListWidget::item{padding:4px 6px;font-size:13px;'
            'border-bottom:1px solid rgba(128,128,128,40);}')
        l2.addWidget(self.log)
        cols.addWidget(c2, 3)

        self._timer = QTimer(self)
        self._timer.setInterval(60)
        self._timer.timeout.connect(self._roll_tick)
        self.body.addStretch(1)

    def _name_list(self) -> list[str]:
        return [ln.strip() for ln in self.names.toPlainText().splitlines() if ln.strip()]

    def _toggle(self):
        if self._rolling:
            self._stop()
            return
        pool = [n for n in self._name_list()
                if not self.no_repeat.isChecked() or n not in self._picked]
        need = min(self.count.value(), len(pool)) if self.no_repeat.isChecked() \
            else self.count.value()
        if not pool or need <= 0:
            self.toast("名单为空或已全部抽完（可点重置记录）", "warn")
            return
        self._rolling = True
        self._pool = pool
        self._need = need
        self._roll_tick()
        self._timer.start()

    def _roll_tick(self):
        rng = random.Random()
        shown = "　".join(rng.sample(self._pool, min(1, len(self._pool))))
        self.display.setText(shown)

    def _stop(self):
        self._timer.stop()
        self._rolling = False
        pool = list(self._pool)
        rng = random.Random()
        picked = rng.sample(pool, min(self._need, len(pool)))
        for n in picked:
            self._picked.append(n)
        self.display.setText("　".join(picked))
        for n in picked:
            item = QListWidgetItem(f"🎉 抽中：{n}")
            self.log.insertItem(0, item)
        self.log.setCurrentRow(0)
        self.toast(f"已抽出 {len(picked)} 人", "success")

    def _reset(self):
        self._picked = []
        self.log.clear()
        self.display.setText("准备就绪")
        self.toast("记录已重置", "info")

    def _history_text(self):
        return "\n".join(self.log.item(i).text() for i in range(self.log.count()))
