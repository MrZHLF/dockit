# -*- coding: utf-8 -*-
"""截图工具页：立即/延迟截图 + 全局热键说明 + 最近截图预览"""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QVBoxLayout,
                               QWidget)

from app.core.config import Config
from app.ui import screenshot
from app.ui.widgets import Card, PageTemplate, primary_btn


class ShotPage(PageTemplate):
    def __init__(self):
        super().__init__("截图工具", "框选区域截图，一键复制或保存；支持 Ctrl+Alt+A 全局热键，无需打开主窗口", max_width=1400)

        c1 = Card()
        l1 = c1.layout()
        row = QHBoxLayout()
        self.start_btn = primary_btn("开始截图", "camera")
        self.start_btn.setFixedHeight(40)
        self.start_btn.clicked.connect(self._shot_now)
        row.addWidget(self.start_btn)
        row.addSpacing(8)
        lab = QLabel("延迟")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.delay = QComboBox()
        self.delay.addItems(["无延迟", "3 秒（留时间展开菜单）", "5 秒"])
        row.addWidget(self.delay)
        row.addStretch(1)
        l1.addLayout(row)
        hint = QLabel("框选步骤：按下按钮（或全局热键）→ 拖拽选择区域 → 松开鼠标 → 点「复制」或「保存」。"
                      "Esc 取消，双击选区外可重新框选。")
        hint.setObjectName("HintLabel")
        hint.setWordWrap(True)
        l1.addWidget(hint)
        opts = QHBoxLayout()
        self.copy_done = QCheckBox("松开鼠标后直接复制到剪贴板（免点按钮）")
        opts.addWidget(self.copy_done)
        opts.addStretch(1)
        l1.addLayout(opts)
        self.body.addWidget(c1)

        c2 = Card()
        l2 = c2.layout()
        t = QLabel("全局热键")
        t.setObjectName("CardTitle")
        l2.addWidget(t)
        hk = QLabel("Ctrl + Alt + A　——　任何界面下按下即可开始框选截图（与微信截图一致），"
                    "无需切换到本程序窗口。若热键被其他软件占用，请关闭对应软件后重启本程序。")
        hk.setWordWrap(True)
        hk.setObjectName("HintLabel")
        l2.addWidget(hk)
        self.body.addWidget(c2)

        c3 = Card()
        l3 = c3.layout()
        t3 = QLabel("最近一次截图")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        self.preview = QLabel("尚未截图")
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setMinimumHeight(160)
        self.preview.setStyleSheet(
            f"background:{ThemeManager_hex_chip()};border-radius:10px;"
            f"color:{self._dim()};")
        l3.addWidget(self.preview)
        self.body.addWidget(c3)
        self.body.addStretch(1)

        self.copy_done.setChecked(Config.get_bool("shot/copy_direct", False))
        self.copy_done.toggled.connect(lambda v: Config.set("shot/copy_direct", v))

    def _dim(self):
        return ThemeManager_hex_dim()

    def _shot_now(self):
        delay = [0, 3000, 5000][self.delay.currentIndex()]
        from PySide6.QtCore import QTimer
        win = self.window()
        if delay:
            self.toast(f"{delay // 1000} 秒后开始截图…", "info")
        # 复用主窗口的截图入口：内部已处理「隐藏期间关闭 quitOnLastWindowClosed」
        # 与截图结束后恢复主窗口——直接调底层接口会因最后一个窗口关闭而退出整个应用
        if hasattr(win, "start_screenshot"):
            QTimer.singleShot(delay, lambda: win.start_screenshot(self._on_shot))
        else:
            QTimer.singleShot(delay, lambda: screenshot.start_screenshot(self._on_shot, hide_widget=win))

    def _on_shot(self, msg: str):
        win = self.window()
        if hasattr(win, "_shot_done"):
            win._shot_done(msg)
        if msg:
            from PySide6.QtWidgets import QApplication
            pm = QApplication.clipboard().pixmap()
            if not pm.isNull():
                self.preview.setPixmap(pm.scaled(self.preview.width() - 16, self.preview.height() - 16,
                                                 Qt.KeepAspectRatio, Qt.SmoothTransformation))
                self.preview.setStyleSheet(
                    f"background:{ThemeManager_hex_chip()};border-radius:10px;")


def ThemeManager_hex_chip() -> str:
    from app.ui.theme import ThemeManager
    return ThemeManager.instance().pal["chip_bg"]


def ThemeManager_hex_dim() -> str:
    from app.ui.theme import ThemeManager
    return ThemeManager.instance().pal["text_dim"]
