# -*- coding: utf-8 -*-
"""决策转盘：自定义选项 → 大转盘 / 随机抽签。

几何约定（重构版，不再依赖 Qt drawPie 的角度方向语义）：
- 角度 deg 一律表示「从 12 点方向起、顺时针」的屏幕角度：0=正上，90=正右。
- 扇区 i 在盘坐标系覆盖 [i*seg, (i+1)*seg]；盘旋转 angle 后整体加 angle。
- 指针固定在正上方（deg=0）。要让指针落在扇区 idx 的中心，必须满足
  (idx + 0.5) * seg + angle ≡ 0 (mod 360)，即 angle ≡ -(idx+0.5)*seg (mod 360)。
- 几何由 wheel_point() / 多边形显式计算，绘制与结果共用同一套角度定义，
  并由 full_selftest 用像素采样端到端验证（指针下的颜色 == 结果扇区颜色）。
- 文字始终水平绘制，不随盘旋转，任何角度都清晰可读。
"""
import math
import os
import random

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QBrush, QColor, QFont, QKeySequence, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from app.core.config import Config
from app.ui.widgets import Card, PageTemplate, ghost_btn, note_card, primary_btn

PALETTE = ["#E5484D", "#F59E0B", "#10B981", "#3B82F6", "#8B5CF6",
           "#EC4899", "#14B8A6", "#F97316", "#6366F1", "#84CC16",
           "#06B6D4", "#A855F7", "#EF4444", "#22C55E", "#0EA5E9", "#D946EF"]

PRESETS = {
    "今天吃什么": ["麻辣烫", "火锅", "烧烤", "汉堡", "饺子", "面馆", "快餐", "在家做饭"],
    "周末去哪玩": ["公园", "电影院", "商场", "咖啡馆", "在家躺平", "近郊游", "图书馆"],
    "谁来做这事": ["张三", "李四", "王五", "赵六"],
}


def wheel_point(cx: float, cy: float, r: float, deg: float) -> QPointF:
    """极坐标 → 屏幕坐标。deg: 从 12 点顺时针。"""
    rad = math.radians(deg)
    return QPointF(cx + r * math.sin(rad), cy - r * math.cos(rad))


def wheel_geometry(width: int, height: int):
    """给定画布尺寸，返回 (cx, cy, R)。供绘制与测试共用。"""
    cx, cy = width / 2, height / 2 + 4
    R = max(70, min(width, height) / 2 - 30)
    return cx, cy, R


def paint_wheel(p: QPainter, rect: QRectF, options: list, angle: float, pal: dict,
                winner_idx: int = -1) -> None:
    """把转盘绘制到任意 QPainter（QWidget 或 QImage）。

    绘制与 angle 的语义完全由本模块定义，结果计算见 WheelPage._final_angle_for()。
    抽取为独立函数是为了让自测能渲染到 QImage 并采样像素，真正验证
    「指针指向的扇区」与「给出的结果」一致（不再自证公式）。
    """
    w, h = rect.width(), rect.height()
    cx, cy, R = wheel_geometry(w, h)
    p.save()
    p.translate(rect.x(), rect.y())
    p.setRenderHint(QPainter.Antialiasing, True)

    if len(options) < 2:
        p.setPen(QColor(pal["text_dim"]))
        f = QFont()
        f.setPixelSize(14)
        p.setFont(f)
        p.drawText(QRectF(0, 0, w, h), Qt.AlignCenter,
                   "在左侧添加至少 2 个选项\n点击「开始转！」或转盘中心 GO")
        p.restore()
        return

    n = len(options)
    seg = 360.0 / n
    # 外圈装饰环
    p.setBrush(QBrush(QColor(pal["card"])))
    p.setPen(QPen(QColor(pal["border"]), 2))
    p.drawEllipse(QPointF(cx, cy), R + 12, R + 12)

    # 扇区：显式多边形采样，避免 drawPie 的角度方向歧义
    steps = max(8, int(seg / 3))
    for i in range(n):
        color = QColor(PALETTE[i % len(PALETTE)])
        p.setBrush(QBrush(color))
        p.setPen(QPen(QColor("white"), 4 if i == winner_idx else 2))
        a0 = i * seg + angle
        a1 = (i + 1) * seg + angle
        poly = [QPointF(cx, cy)]
        for k in range(steps + 1):
            poly.append(wheel_point(cx, cy, R, a0 + (a1 - a0) * k / steps))
        p.drawPolygon(QPolygonF(poly))

    # 文字：水平绘制，不随盘旋转；字号/宽度按扇区弧长自适应，避免相邻扇区重叠
    text_r = R * 0.62
    arc_gap = 2 * text_r * math.sin(math.radians(seg / 2)) * 1.06
    text_w = max(38, min(R * 0.92, arc_gap))
    fs = max(10, min(18, int(R * 0.14), int(text_w / 4.2)))
    f = QFont()
    f.setPixelSize(fs)
    f.setBold(True)
    p.setFont(f)
    fh = fs * 1.5
    max_chars = max(2, int(text_w / max(1, fs * 0.95)))
    for i, opt in enumerate(options):
        mid = (i + 0.5) * seg + angle
        pos = wheel_point(cx, cy, text_r, mid)
        text = opt[:max_chars] + ("…" if len(opt) > max_chars else "")
        p.setPen(QColor("white"))
        p.drawText(QRectF(pos.x() - text_w / 2, pos.y() - fh / 2, text_w, fh),
                   Qt.AlignCenter, text)

    # 中心 GO（点击区半径 26，像素采样取 R*0.8 不受影响）
    p.setBrush(QBrush(QColor(pal["accent"])))
    p.setPen(QPen(QColor("white"), 3))
    p.drawEllipse(QPointF(cx, cy), 26, 26)
    p.setPen(QColor("white"))
    f2 = QFont()
    f2.setPixelSize(15)
    f2.setBold(True)
    p.setFont(f2)
    p.drawText(QRectF(cx - 26, cy - 26, 52, 52), Qt.AlignCenter, "GO")

    # 指针（正上方，向下）
    p.setBrush(QBrush(QColor("#F59E0B")))
    p.setPen(QPen(QColor("#FFFFFF"), 2))
    ptr = 15
    p.drawPolygon([QPointF(cx - ptr, cy - R - 4), QPointF(cx + ptr, cy - R - 4),
                   QPointF(cx, cy - R + 18)])
    p.restore()


class WheelCanvas(QWidget):
    """转盘画布：委托 paint_wheel 绘制；点击中心 GO 开始。"""

    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.setMinimumHeight(340)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("点击中心 GO 开始")

    def mousePressEvent(self, e):
        cx, cy, _R = wheel_geometry(self.width(), self.height())
        if math.hypot(e.position().x() - cx, e.position().y() - cy) < 26:
            self.page._start()
            return
        super().mousePressEvent(e)

    def paintEvent(self, ev):
        p = QPainter(self)
        winner_idx = (self.page._winner_idx if (not self.page._spinning
                                                and self.page._winner) else -1)
        paint_wheel(p, QRectF(self.rect()), self.page.options, self.page.angle,
                    self.page._pal_colors(), winner_idx)
        p.end()


class WheelPage(PageTemplate):
    def __init__(self):
        super().__init__("决策转盘", "选择困难症救星：自定义选项与标题，大转盘 / 随机抽签帮你做决定",
                         max_width=1400)
        self.options: list = list(Config.get("wheel/options", []) or [])
        if len(self.options) < 2:
            self.options = list(PRESETS["今天吃什么"])
        self.angle = 0.0
        self._spinning = False
        self._winner = None
        self._winner_idx = -1
        self._draw_count = 0

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---------- 左：设置 ----------
        c1 = Card()
        l1 = c1.layout()
        t0 = QLabel("转盘标题")
        t0.setObjectName("CardTitle")
        l1.addWidget(t0)
        self.title_edit = QLineEdit()
        self.title_edit.setPlaceholderText("如：今晚吃什么（显示在转盘上方）")
        self.title_edit.textChanged.connect(self._sync_title)
        l1.addWidget(self.title_edit)

        t1 = QLabel("选项（2~16 个；想让某项更容易中就多加几次）")
        t1.setObjectName("CardTitle")
        l1.addWidget(t1)
        self.opt_list = QListWidget()
        self.opt_list.setMinimumHeight(150)
        l1.addWidget(self.opt_list, 1)
        add_row = QHBoxLayout()
        add_row.setSpacing(6)
        self.opt_edit = QLineEdit()
        self.opt_edit.setPlaceholderText("输入选项，回车添加")
        self.opt_edit.returnPressed.connect(self._add_option)
        add_row.addWidget(self.opt_edit, 1)
        add_btn = primary_btn("添加", "add")
        add_btn.clicked.connect(self._add_option)
        add_row.addWidget(add_btn)
        l1.addLayout(add_row)
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)
        del_btn = ghost_btn("删除所选", "remove")
        del_btn.clicked.connect(self._del_selected)
        btn_row.addWidget(del_btn)
        clear_btn = ghost_btn("清空", "clear")
        clear_btn.clicked.connect(self._clear_options)
        btn_row.addWidget(clear_btn)
        btn_row.addStretch(1)
        l1.addLayout(btn_row)
        preset_row = QHBoxLayout()
        preset_row.addWidget(QLabel("常用模板"))
        self.preset_combo = QComboBox()
        for k in PRESETS:
            self.preset_combo.addItem(k)
        preset_row.addWidget(self.preset_combo, 1)
        use_btn = ghost_btn("套用", "open")
        use_btn.clicked.connect(self._use_preset)
        preset_row.addWidget(use_btn)
        l1.addLayout(preset_row)
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("形式"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["大转盘", "随机抽签"])
        mode_row.addWidget(self.mode_combo, 1)
        l1.addLayout(mode_row)
        self.remove_chk = QCheckBox("抽中后移除该选项（不放回，适合抽人/排顺序）")
        l1.addWidget(self.remove_chk)
        self.spin_btn = primary_btn("开始转！", "play")
        self.spin_btn.setFixedHeight(40)
        l1.addWidget(self.spin_btn)
        note_card(l1, ["点击转盘中心 GO 也可以开始；结果完全随机公平。"])
        cols.addWidget(c1, 5)

        # ---------- 右：标题 + 转盘 + 结果 + 历史 ----------
        c2 = Card()
        l2 = c2.layout()
        self.wheel_title = QLabel("决策转盘")
        self.wheel_title.setAlignment(Qt.AlignCenter)
        self.wheel_title.setStyleSheet("font-size:19px;font-weight:800;padding:2px;")
        l2.addWidget(self.wheel_title)
        self.canvas = WheelCanvas(self)
        l2.addWidget(self.canvas, 1)
        self.result_label = QLabel("")
        self.result_label.setAlignment(Qt.AlignCenter)
        self.result_label.setStyleSheet(
            "font-size:22px;font-weight:800;color:#E5484D;padding:2px;")
        l2.addWidget(self.result_label)
        self.result_sub = QLabel("")
        self.result_sub.setObjectName("HintLabel")
        self.result_sub.setAlignment(Qt.AlignCenter)
        l2.addWidget(self.result_sub)
        hh = QHBoxLayout()
        ht = QLabel("历史")
        ht.setObjectName("CardTitle")
        hh.addWidget(ht)
        hh.addStretch(1)
        proj_btn = ghost_btn("⛶ 投影全屏", "max")
        proj_btn.setToolTip("把转盘投到全屏（课堂大屏/电视）：空格或点 GO 开始，Esc 退出")
        proj_btn.clicked.connect(self._toggle_projector)
        hh.addWidget(proj_btn)
        copy_btn = ghost_btn("复制上次结果", "copy")
        copy_btn.clicked.connect(self._copy_result)
        hh.addWidget(copy_btn)
        clear_h = ghost_btn("清空历史", "clear")
        clear_h.clicked.connect(self._clear_history)
        hh.addWidget(clear_h)
        l2.addLayout(hh)
        self.history_list = QListWidget()
        self.history_list.setMaximumHeight(110)
        l2.addWidget(self.history_list)
        self._right_card = c2
        self._proj: QDialog | None = None
        cols.addWidget(c2, 6)

        # ---------- 信号 ----------
        self.spin_btn.clicked.connect(self._start)
        saved_title = str(Config.get("wheel/title", "") or "")
        if saved_title:
            self.title_edit.setText(saved_title)
        self._sync_title()
        self._reload_list()
        self._persist()

    # ---------------- 基础 ----------------
    def _pal_colors(self):
        from app.ui.theme import ThemeManager
        return ThemeManager.instance().pal

    def _sync_title(self):
        t = self.title_edit.text().strip()
        self.wheel_title.setText(t or "决策转盘")
        Config.set("wheel/title", self.title_edit.text())

    def _persist(self):
        Config.set("wheel/options", self.options)

    def _reload_list(self):
        self.opt_list.clear()
        for i, o in enumerate(self.options):
            it = QListWidgetItem(f"{i + 1}. {o}")
            it.setData(Qt.UserRole, i)
            self.opt_list.addItem(it)
        self.canvas.update()

    def _add_option(self):
        text = self.opt_edit.text().strip()
        if not text:
            self.toast("请输入选项内容", "warn")
            return
        if len(self.options) >= 16:
            self.toast("选项最多 16 个（太多会影响转盘可读性）", "warn")
            return
        self.options.append(text)
        self.opt_edit.clear()
        self._reload_list()
        self._persist()

    def _del_selected(self):
        rows = sorted({it.row() for it in self.opt_list.selectedItems()}, reverse=True)
        if not rows:
            self.toast("请先在列表中选择要删除的选项", "warn")
            return
        for r in rows:
            self.options.pop(r)
        self._reload_list()
        self._persist()

    def _clear_options(self):
        self.options = []
        self._reload_list()
        self._persist()

    def _use_preset(self):
        preset = PRESETS.get(self.preset_combo.currentText(), [])
        self.options = list(preset)
        self.title_edit.setText(self.preset_combo.currentText())
        self._reload_list()
        self._persist()
        self._sync_title()
        self.toast("模板已套用，标题与选项可自由修改", "success")

    # ---------------- 抽取 ----------------
    def _start(self):
        if self._spinning:
            return
        if len(self.options) < 2:
            self.toast("至少需要 2 个选项才能开始", "warn")
            return
        self._spinning = True
        self.spin_btn.setEnabled(False)
        self._winner = random.choice(self.options)
        self._winner_idx = self.options.index(self._winner)
        self._draw_count += 1
        self.result_label.setText("……")
        if self.mode_combo.currentIndex() == 0:
            self._spin_wheel()
        else:
            self._draw_lottery()

    @staticmethod
    def pointer_sector(angle: float, n: int) -> int:
        """给定终止角，返回指针（正上方 0°）实际落在第几个扇区。

        与绘制共用角度约定：扇区 i 覆盖 [i*seg+i_angle, (i+1)*seg+angle]；
        指针命中 i ⇔ ((-angle) mod 360) ∈ [i*seg, (i+1)*seg)。
        """
        seg = 360.0 / n
        return int(((-angle) % 360) // seg) % n

    def _final_angle_for(self, idx: int, n: int) -> float:
        """求使指针落在第 idx 扇区的终止角（带小幅随机抖动，避免每次停在正中）。"""
        seg = 360.0 / n
        jitter = random.uniform(-seg * 0.28, seg * 0.28)
        target_mod = (-(idx + 0.5) * seg + jitter) % 360
        base = self.angle - (self.angle % 360)
        return base + random.choice([4, 5, 6]) * 360 + target_mod

    def _spin_wheel(self):
        n = len(self.options)
        final = self._final_angle_for(self._winner_idx, n)
        fast = os.environ.get("QT_QPA_PLATFORM") == "offscreen"
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(self.angle)
        self._anim.setEndValue(final)
        self._anim.setDuration(120 if fast else 4200)
        from PySide6.QtCore import QEasingCurve
        self._anim.setEasingCurve(QEasingCurve.OutQuint)
        self._anim.valueChanged.connect(self._on_angle)
        self._anim.finished.connect(self._finish)
        self._anim.start()

    def _on_angle(self, v):
        self.angle = float(v)
        self.canvas.update()

    def _draw_lottery(self):
        self._lottery_tick = 0
        self._lottery_idx = 0
        # 跳动步数取模对齐到 winner，确保最后一格高亮 === 结果
        n = max(1, len(self.options))
        self._total_ticks = 18 + ((self._winner_idx - 18) % n)
        self._lottery_timer = QTimer(self)
        self._lottery_timer.timeout.connect(self._lottery_step)
        self._fast = os.environ.get("QT_QPA_PLATFORM") == "offscreen"
        self._lottery_timer.start(10 if self._fast else 60)

    def _lottery_step(self):
        self._lottery_tick += 1
        n = len(self.options)
        self._lottery_idx = (self._lottery_idx + 1) % n
        if self._fast and self._lottery_tick >= 5:
            self._lottery_done()
            return
        self.result_label.setText(self.options[self._lottery_idx])
        if self._lottery_tick >= self._total_ticks:
            self._lottery_done()
            return
        self._lottery_timer.setInterval(60 + int(self._lottery_tick * 18))

    def _lottery_done(self):
        self._lottery_timer.stop()
        self._spinning = False
        self.spin_btn.setEnabled(True)
        self._lottery_idx = self._winner_idx
        self.result_label.setText(self._winner)
        self._finish_common()

    def _finish(self):
        self._spinning = False
        self.spin_btn.setEnabled(True)
        self.result_label.setText(self._winner)
        self.canvas.update()
        self._finish_common()

    def _finish_common(self):
        import time as _t
        ts = _t.strftime("%H:%M:%S")
        it = QListWidgetItem(f"第 {self._draw_count} 次 · {ts} · {self._winner}")
        self.history_list.insertItem(0, it)
        while self.history_list.count() > 30:
            self.history_list.takeItem(self.history_list.count() - 1)
        self.toast(f"🎯 结果：{self._winner}", "success")
        from app.ui.widgets import beep_done
        beep_done()
        if self.remove_chk.isChecked() and self._winner in self.options:
            self.options.remove(self._winner)
            self._reload_list()
            self._persist()
            self.result_sub.setText(f"已移除「{self._winner}」，剩余 {len(self.options)} 项")
        else:
            self.result_sub.setText("不满意？再点一次「开始转！」")

    def _copy_result(self):
        from PySide6.QtWidgets import QApplication
        if self._winner:
            QApplication.clipboard().setText(self._winner)
            self.toast("结果已复制", "success")
        else:
            self.toast("还没有结果", "warn")

    def _clear_history(self):
        self.history_list.clear()
        self._draw_count = 0
        self.toast("历史已清空", "info")

    def _reset_visual(self):
        self.canvas.update()

    # ---------------- 投影全屏（课堂大屏） ----------------
    def _toggle_projector(self):
        if self._proj is not None:
            self._proj.close()
            return
        dlg = QDialog(self.window(), Qt.Window | Qt.FramelessWindowHint)
        dlg.setWindowTitle("转盘投影")
        dlg.setStyleSheet("QDialog{background:#101318;}")
        lay = QVBoxLayout(dlg)
        lay.setContentsMargins(28, 18, 28, 20)
        lay.setSpacing(8)
        # 标题 / 转盘 / 结果整体重父级到投影对话框（画布持续读取页面状态，动画无缝继续）
        self.wheel_title.setParent(dlg)
        self.wheel_title.setStyleSheet(
            "font-size:30px;font-weight:800;color:#E7EAF0;padding:2px;")
        lay.addWidget(self.wheel_title)
        self.canvas.setParent(dlg)
        lay.addWidget(self.canvas, 1)
        self.result_label.setParent(dlg)
        self.result_label.setStyleSheet(
            "font-size:42px;font-weight:800;color:#E5484D;padding:2px;")
        lay.addWidget(self.result_label)
        self.result_sub.setParent(dlg)
        self.result_sub.setStyleSheet("font-size:16px;color:#9AA3B2;")
        lay.addWidget(self.result_sub)
        hint = QLabel("点击 GO 或按空格开始 · Esc 退出全屏")
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet("font-size:13px;color:#6E7684;")
        lay.addWidget(hint)
        from PySide6.QtGui import QShortcut
        sc = QShortcut(QKeySequence(Qt.Key_Space), dlg)
        sc.setContext(Qt.WidgetShortcut)
        sc.activated.connect(self._start)
        dlg.finished.connect(self._exit_projector)
        dlg.showFullScreen()
        self._proj = dlg

    def _exit_projector(self):
        """退出投影：控件放回右卡原位，字号还原"""
        if self._proj is None:
            return
        self._proj = None
        c2, l2 = self._right_card, self._right_card.layout()
        self.wheel_title.setParent(c2)
        self.wheel_title.setStyleSheet("font-size:19px;font-weight:800;padding:2px;")
        l2.insertWidget(0, self.wheel_title)
        self.canvas.setParent(c2)
        l2.insertWidget(1, self.canvas, 1)
        self.result_label.setParent(c2)
        self.result_label.setStyleSheet(
            "font-size:22px;font-weight:800;color:#E5484D;padding:2px;")
        l2.insertWidget(2, self.result_label)
        self.result_sub.setParent(c2)
        self.result_sub.setStyleSheet("")
        l2.insertWidget(3, self.result_sub)
