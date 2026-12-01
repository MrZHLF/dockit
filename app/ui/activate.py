# -*- coding: utf-8 -*-
"""激活对话框：引导关注公众号「周郎画字」→ 发送关键词 → 粘贴激活码解锁。

样式与主程序主题一致（QSS 由 ThemeManager 统一应用在 QApplication 上）。
"""
import sys
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QVBoxLayout, QWidget)

from app.core import license as lic
from app.ui.theme import ThemeManager
from app.ui.widgets import primary_btn
from app.version import APP_NAME


def _asset(name: str) -> Path:
    """定位 assets 资源：源码运行取项目根，打包后取 _MEIPASS 解包目录。"""
    base = Path(getattr(sys, "_MEIPASS", "")) if getattr(sys, "frozen", False) \
        else Path(__file__).resolve().parents[2]
    return base / "assets" / name


def _tint(hex_color: str) -> str:
    return "#22" + hex_color.lstrip("#").upper()


class ActivateDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"激活 {APP_NAME}")
        self.setModal(True)
        self.setFixedWidth(640)
        pal = ThemeManager.instance().pal
        accent = pal["accent"]

        root = QVBoxLayout(self)
        root.setContentsMargins(30, 26, 30, 24)
        root.setSpacing(14)

        # ---- 标题 ----
        title = QLabel(f"激活 {APP_NAME}")
        title.setObjectName("PageTitle")
        sub = QLabel("全部功能本地运行、完全离线。激活免费且只需一次：关注公众号即可获取激活码。")
        sub.setObjectName("PageSub")
        sub.setWordWrap(True)
        root.addWidget(title)
        root.addWidget(sub)

        # ---- 主体：左三步引导 + 右扫码关注 ----
        body = QHBoxLayout()
        body.setSpacing(20)
        root.addLayout(body)

        steps_col = QVBoxLayout()
        steps_col.setSpacing(12)
        body.addLayout(steps_col, 1)

        steps = [
            (f"微信搜索并关注公众号「{lic.OA_NAME}」", "可扫右侧二维码直达，或手动搜索名称"),
            (f"给公众号发送关键词：{lic.KEYWORD}", "在公众号对话窗口输入这两个字，直接发送"),
            ("复制回复中的激活码，粘贴到下方", "激活码形如 DOCKIT-XXXXX-XXXXX，不区分大小写"),
        ]
        for i, (t, d) in enumerate(steps, 1):
            row = QHBoxLayout()
            row.setSpacing(12)
            chip = QLabel(str(i))
            chip.setFixedSize(28, 28)
            chip.setAlignment(Qt.AlignCenter)
            chip.setStyleSheet(
                f"background:{_tint(accent)};color:{accent};"
                "border-radius:14px;font-weight:800;font-size:14px;")
            row.addWidget(chip, 0, Qt.AlignTop)
            col = QVBoxLayout()
            col.setSpacing(2)
            t_lab = QLabel(t)
            t_lab.setStyleSheet("font-weight:600;font-size:14px;")
            d_lab = QLabel(d)
            d_lab.setObjectName("HintLabel")
            d_lab.setWordWrap(True)
            col.addWidget(t_lab)
            col.addWidget(d_lab)
            row.addLayout(col, 1)
            steps_col.addLayout(row)
        steps_col.addStretch(1)

        # 右侧：公众号二维码卡片（白底衬托二维码）
        qr_col = QVBoxLayout()
        qr_col.setSpacing(6)
        body.addLayout(qr_col, 0)
        qr_pm = QPixmap(str(_asset("oa_qrcode.jpg")))
        qr_card = QLabel()
        if not qr_pm.isNull():
            qr_card.setPixmap(qr_pm.scaled(132, 132, Qt.KeepAspectRatio,
                                           Qt.SmoothTransformation))
            qr_card.setFixedSize(148, 148)
            qr_card.setAlignment(Qt.AlignCenter)
            qr_card.setStyleSheet(
                "background:#FFFFFF;border-radius:10px;")
        else:   # 资源缺失时退化为文字占位，不挡激活
            qr_card.setText("二维码")
            qr_card.setFixedSize(148, 148)
            qr_card.setAlignment(Qt.AlignCenter)
            qr_card.setStyleSheet("background:#FFFFFF;color:#888;border-radius:10px;")
        qr_cap = QLabel("扫码关注公众号")
        qr_cap.setObjectName("HintLabel")
        qr_cap.setAlignment(Qt.AlignCenter)
        qr_col.addWidget(qr_card, 0, Qt.AlignHCenter)
        qr_col.addWidget(qr_cap, 0, Qt.AlignHCenter)

        root.addSpacing(4)

        # ---- 输入 + 按钮 ----
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("粘贴激活码，如 DOCKIT-XXXXX-XXXXX")
        self.edit.setFixedHeight(40)
        self.edit.returnPressed.connect(self._try)
        root.addWidget(self.edit)

        self.error = QLabel("")
        self.error.setStyleSheet("color:#D64545;font-weight:600;")
        self.error.setWordWrap(True)
        self.error.hide()
        root.addWidget(self.error)

        btn_row = QHBoxLayout()
        btn = primary_btn("激活", "check")
        btn.setFixedHeight(42)
        btn.clicked.connect(self._try)
        btn_row.addWidget(btn, 1)
        root.addLayout(btn_row)

        tip = QLabel("激活状态保存在本机，重装系统后重新发一次关键词即可再次激活。")
        tip.setObjectName("HintLabel")
        tip.setWordWrap(True)
        root.addWidget(tip)

    def _try(self):
        code = self.edit.text()
        if lic.activate(code):
            self.error.hide()
            self.accept()
            return
        self.error.setText(
            "激活码不正确。请核对公众号「" + lic.OA_NAME + "」自动回复的内容，"
            "整段复制（含 DOCKIT- 前缀），不要混入多余文字或空格。")
        self.error.show()
