# -*- coding: utf-8 -*-
"""欢迎页：浅色 SaaS 风格品牌首页（白底 + 品牌蓝 + 软阴影卡片 + 单一 CTA）。

设计原则：新用户 3 秒内明白「这是什么、为什么信、怎么开始」；
公众号与激活码退居次要入口，不干扰首次体验。配色与主程序的品牌蓝一致。
"""
import datetime
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import (QGraphicsDropShadowEffect, QFrame, QGridLayout,
                               QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                               QPushButton, QScrollArea, QVBoxLayout, QWidget)

from app.ui.appicon import brand_pixmap
from app.version import APP_NAME, APP_VERSION

QR_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))))), "assets", "oa_qrcode.jpg")

TECH = "PySide6 (Qt 6) · PyAV (FFmpeg) · RapidOCR (ONNX) · python-docx · PyMuPDF · Pillow · pypinyin · jieba"

# 四个核心卖点（图标 / 标题 / 一句话）
FEATURES = [
    ("⚡", "转换高效", "Word / PDF / Excel / 图片全格式互转，批量一键完成"),
    ("🧰", "场景齐全", "办公 · 图片 · 家长辅导 · 效率 · 开发，55 个工具全覆盖"),
    ("🔒", "隐私安全", "文件全程本地处理，不联网、不上传、不留痕"),
    ("🆓", "免费无套路", "无广告、无订阅、功能不缩水，激活即永久"),
]


class WelcomePage(QWidget):
    """欢迎页：浅色品牌首屏，paintEvent 绘制背景与装饰"""

    def __init__(self, win=None):
        super().__init__()
        self.win = win
        self.setObjectName("WelcomePage")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        content = QWidget()
        content.setStyleSheet("background:transparent;")
        root = QVBoxLayout(content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QScrollArea.NoFrame)
        sc.setStyleSheet("QScrollArea{background:transparent;}"
                         "QScrollArea>QWidget>QWidget{background:transparent;}")
        sc.setWidget(content)
        outer.addWidget(sc)

        body = QVBoxLayout()
        body.setContentsMargins(48, 26, 48, 18)
        body.setSpacing(0)
        root.addLayout(body, 1)

        # ================= 顶栏：品牌 + 版本徽章 + 激活状态 =================
        top = QHBoxLayout()
        brand_row = QHBoxLayout()
        brand_row.setSpacing(12)
        self.logo = QLabel()
        self.logo.setPixmap(brand_pixmap(44))
        self.logo.setFixedSize(44, 44)
        brand_row.addWidget(self.logo)
        brand_name = QLabel(APP_NAME)
        brand_name.setStyleSheet(
            "color:#16305c;font-size:19px;font-weight:800;background:transparent;")
        brand_row.addWidget(brand_name)
        ver = QLabel(f"v{APP_VERSION}")
        ver.setStyleSheet(
            "color:#2E6BE6;font-size:11.5px;font-weight:700;"
            "background:rgba(46,107,230,0.10);border-radius:9px;padding:3px 10px;")
        brand_row.addWidget(ver)
        top.addLayout(brand_row)
        top.addStretch(1)
        self.act_status = QLabel("")
        self.act_status.setStyleSheet(
            "color:#3a8a2f;font-size:12px;font-weight:700;background:transparent;")
        top.addWidget(self.act_status)
        act_link = QPushButton("使用激活码")
        act_link.setCursor(Qt.PointingHandCursor)
        act_link.setStyleSheet(
            "QPushButton{color:#8a94a6;background:transparent;"
            "border:none;font-size:12px;}"
            "QPushButton:hover{color:#2E6BE6;text-decoration:underline;}")
        act_link.setFocusPolicy(Qt.ClickFocus)
        act_link.clicked.connect(self._enter_code)
        top.addWidget(act_link)
        body.addLayout(top)
        body.addSpacing(52)

        # ================= 主张区（居中）=================
        eyebrow = QLabel("免费 · 离线 · 开源")
        eyebrow.setStyleSheet(
            "color:#2E6BE6;font-size:12.5px;font-weight:800;letter-spacing:3px;"
            "background:rgba(46,107,230,0.10);border-radius:10px;padding:6px 16px;")
        eb_holder = QHBoxLayout()
        eb_holder.addStretch(1)
        eb_holder.addWidget(eyebrow)
        eb_holder.addStretch(1)
        body.addLayout(eb_holder)
        body.addSpacing(20)
        slogan = QLabel("文档处理，就该又快又省心")
        slogan.setAlignment(Qt.AlignCenter)
        slogan.setStyleSheet(
            "color:#16305c;font-size:40px;font-weight:900;letter-spacing:1px;"
            "background:transparent;")
        body.addWidget(slogan)
        body.addSpacing(12)
        sub = QLabel("51 个工具覆盖办公、图片、家长辅导与开发场景 —— 全部本地处理，文件永不上传")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet(
            "color:#5a6b80;font-size:15.5px;background:transparent;")
        sub_holder = QHBoxLayout()
        sub_holder.addStretch(1)
        sub_holder.addWidget(sub)
        sub_holder.addStretch(1)
        body.addLayout(sub_holder)
        body.addSpacing(42)

        # ================= 特性卡 4 列（白卡 + 软阴影 + 蓝色图标圆片）=================
        cards_holder = QWidget()
        cards_holder.setMaximumWidth(1180)
        cards_holder.setStyleSheet("background:transparent;")
        cards_row = QHBoxLayout(cards_holder)
        cards_row.setContentsMargins(0, 0, 0, 0)
        cards_row.setSpacing(16)
        for idx, (icon, title, desc) in enumerate(FEATURES):
            cell = QFrame()
            cell.setStyleSheet(
                ".QFrame{background:white;border:1px solid #E3E9F2;border-radius:16px;}")
            cell.setFixedHeight(148)
            cl = QVBoxLayout(cell)
            cl.setContentsMargins(16, 14, 16, 12)
            cl.setSpacing(7)
            ic_chip = QLabel(icon)
            ic_chip.setAlignment(Qt.AlignCenter)
            ic_chip.setFixedSize(42, 42)
            ic_chip.setStyleSheet(
                "QLabel{font-size:22px;background:rgba(46,107,230,0.09);"
                "border-radius:10px;}")
            cl.addWidget(ic_chip)
            tt = QLabel(title)
            tt.setStyleSheet(
                "color:#16305c;font-size:14.5px;font-weight:800;background:transparent;")
            cl.addWidget(tt)
            dd = QLabel(desc)
            dd.setWordWrap(True)
            dd.setStyleSheet(
                "color:#5a6b80;font-size:12px;background:transparent;")
            cl.addWidget(dd)
            sh = QGraphicsDropShadowEffect()
            sh.setBlurRadius(24)
            sh.setOffset(0, 6)
            sh.setColor(QColor(46, 107, 230, 36))
            cell.setGraphicsEffect(sh)
            cards_row.addWidget(cell, 1)
        cards_holder_lay = QHBoxLayout()
        cards_holder_lay.addStretch(1)
        cards_holder_lay.addWidget(cards_holder)
        cards_holder_lay.addStretch(1)
        body.addLayout(cards_holder_lay)
        body.addSpacing(46)

        # ================= CTA 行：大按钮 + 公众号小卡（与卡片同宽居中）=================
        cta_holder_all = QWidget()
        cta_holder_all.setMaximumWidth(1180)
        cta_holder_all.setStyleSheet("background:transparent;")
        cta_row = QHBoxLayout(cta_holder_all)
        cta_row.setContentsMargins(0, 0, 0, 0)
        cta_row.setSpacing(24)
        cta_col = QVBoxLayout()
        cta_col.setSpacing(10)
        enter_btn = QPushButton("开始使用工具箱  →")
        enter_btn.setFixedHeight(56)
        enter_btn.setCursor(Qt.PointingHandCursor)
        enter_btn.setFocusPolicy(Qt.ClickFocus)
        enter_btn.setStyleSheet(
            "QPushButton{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #3d7ef0,stop:1 #2563EB);color:white;border:none;"
            "border-radius:14px;font-size:17px;font-weight:800;letter-spacing:2px;}"
            "QPushButton:hover{background:qlineargradient(x1:0,y1:0,x2:1,y2:0,"
            "stop:0 #4a8bf5,stop:1 #2e6fe8);}"
            "QPushButton:pressed{background:#1f56c8;}")
        enter_btn.clicked.connect(self._enter)
        cta_col.addWidget(enter_btn)
        hint = QLabel("进入后可按 Ctrl+K 随时唤起工具搜索 · 支持拖拽文件到对应工具")
        hint.setStyleSheet(
            "color:#8a94a6;font-size:12px;background:transparent;")
        cta_col.addWidget(hint)
        cta_holder = QWidget()
        cta_holder.setMaximumWidth(660)
        cta_holder.setLayout(cta_col)
        cta_row.addWidget(cta_holder, 1)

        # 公众号小卡（右侧，弱化展示）
        qr_card = QFrame()
        qr_card.setFixedSize(98, 130)
        qr_card.setStyleSheet(
            ".QFrame{background:white;border:1px solid #E3E9F2;border-radius:12px;}")
        ql = QVBoxLayout(qr_card)
        ql.setContentsMargins(8, 8, 8, 8)
        ql.setSpacing(3)
        qr_img = QLabel()
        if os.path.exists(QR_PATH):
            qr_img.setPixmap(QPixmap(QR_PATH).scaled(
                80, 80, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        qr_img.setAlignment(Qt.AlignCenter)
        ql.addWidget(qr_img)
        qr_t = QLabel("教程与支持")
        qr_t.setAlignment(Qt.AlignCenter)
        qr_t.setStyleSheet("color:#8a94a6;font-size:10px;")
        ql.addWidget(qr_t)
        cta_row.addWidget(qr_card)
        cta_row.addStretch(1)
        cta_lay = QHBoxLayout()
        cta_lay.addStretch(1)
        cta_lay.addWidget(cta_holder_all)
        cta_lay.addStretch(1)
        body.addLayout(cta_lay)
        body.addSpacing(16)

        # ================= 底部信息 =================
        body.addStretch(1)
        foot_line = QFrame()
        foot_line.setFixedHeight(1)
        foot_line.setStyleSheet("background:#E3E9F2;")
        body.addWidget(foot_line)
        body.addSpacing(10)
        foot = QHBoxLayout()
        year = datetime.date.today().year
        foot_c = QLabel(f"© {year} DocKit Team · 免费开源 · 全部数据仅存本机")
        foot_c.setStyleSheet(
            "color:#8a94a6;font-size:11px;background:transparent;")
        foot.addWidget(foot_c)
        foot.addStretch(1)
        tech = QLabel(TECH)
        tech.setStyleSheet(
            "color:#b3bccb;font-size:10.5px;background:transparent;")
        foot.addWidget(tech)
        body.addLayout(foot)

        # 激活状态展示（延迟尝试，避免阻塞首帧）
        QTimer.singleShot(50, self._try_activate)

    # ---------------- 渐变背景 ----------------
    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        w, h = self.width(), self.height()
        grad = QLinearGradient(0, 0, 0, h)
        grad.setColorAt(0, QColor("#ffffff"))
        grad.setColorAt(1, QColor("#EDF2F8"))
        p.fillRect(self.rect(), QBrush(grad))
        # 装饰：右上大圆（品牌蓝 8%）+ 左下圆 + 金色点缀 + 细点阵
        p.setBrush(QColor(46, 107, 230, 20))
        p.setPen(Qt.NoPen)
        p.drawEllipse(int(w * 0.68), int(-160), 480, 480)
        p.drawEllipse(int(-150), int(h - 190), 380, 380)
        p.setBrush(QColor(255, 209, 102, 36))
        p.drawEllipse(int(w * 0.84), int(h * 0.62), 120, 120)
        p.setBrush(QColor(46, 107, 230, 26))
        for i in range(7):
            for j in range(4):
                p.drawEllipse(int(w * 0.05 + i * 24), int(h * 0.16 + j * 24), 2, 2)
        p.end()

    # ---------------- 激活 ----------------
    def _try_activate(self):
        """读取激活状态并展示徽章（无激活码时不打扰）"""
        try:
            from app.core import license as lic
            if lic.is_activated():
                self.act_status.setText("✓ 已激活")
                self.act_status.setStyleSheet(
                    "color:#3a8a2f;font-size:12px;font-weight:700;"
                    "background:transparent;")
        except Exception:
            pass

    def _enter_code(self):
        """激活码小入口（弹窗输入，不占首屏）"""
        code, ok = QInputDialog.getText(self.window(), "使用激活码",
                                        "输入激活码（公众号「周郎画字」获取）：")
        if not ok or not code.strip():
            return
        try:
            from app.core import license as lic
            if lic.activate(code.strip()):
                self.act_status.setText("✓ 已激活")
                self.act_status.setStyleSheet(
                    "color:#3a8a2f;font-size:12px;font-weight:700;"
                    "background:transparent;")
                if self.win and hasattr(self.win, "toast"):
                    self.win.toast("激活成功！感谢支持", "success")
            else:
                if self.win and hasattr(self.win, "toast"):
                    self.win.toast("激活码无效，请确认后重试", "warn")
        except Exception as e:
            if self.win and hasattr(self.win, "toast"):
                self.win.toast(f"激活失败：{e}", "error")

    # ---------------- 进入 ----------------
    def _enter(self):
        if self.win:
            self.win.navigate("home")
            if hasattr(self.win, "toast"):
                self.win.toast(f"欢迎使用{APP_NAME}！全部工具免费，祝使用愉快", "success")
