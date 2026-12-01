# -*- coding: utf-8 -*-
"""通用 UI 组件库：卡片、拖拽文件列表、状态徽标、Toast、加载条、输出目录选择器"""
import os

from PySide6.QtCore import (QEasingCurve, QPoint, QPropertyAnimation, QRect, QSize, Qt,
                            QTimer, Signal)
from PySide6.QtGui import QColor, QDragEnterEvent, QDropEvent, QPainter, QPixmap
from PySide6.QtWidgets import (QButtonGroup, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QLayout, QLineEdit, QListWidget, QListWidgetItem,
                               QPushButton, QRadioButton, QSizePolicy, QVBoxLayout,
                               QWidget, QWidgetItem)

from app.core import converters
from app.core.config import Config
from app.ui import icons
from app.ui.theme import ThemeManager


# ---------------------------------------------------------------- 基础布局

def hline() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.HLine)
    f.setStyleSheet("QFrame{border:none;border-top:1px solid %s;}"
                    % ThemeManager.instance().pal["border"])
    f.setFixedHeight(1)
    return f


class FlowLayout(QLayout):
    """流式布局：宽度不足时子项自动换行（工具栏按钮多、窗口窄时不被裁切）。

    用法：
        w = QWidget(); fl = FlowLayout(w)
        fl.addWidget(btn)
    """

    def __init__(self, parent=None, hspace: int = 6, vspace: int = 6):
        super().__init__(parent)
        self._items: list = []
        self._hs = hspace
        self._vs = vspace
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._items.append(item)

    # 注意：不要重写 addWidget——QLayout.addWidget 会先 addChildWidget 完成
    # 父窗口挂载，再虚调用 addItem；自行重写会导致子控件无父被 GC，触发段错误

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, i):
        return self._items[i] if 0 <= i < len(self._items) else None

    def takeAt(self, i):
        return self._items.pop(i) if 0 <= i < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientations:
        return Qt.Orientations(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, w: int) -> int:
        return self._do_layout(QRect(0, 0, w, 0), True)

    def setGeometry(self, rect: QRect):
        super().setGeometry(rect)
        self._do_layout(rect, False)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        s = QSize()
        for it in self._items:
            s = s.expandedTo(it.minimumSize())
        m = self.contentsMargins()
        s += QSize(m.left() + m.right(), m.top() + m.bottom())
        return s

    def _do_layout(self, rect: QRect, test_only: bool) -> int:
        m = self.contentsMargins()
        x, y = rect.x() + m.left(), rect.y() + m.top()
        line_h = 0
        right = rect.right() - m.right()
        for it in self._items:
            hint = it.sizeHint()
            next_x = x + hint.width() + self._hs
            if next_x - self._hs > right and line_h > 0:   # 放不下则换行
                x = rect.x() + m.left()
                y += line_h + self._vs
                line_h = 0
                next_x = x + hint.width() + self._hs
            if not test_only:
                it.setGeometry(QRect(QPoint(x, y), hint))
            x = next_x
            line_h = max(line_h, hint.height())
        return y + line_h + m.bottom() - rect.y()


class Card(QFrame):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(18, 16, 18, 16)
        self._lay.setSpacing(10)
        self._apply_shadow()

    def _apply_shadow(self):
        try:
            from PySide6.QtWidgets import QGraphicsDropShadowEffect
            eff = QGraphicsDropShadowEffect(self)
            eff.setBlurRadius(18)
            eff.setOffset(0, 3)
            eff.setColor(QColor(15, 23, 42, 30))
            self.setGraphicsEffect(eff)
        except Exception:
            pass

    def layout_(self) -> QVBoxLayout:
        return self._lay


class PageTemplate(QWidget):
    """标准页面：居中的自适应内容列（宽度受 max_width 约束，全屏时不再拉伸变形）

    max_width=None 表示内容列铺满整页（适合编辑器类页面）；
    set_compact() 用于嵌在标签页里时隐藏重复的大标题。
    """

    def __init__(self, title: str, subtitle: str = "", icon_name: str = "",
                 tint: str = "", max_width: int | None = 1120, no_scroll: bool = False,
                 parent=None):
        super().__init__(parent)
        self.page_title = title
        self._max_width = max_width
        self._no_scroll = no_scroll
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        pal = ThemeManager.instance().pal
        tint = tint or pal["accent"]

        # 内容列：max_width=None 时直接铺满；否则窗口窄时铺满、超过 max 时定宽居中
        self._column = QWidget()
        self._column.setObjectName("PageColumn")
        col = QVBoxLayout(self._column)
        col.setContentsMargins(28, 20, 28, 22)
        col.setSpacing(14)
        self._stretch_mode = not max_width
        if self._stretch_mode:
            root.addWidget(self._column, 1)
        else:
            outer = QHBoxLayout()
            outer.setContentsMargins(0, 0, 0, 0)
            outer.addStretch(1)
            outer.addWidget(self._column, 0)
            outer.addStretch(1)
            root.addLayout(outer, 1)

        # 页头（可隐藏）
        self._head_holder = QWidget()
        hh = QHBoxLayout(self._head_holder)
        hh.setContentsMargins(0, 0, 0, 2)
        hh.setSpacing(14)
        from PySide6.QtWidgets import QSizePolicy
        if icon_name:
            chip = QLabel()
            chip.setObjectName("PageIconChip")
            chip.setFixedSize(42, 42)
            chip.setAlignment(Qt.AlignCenter)
            chip.setStyleSheet(f"background:{_tint(tint)};border-radius:11px;")
            chip.setPixmap(self._page_icon(icon_name, tint, 22))
            hh.addWidget(chip)
            hh.addSpacing(2)
        hcol = QVBoxLayout()
        hcol.setSpacing(3)
        t = QLabel(title)
        t.setObjectName("PageTitle")
        s = QLabel(subtitle)
        s.setObjectName("PageSub")
        s.setWordWrap(True)
        s.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        t.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        hcol.addWidget(t)
        hcol.addWidget(s)
        hh.addLayout(hcol)
        col.addWidget(self._head_holder)

        # 滚动内容区（内容列已限宽，禁用横向滚动条）
        from PySide6.QtWidgets import QScrollArea
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setAlignment(Qt.AlignHCenter)
        self.body_widget = QWidget()
        self.body = QVBoxLayout(self.body_widget)
        self.body.setContentsMargins(0, 2, 8, 16)
        self.body.setSpacing(14)
        if no_scroll:
            # 嵌套标签容器页：外层不再滚动，标签页自身撑满/内滚
            col.addWidget(self.body_widget, 1)
        else:
            self.scroll.setWidget(self.body_widget)
            col.addWidget(self.scroll, 1)
        self._apply_column_width()

    def _apply_column_width(self):
        if self._stretch_mode:
            return
        self._column.setFixedWidth(max(460, min(self._max_width or 1120,
                                                max(self.width(), 460))))

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._apply_column_width()

    def set_compact(self):
        """嵌入标签页时隐藏大标题行并收紧边距，避免与页签重复"""
        self._head_holder.setVisible(False)
        self._column.layout().setContentsMargins(24, 10, 24, 12)
        self.body.setContentsMargins(0, 0, 6, 8)

    def _page_icon(self, name: str, color: str, px: int):
        if name == "qrcode":
            return icons.qr_pixmap(color, px)
        if len(name) <= 3 and name not in icons.GLYPHS:
            return icons.glyph_pixmap(name, color, px, bold=True)
        return icons.icon(name, color, px).pixmap(px + 6, px + 6)

    def set_page_meta(self, icon_name: str, tint: str):
        """由主窗口在页面首次创建后注入页头图标芯片"""
        if not icon_name or getattr(self, "_has_icon", False):
            return
        self._has_icon = True
        chip = QLabel()
        chip.setObjectName("PageIconChip")
        chip.setFixedSize(42, 42)
        chip.setAlignment(Qt.AlignCenter)
        chip.setStyleSheet(f"background:{_tint(tint)};border-radius:11px;")
        chip.setPixmap(self._page_icon(icon_name, tint, 22))
        self._head_holder.layout().insertWidget(0, chip)
        self._head_holder.layout().insertSpacing(1, 2)

    def card(self, title: str = "", desc: str = "") -> tuple[Card, QVBoxLayout]:
        c = Card()
        lay = c.layout_()
        if title:
            t = QLabel(title)
            t.setObjectName("CardTitle")
            lay.addWidget(t)
            if desc:
                d = QLabel(desc)
                d.setObjectName("CardDesc")
                d.setWordWrap(True)
                lay.addWidget(d)
        self.body.addWidget(c)
        return c, lay

    def toast(self, text: str, tone: str = "info"):
        """延迟解析主窗口的 Toast（页面构造期 window 尚未挂载）"""
        w = self.window()
        if w is not self and hasattr(w, "toast"):
            w.toast(text, tone)


def _tint(hex_color: str) -> str:
    """主色淡色背景（Qt 的 #AARRGGBB 写法）"""
    return "#22" + hex_color.lstrip("#").upper()


def note_card(lay, lines: list[str]):
    """往布局中追加说明文字（轻量提示，不再单独成卡）"""
    for t in lines:
        lab = QLabel(t)
        lab.setObjectName("HintLabel")
        lab.setWordWrap(True)
        lay.addWidget(lab)


def sample_btn(fill) -> QPushButton:
    """「试一试」示例按钮：一键填入示例数据，让新用户 3 秒看懂工具怎么用"""
    b = ghost_btn("试一试", "eye")
    b.setToolTip("填入示例内容，立刻体验这个工具")
    b.clicked.connect(fill)
    return b


def bind_run_shortcut(widget, slot):
    """给页面绑定 Ctrl+Enter 执行快捷键（与转换页/OCR 一致的肌肉记忆）"""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QKeySequence, QShortcut
    sc = QShortcut(QKeySequence("Ctrl+Return"), widget)
    sc.setContext(Qt.WidgetWithChildrenShortcut)
    sc.activated.connect(slot)

class EmptyState(QWidget):
    """空态引导：图标 + 标题 + 操作提示。用法：
        self.empty = EmptyState("还没有输出记录", ["转换成功的文件会自动记录", ...])
        lay.addWidget(self.empty)
        # 数据变化时： self.empty.setVisible(need_show)；同时隐藏原占位控件
    """

    def __init__(self, title: str, hints: list[str] | tuple = (), icon: str = "🗂",
                 parent: QWidget | None = None):
        super().__init__(parent)
        self._v = QVBoxLayout(self)
        self._v.setContentsMargins(16, 26, 16, 26)
        self._v.setSpacing(8)
        self._v.addStretch(1)
        ic = QLabel(icon)
        ic.setObjectName("EmptyIcon")
        ic.setAlignment(Qt.AlignCenter)
        self._v.addWidget(ic)
        t = QLabel(title)
        t.setObjectName("EmptyTitle")
        t.setAlignment(Qt.AlignCenter)
        t.setWordWrap(True)
        self._v.addWidget(t)
        self._hint_labels: list[QLabel] = []
        for h in hints:
            self._insert_hint(len(self._hint_labels), h)
        self._v.addStretch(1)

    def _insert_hint(self, pos: int, text: str):
        hl = QLabel(text)
        hl.setObjectName("EmptyHint")
        hl.setAlignment(Qt.AlignCenter)
        hl.setWordWrap(True)
        # 插到末尾 stretch 之前
        self._v.insertWidget(self._v.count() - 1, hl)
        self._hint_labels.insert(min(pos, len(self._hint_labels)), hl)

    def set_text(self, title: str, hints: list[str] | tuple = ()):
        """切换空态文案（同一控件复用于不同空态）"""
        for lab in self._hint_labels:
            self._v.removeWidget(lab)
            lab.setParent(None)   # 必须脱离父子关系，否则 findChildren 仍能找到
            lab.deleteLater()
        self._hint_labels = []
        for lab in self.findChildren(QLabel):
            if lab.objectName() == "EmptyTitle":
                lab.setText(title)
        for i, h in enumerate(hints):
            self._insert_hint(i, h)


# ---------------------------------------------------------------- 控件工厂

def primary_btn(text: str, icon_name: str | None = None) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName("Primary")
    if icon_name:
        b.setIcon(icons.icon(icon_name, "#FFFFFF", 16))
    b.setCursor(Qt.PointingHandCursor)
    return b


def flow_host(lay) -> QWidget:
    """给 FlowLayout 配一个宿主 QWidget（加入 QVBoxLayout 用）。
    旧名 _flow_host 定义在 richedit 页内，各页通用后上移至此。"""
    w = QWidget()
    w.setLayout(lay)
    from PySide6.QtWidgets import QSizePolicy
    w.setSizePolicy(w.sizePolicy().horizontalPolicy(), QSizePolicy.Minimum)
    return w


def ghost_btn(text: str, icon_name: str | None = None) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName("Ghost")
    if icon_name:
        b.setIcon(icons.icon(icon_name, None, 15))
    b.setCursor(Qt.PointingHandCursor)
    return b


def soft_btn(text: str, icon_name: str | None = None) -> QPushButton:
    """次级主要操作按钮：浅主色底 + 主色文字，明显但不抢主按钮的视觉焦点"""
    b = QPushButton(text)
    b.setObjectName("Soft")
    if icon_name:
        b.setIcon(icons.icon(icon_name, None, 15))
    b.setCursor(Qt.PointingHandCursor)
    return b


def danger_btn(text: str) -> QPushButton:
    b = QPushButton(text)
    b.setObjectName("Danger")
    b.setCursor(Qt.PointingHandCursor)
    return b


def icon_btn(name: str, tip: str = "", px: int = 16) -> QPushButton:
    b = QPushButton()
    b.setObjectName("IconBtn")
    b.setIcon(icons.icon(name, None, px))
    b.setFixedSize(30, 30)
    b.setToolTip(tip)
    b.setCursor(Qt.PointingHandCursor)
    b.setProperty("glyph", name)
    return b


def copy_btn(getter, toast=None, tip="复制") -> QPushButton:
    b = icon_btn("copy", tip)
    def do():
        from PySide6.QtWidgets import QApplication
        try:
            text = getter() if callable(getter) else getter
            QApplication.clipboard().setText(str(text))
            if toast:
                toast("已复制到剪贴板", "success")
        except Exception as e:
            if toast:
                toast(f"复制失败：{e}", "error")
    b.clicked.connect(do)
    return b


def form_row(label: str, widget: QWidget, stretch=True) -> QHBoxLayout:
    row = QHBoxLayout()
    lab = QLabel(label)
    lab.setMinimumWidth(96)
    lab.setStyleSheet(f"color:{ThemeManager.instance().pal['text_sub']};")
    row.addWidget(lab)
    if stretch:
        row.addWidget(widget, 1)
    else:
        row.addWidget(widget)
    return row


def pick_files(parent, title: str, suffixes: list[str], existing_dir: str = "") -> list[str]:
    flt = "%s (%s)" % (title, " ".join("*" + s for s in suffixes))
    paths, _ = QFileDialog.getOpenFileNames(parent, title, existing_dir, flt)
    return [p for p in paths if p]


def pick_dir(parent, title: str = "选择文件夹", start: str = "") -> str:
    d = QFileDialog.getExistingDirectory(parent, title, start or "")
    return d


def beep_done():
    """长任务完成提示音（设置里可关）"""
    try:
        from PySide6.QtWidgets import QApplication
        from app.core.config import Config
        if Config.get_bool("output/sound_done", True):
            QApplication.beep()
    except Exception:
        pass


# ---------------------------------------------------------------- 状态徽标

TONES = {"pending": "等待中", "working": "转换中", "ok": "已完成", "fail": "失败",
         "skip": "已跳过", "warn": "注意", "info": "提示"}


class Chip(QLabel):
    def __init__(self, tone: str = "pending", text: str | None = None, parent=None):
        super().__init__(TONES.get(tone, tone) if text is None else text, parent)
        self.setObjectName("Chip")
        self.set_tone(tone, text)

    def set_tone(self, tone: str, text: str | None = None):
        self.setProperty("tone", tone)
        if text is not None:
            self.setText(text)
        elif tone in TONES:
            self.setText(TONES[tone])
        self.style().unpolish(self)
        self.style().polish(self)


# ---------------------------------------------------------------- 拖拽文件列表

class FileRow(QFrame):
    removed = Signal(int)
    moved = Signal(int, int)   # from, to
    open_requested = Signal(str)

    IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff", ".ico"}
    _thumb_cache: dict = {}   # (path, mtime) -> (thumb QPixmap, full width, full height)

    def __init__(self, index: int, path: str, allow_reorder=False, parent=None):
        super().__init__(parent)
        self.setObjectName("FileRow")
        self.index = index
        self.path = path
        self.status: str = "pending"
        self.message: str = ""
        self.is_image = os.path.splitext(path)[1].lower() in self.IMAGE_EXTS
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(10)
        badge = QLabel()
        badge.setPixmap(icons.ext_badge(os.path.splitext(path)[1], 34).pixmap(34, 34))
        self.badge = badge
        lay.addWidget(badge)
        mid = QVBoxLayout()
        mid.setSpacing(4)
        self.name_label = QLabel(os.path.basename(path))
        self.name_label.setObjectName("FileName")
        self.sub_label = QLabel(self._sub_text())
        self.sub_label.setObjectName("FileSize")
        self.sub_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        mid.addWidget(self.name_label)
        mid.addWidget(self.sub_label)
        lay.addLayout(mid, 1)
        self.chip = Chip("pending")
        lay.addWidget(self.chip)
        if self.is_image:
            # 图片文件：异步加载缩略图替代扩展名徽标（不阻塞列表刷新）
            QTimer.singleShot(10, self._load_thumb)
        if allow_reorder:
            up = icon_btn("up", "上移")
            up.clicked.connect(lambda: self.moved.emit(self.index, self.index - 1))
            down = icon_btn("down", "下移")
            down.clicked.connect(lambda: self.moved.emit(self.index, self.index + 1))
            lay.addWidget(up)
            lay.addWidget(down)
        self.open_btn = icon_btn("open", "打开所在文件夹")
        self.open_btn.clicked.connect(lambda: self.open_requested.emit(self.path))
        self.open_btn.setVisible(False)
        lay.addWidget(self.open_btn)
        rm = icon_btn("remove", "移除")
        rm.clicked.connect(lambda: self.removed.emit(self.index))
        lay.addWidget(rm)

    def _load_thumb(self):
        try:
            mtime = os.path.getmtime(self.path) if os.path.exists(self.path) else 0
        except (OSError, RuntimeError):   # RuntimeError: 行控件已被刷新销毁
            return
        key = (os.path.normpath(self.path), mtime)
        try:
            cached = FileRow._thumb_cache.get(key)
            if cached is None:
                pm = QPixmap(self.path)
                if pm.isNull():
                    return
                w, h = pm.width(), pm.height()
                thumb = pm.scaled(88, 66, Qt.KeepAspectRatioByExpanding,
                                  Qt.SmoothTransformation)
                if len(FileRow._thumb_cache) > 400:
                    FileRow._thumb_cache.clear()
                FileRow._thumb_cache[key] = (thumb, w, h)
                cached = (thumb, w, h)
            thumb, w, h = cached
            self.badge.setPixmap(thumb)
            self.badge.setFixedSize(44, 36)
            self.badge.setAlignment(Qt.AlignCenter)
            self.badge.setStyleSheet(
                "QLabel{border:1px solid #E4E8EF;border-radius:6px;background:#FFFFFF;}")
            self.setToolTip(f"{self.path}\n尺寸：{w} × {h} px")
        except RuntimeError:
            pass

    def _sub_text(self) -> str:
        try:
            size = os.path.getsize(self.path)
        except OSError:
            size = 0
        return f"{converters.human_size(size)} · {self.path}"

    def set_status(self, status: str, message: str = ""):
        self.status = status
        self.message = message
        self.chip.set_tone(status)
        if status == "fail" and message:
            self.sub_label.setText(message)
            self.sub_label.setStyleSheet(
                f"color:{ThemeManager.instance().pal['danger']};font-size:11.5px;")
        elif status in ("ok", "skip"):
            self.open_btn.setVisible(True)
            if status == "ok":
                self.sub_label.setText(f"完成 · {self.path}")


class DropList(QWidget):
    """拖拽添加文件的列表区（可纵向扩展，占满可用高度）"""
    changed = Signal()

    def __init__(self, suffixes: list[str], allow_reorder=False, single=False,
                 hint: str = "", parent=None):
        super().__init__(parent)
        from PySide6.QtWidgets import QSizePolicy
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.suffixes = [s.lower() for s in suffixes]
        self.allow_reorder = allow_reorder
        self.single = single
        self.paths: list[str] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        self.frame = QFrame()
        self.frame.setObjectName("DropArea")
        self.frame.setMinimumHeight(120)
        self.frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAcceptDrops(True)
        flay = QVBoxLayout(self.frame)
        flay.setContentsMargins(10, 10, 10, 10)
        flay.setSpacing(6)
        self.hint = QLabel(hint or "将文件拖拽到此处，或点击下方「添加文件」按钮")
        self.hint.setProperty("base_text", self.hint.text())
        self.hint.setObjectName("DropHint")
        self.hint.setAlignment(Qt.AlignCenter)
        self.hint.setWordWrap(True)
        flay.addWidget(self.hint)
        self.list = QListWidget()
        self.list.setVisible(False)
        self.list.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.list.setSpacing(4)
        self.list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        if allow_reorder:
            self.list.setDragDropMode(QListWidget.InternalMove)
            self.list.model().rowsMoved.connect(self._paths_reordered)
        self.list.itemDoubleClicked.connect(
            lambda it: self._open_folder(self.paths[it.data(Qt.UserRole)]))
        flay.addWidget(self.list)
        lay.addWidget(self.frame, 1)
        btns = QHBoxLayout()
        btns.setSpacing(8)
        self.add_btn = soft_btn("添加文件", "add")
        self.add_btn.setToolTip("选择要处理的文件（也可直接拖拽到上方区域）")
        self.add_btn.clicked.connect(self._browse)
        btns.addWidget(self.add_btn)
        self.clear_btn = ghost_btn("清空", "clear")
        self.clear_btn.setToolTip("移除列表中的全部文件")
        self.clear_btn.clicked.connect(self.clear)
        self.clear_btn.setEnabled(False)
        btns.addWidget(self.clear_btn)
        self.browse_dir_btn = None
        if not single:
            btns.addStretch(1)
            self.count_label = QLabel("")
            self.count_label.setObjectName("HintLabel")
            btns.addWidget(self.count_label)
        else:
            btns.addStretch(1)
        lay.addLayout(btns)
        self._browse_dir = ""
        self._refresh()

    # --- 拖放 ---
    def dragEnterEvent(self, e: QDragEnterEvent):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()
            self.frame.setProperty("drag", True)
            self.frame.style().unpolish(self.frame)
            self.frame.style().polish(self.frame)

    def dragLeaveEvent(self, e):
        self.frame.setProperty("drag", False)
        self.frame.style().unpolish(self.frame)
        self.frame.style().polish(self.frame)

    def dropEvent(self, e: QDropEvent):
        self.frame.setProperty("drag", False)
        self.frame.style().unpolish(self.frame)
        self.frame.style().polish(self.frame)
        paths = []
        for url in e.mimeData().urls():
            p = url.toLocalFile()
            if os.path.isdir(p):
                for root, _dirs, files in os.walk(p):
                    for f in files:
                        paths.append(os.path.join(root, f))
            else:
                paths.append(p)
        self.add_paths(paths)

    # --- 数据 ---
    def _accept(self, p: str) -> bool:
        if "*" in self.suffixes:
            return os.path.isfile(p)
        return os.path.splitext(p)[1].lower() in self.suffixes

    def add_paths(self, paths: list[str]):
        """添加文件；返回 (成功添加数, 因格式不支持被忽略数)"""
        added = 0
        skipped = 0
        dups = 0
        for p in paths:
            if not self._accept(p):
                if os.path.splitext(p)[1] and not os.path.isdir(p):
                    skipped += 1
                continue
            if self.single:
                if self.paths == [p]:
                    dups += 1
                self.paths = [p]
                added = 1
                break
            if p in self.paths:
                dups += 1
                continue
            self.paths.append(p)
            added += 1
        if added:
            self._refresh()
            self.changed.emit()
        if skipped or dups:
            self._notify_skipped(skipped, dups)
        return added, skipped

    def _notify_skipped(self, skipped: int, dups: int = 0):
        """拖入不支持/重复文件时给出可见反馈（工具提示 4 秒 + 空列表时改写引导语）"""
        parts = []
        if skipped:
            fmts = " ".join(self.suffixes) if "*" not in self.suffixes else "任意文件"
            parts.append(f"已忽略 {skipped} 个不支持的文件（此处支持：{fmts}）")
        if dups:
            parts.append(f"{dups} 个文件已在列表中（未重复添加）")
        msg = "；".join(parts)
        try:
            from PySide6.QtWidgets import QToolTip
            QToolTip.showText(self.frame.mapToGlobal(QPoint(24, 30)), msg,
                              self.frame, QRect(), 4000)
        except Exception:
            pass
        if not self.paths:
            self.hint.setText(msg + "\n" + self.hint.property("base_text"))

    def _browse(self):
        from PySide6.QtWidgets import QApplication
        paths = pick_files(self.window(), "选择文件", self.suffixes, self._browse_dir)
        if paths:
            self._browse_dir = os.path.dirname(paths[0])
            self.add_paths(paths)

    def remove_at(self, i: int):
        if 0 <= i < len(self.paths):
            self.paths.pop(i)
            self._refresh()
            self.changed.emit()

    def move_item(self, i: int, j: int):
        if 0 <= j < len(self.paths) and 0 <= i < len(self.paths):
            self.paths[i], self.paths[j] = self.paths[j], self.paths[i]
            self._refresh()
            self.changed.emit()

    def clear(self):
        self.paths = []
        self.hint.setText(self.hint.property("base_text") or self.hint.text())
        self._refresh()
        self.changed.emit()

    def set_status(self, index: int, status: str, message: str = ""):
        item = self.list.item(index)
        if item:
            w = self.list.itemWidget(item)
            if isinstance(w, FileRow):
                w.set_status(status, message)

    def reset_status(self):
        for i in range(self.list.count()):
            w = self.list.itemWidget(self.list.item(i))
            if isinstance(w, FileRow):
                w.set_status("pending")

    # --- 渲染 ---
    def _paths_reordered(self, *_args):
        """拖拽排序完成：按列表新顺序重排 paths 并重建行控件"""
        order = [self.list.item(i).data(Qt.UserRole)
                 for i in range(self.list.count())]
        if sorted(order) != sorted(range(len(self.paths))):
            return
        self.paths = [self.paths[i] for i in order]
        self._refresh()
        self.changed.emit()

    def _refresh(self):
        self.list.clear()
        for i, p in enumerate(self.paths):
            item = QListWidgetItem()
            item.setData(Qt.UserRole, i)
            row = FileRow(i, p, allow_reorder=self.allow_reorder)
            row.removed.connect(self.remove_at)
            row.moved.connect(self.move_item)
            row.open_requested.connect(self._open_folder)
            item.setSizeHint(row.sizeHint())
            self.list.addItem(item)
            self.list.setItemWidget(item, row)
        has = bool(self.paths)
        self.list.setVisible(has)
        self.hint.setVisible(not has)
        self.clear_btn.setEnabled(has)
        if not self.single:
            total = sum((os.path.getsize(p) for p in self.paths if os.path.exists(p)), 0)
            self.count_label.setText(
                f"共 {len(self.paths)} 个文件 · {converters.human_size(total)}" if has else "")

    def _open_folder(self, path: str):
        from app.core.converters import _norm
        import subprocess
        p = _norm(path)
        folder = p if os.path.isdir(p) else os.path.dirname(p)
        try:
            if os.path.isdir(p):
                subprocess.Popen(["explorer", p])
            else:
                subprocess.Popen(["explorer", "/select,", p])
        except Exception:
            pass


# ---------------------------------------------------------------- 输出目录选择

class OutputDirPicker(QWidget):
    """保存位置选择：与源文件相同 / 上次使用 / 自定义"""
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self.group = QButtonGroup(self)
        row1 = QHBoxLayout()
        self.rb_source = QRadioButton("保存到源文件所在目录")
        self.rb_source.setChecked(True)
        self.group.addButton(self.rb_source, 0)
        row1.addWidget(self.rb_source)
        row1.addStretch(1)
        lay.addLayout(row1)
        row2 = QHBoxLayout()
        self.rb_last = QRadioButton("保存到上次使用的目录")
        self.group.addButton(self.rb_last, 1)
        row2.addWidget(self.rb_last)
        row2.addStretch(1)
        lay.addLayout(row2)
        row3 = QHBoxLayout()
        self.rb_custom = QRadioButton("自定义目录：")
        self.group.addButton(self.rb_custom, 2)
        row3.addWidget(self.rb_custom)
        self.dir_edit = QLineEdit()
        self.dir_edit.setPlaceholderText("点击“浏览…”选择输出文件夹")
        self.dir_edit.setReadOnly(True)
        self.dir_edit.setMinimumWidth(60)   # 窗口窄时优先压缩输入框，保证浏览按钮完整
        row3.addWidget(self.dir_edit, 1)
        self.browse = soft_btn("浏览…", "folder")
        self.browse.setMinimumWidth(96)     # 修复窄窗口下“浏览…”被截断
        row3.addWidget(self.browse)
        lay.addLayout(row3)
        self.hint = QLabel("")
        self.hint.setObjectName("HintLabel")
        lay.addWidget(self.hint)
        self.live_hint = QLabel("")
        self.live_hint.setObjectName("HintLabel")
        self.live_hint.setStyleSheet(
            f"color:{ThemeManager.instance().pal['accent']};")
        lay.addWidget(self.live_hint)
        self.dir_edit.textChanged.connect(lambda _t: self._update_hint())

        self.rb_source.toggled.connect(self._sync)
        self.rb_last.toggled.connect(self._sync)
        self.browse.clicked.connect(self._pick)
        self._load()

    def _load(self):
        last = Config.get("output/last_dir", "")
        mode = int(Config.get_int("output/mode", 0))
        if mode == 1 and last:
            self.rb_last.setChecked(True)
        elif mode == 2 and last:
            self.rb_custom.setChecked(True)
            self.dir_edit.setText(str(last))
        else:
            self.rb_source.setChecked(True)
        self._sync()

    def _sync(self):
        self.dir_edit.setEnabled(self.rb_custom.isChecked())
        self.browse.setEnabled(self.rb_custom.isChecked())
        if self.rb_custom.isChecked() and not self.dir_edit.text():
            self.dir_edit.setText(Config.get("output/last_dir", ""))
        self._update_hint()
        self.changed.emit()

    def _update_hint(self):
        """实时显示本次转换将输出到哪里（用户不用再猜文件去哪了）"""
        if not hasattr(self, "live_hint"):
            return
        if self.rb_source.isChecked():
            txt = "将输出到：与源文件相同的目录"
        elif self.rb_last.isChecked():
            d = str(Config.get("output/last_dir", "") or "")
            txt = f"将输出到：{d}" if d else "将输出到：上次使用的目录（暂无记录）"
        else:
            d = self.dir_edit.text().strip()
            txt = f"将输出到：{d}" if d else "将输出到：自定义目录（尚未选择）"
        self.live_hint.setText(txt)

    def _pick(self):
        d = pick_dir(self.window(), "选择输出文件夹", self.dir_edit.text())
        if d:
            self.dir_edit.setText(d)
            self.note_used(d)
            self.changed.emit()

    def note_used(self, d: str):
        Config.set("output/last_dir", d)

    def get_dir(self, src_path: str) -> str:
        """根据策略解析某个源文件的输出目录"""
        if self.rb_last.isChecked():
            d = str(Config.get("output/last_dir", "") or "")
            if d and os.path.isdir(d):
                return d
            return os.path.dirname(src_path)
        if self.rb_custom.isChecked():
            d = self.dir_edit.text().strip()
            if d and os.path.isdir(d):
                return d
            raise converters.UserError(f"自定义输出目录不存在：{d}")
        return os.path.dirname(os.path.abspath(src_path))

    def persist(self):
        mode = 0
        if self.rb_last.isChecked():
            mode = 1
        elif self.rb_custom.isChecked():
            mode = 2
        Config.set("output/mode", mode)


# ---------------------------------------------------------------- 动效组件

class BusyBar(QWidget):
    """流畅的加载动画条（替代原生不确定进度条）"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(6)
        self._offset = 0.0
        self._running = False
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self.setVisible(False)

    def start(self):
        self._running = True
        self._offset = 0.0
        self.setVisible(True)
        self._timer.start()

    def stop(self):
        self._running = False
        self._timer.stop()
        self.setVisible(False)

    def _tick(self):
        self._offset += 0.014
        if self._offset > 1.6:
            self._offset = -0.6
        self.update()

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = ThemeManager.instance().pal
        track = QColor(pal["chip_bg"])
        p.setPen(Qt.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(self.rect(), 3, 3)
        if self._running:
            w = self.width()
            x0 = self._offset * w
            seg = w * 0.35
            accent = QColor(pal["accent"])
            p.setBrush(accent)
            p.drawRoundedRect(int(x0), 0, int(seg), self.height(), 3, 3)
            # 拖尾
            tail = QColor(accent)
            tail.setAlpha(70)
            p.setBrush(tail)
            p.drawRoundedRect(int(x0 - seg * 0.4), 0, int(seg * 0.4), self.height(), 3, 3)
        p.end()


class Toast(QFrame):
    """顶部浮动通知（由 MainWindow 管理）"""

    def __init__(self, text: str, tone: str = "info", parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("Toast")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(16, 10, 16, 10)
        lay.setSpacing(8)
        dot = QLabel("●")
        colors = {"success": "#34C383", "error": "#F0656A", "warn": "#E8A33D",
                  "info": "#5B8FF0"}
        dot.setStyleSheet(f"color:{colors.get(tone, colors['info'])};font-size:13px;")
        lab = QLabel(text)
        lab.setObjectName("ToastLabel")
        lab.setWordWrap(True)
        lay.addWidget(dot)
        lay.addWidget(lab)
        self.adjustSize()
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        self._eff = QGraphicsOpacityEffect(self)
        self._eff.setOpacity(0.0)
        self.setGraphicsEffect(self._eff)
        self._anim = QPropertyAnimation(self._eff, b"opacity", self)
        self._anim.setDuration(220)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)

    def popup(self):
        self.show()
        self._anim.setDirection(QPropertyAnimation.Forward)
        self._anim.start()

    def fade_out_and_close(self):
        self._anim.stop()
        self._anim.setDirection(QPropertyAnimation.Backward)
        self._anim.finished.connect(self.close)
        self._anim.start()
