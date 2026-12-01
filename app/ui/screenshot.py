# -*- coding: utf-8 -*-
"""截图工具：全屏遮罩框选截图，支持复制/保存/取消，配合全局热键 Ctrl+Alt+A 使用"""
import os

from PySide6.QtCore import QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QPainter, QPen
from PySide6.QtWidgets import (QApplication, QFileDialog, QHBoxLayout, QLabel,
                               QPushButton, QVBoxLayout, QWidget)

from app.core.config import Config

MIN_SIZE = 8


class ShotToolbar(QWidget):
    """选区右下角的悬浮操作条"""
    action = Signal(str)   # copy / save / cancel

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("ShotBar")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(6)
        self.size_lab = QLabel("")
        self.size_lab.setStyleSheet("color:#DDE3EC;font-size:12px;font-weight:600;padding-right:2px;")
        lay.addWidget(self.size_lab)
        for text, act in (("复制", "copy"), ("📌 贴图", "pin"), ("保存", "save"), ("取消", "cancel")):
            b = QPushButton(text)
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(26)
            b.setStyleSheet(
                "QPushButton{background:#3A81F6;color:white;border:none;border-radius:6px;"
                "padding:0 14px;font-weight:600;}"
                "QPushButton:hover{background:#2E6BE6;}"
                + ("QPushButton{background:rgba(255,255,255,28);color:#E8ECF3;}"
                   if act == "cancel" else ""))
            b.clicked.connect(lambda _=False, a=act: self.action.emit(a))
            lay.addWidget(b)
        self.setStyleSheet(
            "#ShotBar{background:rgba(22,26,34,235);border-radius:10px;border:1px solid rgba(255,255,255,26);}")


class ScreenShotOverlay(QWidget):
    """覆盖目标屏幕：以抓取的屏幕截图为背景（视觉上"冻结"桌面），拖拽框选"""
    finished = Signal(str)   # 完成信息（空字符串表示取消）

    def __init__(self, screen):
        super().__init__(None)
        self._screen = screen
        self._geo = screen.geometry()
        self._shot = screen.grabWindow(0)
        self._dpr = self._shot.devicePixelRatio() or 1.0
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool)
        # 遮罩本身是临时全屏窗口：主窗口隐藏期间若它作为“最后一个窗口”被关闭，
        # 会触发 quitOnLastWindowClosed 直接退出应用，必须显式排除
        self.setAttribute(Qt.WA_QuitOnClose, False)
        self.setGeometry(self._geo)
        self._origin = None
        self._end = None
        self._rect: QRect | None = None
        self._bar: ShotToolbar | None = None
        self.setCursor(Qt.CrossCursor)
        self.setMouseTracking(True)

    # ---------- 几何 ----------
    def _current_rect(self) -> QRect | None:
        if self._origin is None or self._end is None:
            return None
        return QRect(self._origin, self._end).normalized()

    def _move_bar(self):
        if not self._bar or not self._rect:
            return
        bar = self._bar
        bar.adjustSize()
        x = self._rect.right() - bar.width()
        y = self._rect.bottom() + 8
        if y + bar.height() > self._geo.height() - 4:
            y = self._rect.bottom() - bar.height() - 8
        x = max(4, min(x, self._geo.width() - bar.width() - 4))
        bar.move(x, max(4, y))

    # ---------- 绘制 ----------
    def paintEvent(self, ev):
        p = QPainter(self)
        p.drawPixmap(0, 0, self._shot)
        # 半透明遮罩：整屏压暗，选区内露出
        p.setBrush(QColor(10, 14, 22, 90))
        p.setPen(Qt.NoPen)
        full = self.rect()
        if self._rect and self._rect.isValid():
            for r in (QRect(full.left(), full.top(), full.width(), self._rect.top() - full.top()),
                      QRect(full.left(), self._rect.top(), self._rect.left() - full.left(), self._rect.height()),
                      QRect(self._rect.right() + 1, self._rect.top(),
                            full.right() - self._rect.right(), self._rect.height()),
                      QRect(full.left(), self._rect.bottom() + 1, full.width(),
                            full.bottom() - self._rect.bottom())):
                if r.width() > 0 and r.height() > 0:
                    p.drawRect(r)
            pen = QPen(QColor("#3A81F6"), 2)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRect(self._rect)
            # 四角短标
            p.setPen(QPen(QColor("#FFFFFF"), 2))
            corner = 14
            for cx, cy, dx, dy in ((self._rect.left(), self._rect.top(), 1, 1),
                                   (self._rect.right(), self._rect.top(), -1, 1),
                                   (self._rect.left(), self._rect.bottom(), 1, -1),
                                   (self._rect.right(), self._rect.bottom(), -1, -1)):
                p.drawLine(cx, cy, cx + dx * corner, cy)
                p.drawLine(cx, cy, cx, cy + dy * corner)
        else:
            p.drawRect(full)
        # 尺寸提示
        if self._rect and self._rect.isValid() and not self._bar:
            p.setPen(QPen(Qt.NoPen))
            label = f"{self._rect.width()} × {self._rect.height()}"
            p.setBrush(QColor(22, 26, 34, 220))
            tw = 92
            ty = self._rect.top() - 28 if self._rect.top() > 30 else self._rect.bottom() + 8
            p.drawRoundedRect(self._rect.left(), ty, tw, 22, 6, 6)
            p.setPen(QColor("white"))
            f = p.font()
            f.setPixelSize(12)
            p.setFont(f)
            p.drawText(QRect(self._rect.left(), ty, tw, 22), Qt.AlignCenter, label)
        p.end()

    # ---------- 交互 ----------
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._hide_bar()
            self._origin = e.pos()
            self._end = e.pos()
            self._rect = None
            self.update()

    def mouseMoveEvent(self, e):
        if self._origin is not None:
            self._end = e.pos()
            self._rect = self._current_rect()
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() != Qt.LeftButton or self._origin is None:
            return
        rect = self._current_rect()
        self._origin = None
        if rect is None or rect.width() < MIN_SIZE or rect.height() < MIN_SIZE:
            self._rect = None
            self.update()
            return
        self._rect = rect
        if Config.get_bool("shot/copy_direct", False):
            self._on_action("copy")
            return
        self._show_bar()
        self.update()

    def _show_bar(self):
        self._bar = ShotToolbar(self)
        self._bar.size_lab.setText(f"{self._rect.width()} × {self._rect.height()}")
        self._bar.action.connect(self._on_action)
        self._bar.show()
        self._move_bar()

    def _hide_bar(self):
        if self._bar:
            self._bar.deleteLater()
            self._bar = None

    def _on_action(self, act: str):
        if act == "cancel":
            self._close("")
            return
        if not self._rect:
            return
        dpr = self._dpr
        device_rect = QRect(round(self._rect.x() * dpr), round(self._rect.y() * dpr),
                            round(self._rect.width() * dpr), round(self._rect.height() * dpr))
        crop = self._shot.copy(device_rect)
        crop.setDevicePixelRatio(dpr)
        if act == "copy":
            QApplication.clipboard().setPixmap(crop)
            self._close("截图已复制到剪贴板")
        elif act == "pin":
            from app.ui.screenshot import pin_screenshot
            pin_screenshot(crop)
            self._close("截图已贴到屏幕上（双击关闭）")
        else:
            d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Pictures"))
            import datetime as dt
            default = os.path.join(d, "截图_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S") + ".png")
            path, _ = QFileDialog.getSaveFileName(self, "保存截图", default, "PNG 图片 (*.png)")
            if not path:
                return  # 继续选区
            try:
                crop.save(path, "PNG")
                Config.set("output/last_dir", os.path.dirname(path))
                Config.bump("stat/converted", 1)
                self._close("已保存：" + os.path.basename(path))
            except Exception as ex:
                self._close(f"保存失败：{ex}")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self._close("")
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter) and self._rect:
            self._on_action("copy")

    def _close(self, msg: str):
        self.hide()
        self.deleteLater()
        self.finished.emit(msg)


def start_screenshot(on_done, hide_widget=None) -> None:
    """入口：隐藏主窗口（可选）→ 抓取光标所在屏幕 → 显示遮罩。on_done(str) 收到结果。"""
    app = QApplication.instance()
    if getattr(app, "_dockit_overlay", None) is not None:
        return
    if hide_widget is not None and hide_widget.isVisible():
        hide_widget.hide()

    def _open():
        screen = app.screenAt(QCursor.pos()) or app.primaryScreen()
        overlay = ScreenShotOverlay(screen)
        app._dockit_overlay = overlay

        def _done(msg: str):
            app._dockit_overlay = None
            # 补上截图结束后恢复调用方窗口（此前为 pass 死代码，主窗口会一直隐藏）
            if hide_widget is not None and hide_widget.property("_was_visible"):
                hide_widget.show()
                hide_widget.raise_()
                hide_widget.activateWindow()
            on_done(msg)

        overlay.finished.connect(_done)
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()

    if hide_widget is not None:
        hide_widget.setProperty("_was_visible", hide_widget.isVisible())
    QTimer.singleShot(200, _open)


class PinWidget(QWidget):
    """截图贴图：无边框置顶小窗口，可拖动移动、滚轮缩放、双击/Esc 关闭、右键菜单"""

    def __init__(self, pixmap, parent=None):
        super().__init__(parent, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setWindowFlags(self.windowFlags() | Qt.Tool)
        self._pixmap = pixmap
        self._scale = 1.0
        self._drag_at = None            # 按下点（窗口坐标内）→ 拖动移动
        self.setWindowTitle("贴图")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self._label = QLabel()
        self._label.setAlignment(Qt.AlignCenter)
        self._label.setStyleSheet("background:#1a1a1a;")
        lay.addWidget(self._label)
        self._update_pixmap()
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip("贴图：拖动移动 · 滚轮缩放 · 双击/Esc 关闭 · 右键菜单")

    def _update_pixmap(self):
        scaled = self._pixmap.scaled(
            int(self._pixmap.width() * self._scale),
            int(self._pixmap.height() * self._scale),
            Qt.KeepAspectRatio, Qt.SmoothTransformation)
        self._label.setPixmap(scaled)
        self.resize(scaled.size() + __import__("PySide6.QtCore", fromlist=["QSize"]).QSize(4, 4))

    def wheelEvent(self, e):
        delta = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self._scale = max(0.1, min(5.0, self._scale * delta))
        self._update_pixmap()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_at = e.position()
            self.setCursor(Qt.ClosedHandCursor)
        elif e.button() == Qt.RightButton:
            self._show_menu()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag_at is not None:
            gp = e.globalPosition().toPoint()
            self.move(gp.x() - self._drag_at.x(), gp.y() - self._drag_at.y())

    def mouseReleaseEvent(self, e):
        self._drag_at = None
        self.setCursor(Qt.OpenHandCursor)
        super().mouseReleaseEvent(e)

    def _show_menu(self):
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        m.addAction("复制贴图", lambda: QApplication.clipboard().setPixmap(self._pixmap))
        m.addAction("保存贴图…", self._save_pin)
        m.addSeparator()
        m.addAction("关闭贴图", self.close)
        m.exec(QCursor.pos())

    def _save_pin(self):
        import datetime as dt
        from PySide6.QtWidgets import QFileDialog
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Pictures"))
        default = os.path.join(d, "贴图_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S") + ".png")
        path, _ = QFileDialog.getSaveFileName(self, "保存贴图", default, "PNG 图片 (*.png)")
        if not path:
            return
        try:
            self._pixmap.save(path, "PNG")
            Config.set("output/last_dir", os.path.dirname(path))
        except Exception:
            pass

    def mouseDoubleClickEvent(self, e):
        self.close()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        super().keyPressEvent(e)


def pin_screenshot(pixmap):
    """把截图贴到屏幕上（置顶浮动窗口）"""
    pin = PinWidget(pixmap)
    pin.move(QCursor.pos() - __import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint(
        pin.width() // 2, pin.height() // 2))
    pin.show()
    return pin
