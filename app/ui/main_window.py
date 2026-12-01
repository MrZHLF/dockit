# -*- coding: utf-8 -*-
"""主窗口：无边框 + 阴影 + 圆角，侧边导航（分组/搜索），页面栈，Toast 通知"""
import os
import sys
import time

from PySide6.QtCore import (QAbstractNativeEventFilter, QPoint, QRect, Qt, QTimer,
                            Signal)
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QDialog, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMenu, QPushButton,
                               QStackedWidget, QTabWidget, QVBoxLayout, QWidget)

from app.core.config import Config
from app.ui import icons
from app.ui.theme import ThemeManager
from app.ui.widgets import Toast

RESIZE_MARGIN = 6


class _HotkeyFilter(QAbstractNativeEventFilter):
    """Windows WM_HOTKEY 分发（全局截图热键）"""
    fired = Signal()

    def nativeEventFilter(self, eventType, message):
        try:
            if eventType == b"windows_generic_MSG":
                import ctypes
                from ctypes import wintypes
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == 0x0312 and int(msg.wParam) == 0xDC01:
                    self.fired.emit()
        except Exception:
            pass
        return False, 0


class NavButton(QPushButton):
    def __init__(self, page_id: str, title: str, icon_name: str, keywords: str = ""):
        super().__init__(title)
        self.setObjectName("NavItem")
        self.setCheckable(True)
        self.setCursor(Qt.PointingHandCursor)
        self.page_id = page_id
        self.icon_name = icon_name
        self.keywords = (title + " " + keywords).lower()
        self._refresh_icon(False)
        self.toggled.connect(lambda on: self._refresh_icon(on))
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_context_menu)

    def _show_context_menu(self, pos):
        from app.core import favorites
        menu = QMenu(self)
        is_fav = favorites.is_fav(self.page_id)
        act = menu.addAction("★ 取消收藏" if is_fav else "☆ 收藏")
        act.triggered.connect(lambda: self.window().toggle_favorite(self.page_id))
        menu.exec(self.mapToGlobal(pos))

    def _refresh_icon(self, checked: bool):
        pal = ThemeManager.instance().pal
        color = pal["accent"] if checked else pal["text_sub"]
        name = self.icon_name
        if name == "qrcode":
            self.setIcon(icons.qr_icon(color, 18))
        elif len(name) <= 3 and not icons.GLYPHS.get(name):
            self.setIcon(icons.text_icon(name, color, 17))
        else:
            self.setIcon(icons.icon(name, color, 18))


class CommandPalette(QDialog):
    """Ctrl+K 快速启动面板：按名称/分组/关键词/拼音首字母过滤全部工具"""

    def __init__(self, win):
        super().__init__(win, Qt.Dialog | Qt.FramelessWindowHint)
        self.win = win
        self.setModal(True)
        self.setFixedWidth(580)
        self.setStyleSheet(
            "CommandPalette{background:transparent;}"
            "CommandPalette QFrame#PalCard{background:%s;border:1px solid %s;"
            "border-radius:12px;}" % (ThemeManager.instance().pal["card"],
                                      ThemeManager.instance().pal["border"]))
        card = QFrame()
        card.setObjectName("PalCard")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(card)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 12, 12, 12)
        cl.setSpacing(8)
        self.input = QLineEdit()
        self.input.setPlaceholderText("输入名称 / 拼音 / 关键词，回车打开…")
        self.input.setFixedHeight(40)
        self.input.setStyleSheet("font-size:14px;padding:0 10px;border:1px solid %s;"
                                 "border-radius:8px;" % ThemeManager.instance().pal["border"])
        cl.addWidget(self.input)
        self.listw = QListWidget()
        self.listw.setUniformItemSizes(True)
        self.listw.setTextElideMode(Qt.ElideRight)
        self.listw.setStyleSheet("QListWidget{border:none;background:transparent;}"
                                 "QListWidget::item{padding:7px 8px;border-radius:6px;}")
        cl.addWidget(self.listw)
        self.hint = QLabel("↑↓ 选择 · Enter 打开 · Esc 关闭")
        self.hint.setObjectName("HintLabel")
        self.hint.setAlignment(Qt.AlignCenter)
        cl.addWidget(self.hint)
        self.input.textChanged.connect(self._refill)
        self.listw.itemActivated.connect(self._open_item)
        self.listw.itemClicked.connect(self._open_item)

    # ---------- 数据 ----------
    def _tools(self) -> list[dict]:
        from pypinyin import Style, lazy_pinyin
        from app.ui.scenes import visible_pages
        out = []
        for p in visible_pages(self.win._pages):
            title = p["title"]
            try:
                initials = "".join(lazy_pinyin(title, style=Style.FIRST_LETTER, strict=False))
                full = "".join(lazy_pinyin(title, style=Style.NORMAL, strict=False))
            except Exception:
                initials = full = ""
            out.append({"id": p["id"], "title": title, "group": p.get("group", ""),
                        "sub": p.get("subtitle", ""), "kw": p.get("keywords", ""),
                        "initials": initials, "full": full})
        return out

    def _match(self, t: dict, q: str) -> bool:
        if not q:
            return True
        ql = q.lower()
        return (ql in t["title"].lower() or ql in t["group"].lower()
                or ql in t["sub"].lower() or ql in t["kw"].lower()
                or (t["initials"] and ql in t["initials"].lower())
                or (t["full"] and ql in t["full"].lower()))

    def _refill(self):
        q = self.input.text().strip()
        tools = [t for t in self._tools() if self._match(t, q)]
        shown = tools[:14]
        self.listw.clear()
        for t in shown:
            it = QListWidgetItem(f"{t['title']}    {t['group']}")
            it.setData(Qt.UserRole, t["id"])
            self.listw.addItem(it)
        if shown:
            self.listw.setCurrentRow(0)
        self.hint.setText(f"↑↓ 选择 · Enter 打开 · Esc 关闭　（{len(tools)} 个匹配）")

    def _open_item(self, item):
        pid = item.data(Qt.UserRole)
        if pid:
            self.accept()
            self.win.navigate(pid)

    # ---------- 行为 ----------
    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter):
            it = self.listw.currentItem()
            if it:
                self._open_item(it)
            return
        if e.key() == Qt.Key_Escape:
            self.reject()
            return
        if e.key() == Qt.Key_Down:
            row = min(self.listw.count() - 1, self.listw.currentRow() + 1)
            self.listw.setCurrentRow(max(0, row))
            return
        if e.key() == Qt.Key_Up:
            self.listw.setCurrentRow(max(0, self.listw.currentRow() - 1))
            return
        super().keyPressEvent(e)

    def open_centered(self):
        self._refill()
        self.input.clear()
        self._refill()
        geo = self.win.frame.geometry()
        top = self.win.mapToGlobal(geo.topLeft())
        self.adjustSize()
        self.move(top.x() + (geo.width() - self.width()) // 2,
                  top.y() + max(60, int(geo.height() * 0.12)))
        self.show()
        self.raise_()
        self.activateWindow()
        self.input.setFocus()


class MainWindow(QWidget):
    _pages: list[dict] = []   # 延迟加载页面注册表，由 register_pages() 填充

    def __init__(self):
        super().__init__()
        self._pages = []
        self._page_widgets: dict[str, QWidget] = {}
        self._nav_buttons: list[NavButton] = []
        self._section_labels: list[QLabel] = []
        self._toast: Toast | None = None
        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(self._hide_toast)
        self._palette = None

        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        # 禁用系统背景擦除：Windows 上半透明窗口换页时先擦底再绘制会闪出
        # "半成品画面"，禁止擦除让每帧都由我们完整绘制
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setMinimumSize(820, 560)   # 放宽最小尺寸，允许用户自由缩小窗口
        self.resize(1240, 800)

        from app.version import APP_NAME, APP_VERSION
        self.setWindowTitle(APP_NAME)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 14, 14, 14)
        self.frame = QFrame()
        self.frame.setObjectName("RootFrame")
        root.addWidget(self.frame)

        flay = QVBoxLayout(self.frame)
        flay.setContentsMargins(1, 1, 1, 1)
        flay.setSpacing(0)

        # ---- 标题栏 ----
        self.titlebar = QWidget()
        self.titlebar.setObjectName("TitleBar")
        self.titlebar.setFixedHeight(40)
        tlay = QHBoxLayout(self.titlebar)
        tlay.setContentsMargins(14, 0, 0, 0)
        tlay.setSpacing(8)
        self.tb_icon = QLabel()
        self.tb_icon.setPixmap(icons.ext_badge("pdf", 16).pixmap(16, 16))  # 占位，稍后替换 app 图标
        self.tb_title = QLabel(APP_NAME)
        self.tb_title.setObjectName("TitleBarLabel")
        tlay.addWidget(self.tb_icon)
        tlay.addWidget(self.tb_title)
        tlay.addStretch(1)
        self.btn_theme = QPushButton()
        self.btn_theme.setObjectName("WinBtn")
        self.btn_theme.setFixedSize(40, 32)
        self.btn_theme.setCursor(Qt.PointingHandCursor)
        self.btn_theme.setToolTip("切换深浅色主题")
        self.btn_theme.clicked.connect(self._toggle_theme)
        self.btn_min = QPushButton()
        self.btn_min.setObjectName("WinBtn")
        self.btn_min.setFixedSize(40, 32)
        self.btn_min.clicked.connect(self.showMinimized)
        self.btn_max = QPushButton()
        self.btn_max.setObjectName("WinBtn")
        self.btn_max.setFixedSize(40, 32)
        self.btn_max.clicked.connect(self._toggle_max)
        self.btn_close = QPushButton()
        self.btn_close.setObjectName("WinBtn")
        self.btn_close.setProperty("danger", True)
        self.btn_close.setFixedSize(44, 32)
        self.btn_close.clicked.connect(self.close)
        for b in (self.btn_theme, self.btn_min, self.btn_max, self.btn_close):
            tlay.addWidget(b)
        flay.addWidget(self.titlebar)

        # ---- 主体：侧边栏 + 内容 ----
        body = QHBoxLayout()
        body.setSpacing(0)
        flay.addLayout(body, 1)

        self.sidebar = QFrame()
        self.sidebar.setObjectName("SideBar")
        self.sidebar.setFixedWidth(204)
        sway = QVBoxLayout(self.sidebar)
        sway.setContentsMargins(12, 12, 12, 12)
        sway.setSpacing(4)

        brand = QHBoxLayout()
        brand.setSpacing(10)
        self.brand_icon = QLabel()
        self.brand_icon.setObjectName("BrandTile")
        self.brand_icon.setFixedSize(38, 38)
        self.brand_icon.setAlignment(Qt.AlignCenter)
        brand.addWidget(self.brand_icon)
        bl = QVBoxLayout()
        bl.setSpacing(4)
        self.brand_name = QLabel(APP_NAME)
        self.brand_name.setObjectName("BrandName")
        self.brand_ver = QLabel(f"v{APP_VERSION} · 本地工具箱")
        self.brand_ver.setObjectName("BrandVer")
        bl.addWidget(self.brand_name)
        bl.addWidget(self.brand_ver)
        brand.addLayout(bl)
        brand.addStretch(1)
        sway.addLayout(brand)
        sway.addSpacing(10)

        self.search = QLineEdit()
        self.search.setObjectName("NavSearch")
        self.search.setPlaceholderText("搜索工具…（Ctrl+K 快速启动）")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter_nav)
        sway.addWidget(self.search)
        self.nav_collapse_all_btn = QPushButton("⊟ 收起全部分组")
        self.nav_collapse_all_btn.setObjectName("NavCollapseAll")
        self.nav_collapse_all_btn.setCursor(Qt.PointingHandCursor)
        self.nav_collapse_all_btn.clicked.connect(self._toggle_nav_all)
        sway.addWidget(self.nav_collapse_all_btn)
        sway.addSpacing(6)

        # 实时时钟卡：任何页面都可见
        clock = QFrame()
        clock.setObjectName("SideClock")
        cl = QVBoxLayout(clock)
        cl.setContentsMargins(8, 6, 8, 7)
        cl.setSpacing(0)
        self.side_clock_date = QLabel()
        self.side_clock_date.setObjectName("SideClockDate")
        self.side_clock_date.setAlignment(Qt.AlignCenter)
        self.side_clock_time = QLabel()
        self.side_clock_time.setObjectName("SideClockTime")
        self.side_clock_time.setAlignment(Qt.AlignCenter)
        cl.addWidget(self.side_clock_date)
        cl.addWidget(self.side_clock_time)
        sway.addWidget(clock)
        sway.addSpacing(4)

        self.nav_area = QWidget()
        self.nav_lay = QVBoxLayout(self.nav_area)
        self.nav_lay.setContentsMargins(0, 0, 0, 0)
        self.nav_lay.setSpacing(4)
        from PySide6.QtWidgets import QScrollArea
        self.nav_scroll = QScrollArea()
        self.nav_scroll.setWidgetResizable(True)
        self.nav_scroll.setFrameShape(QFrame.NoFrame)
        self.nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.nav_scroll.setWidget(self.nav_area)
        sway.addWidget(self.nav_scroll, 1)   # 撑满侧栏剩余高度（关键：不能留在 sizeHint）

        # 底部：本地徽章 + 设置/关于图标
        local_badge = QLabel("🔒 本地运行 · 数据不出电脑")
        local_badge.setObjectName("LocalBadge")
        local_badge.setAlignment(Qt.AlignCenter)
        sway.addWidget(local_badge)
        sway.addSpacing(6)
        bottom = QHBoxLayout()
        bottom.setSpacing(4)
        self._bottom_btns: list[QPushButton] = []
        for page_id, tip, glyph in (("set", "设置", "settings"),
                                    ("history", "输出历史", "clock"),
                                    ("welcome", "欢迎页", "home"),
                                    ("about", "关于", "info")):
            b = QPushButton()
            b.setObjectName("NavIcon")
            b.setFixedSize(34, 30)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, pid=page_id: self.navigate(pid))
            b.setProperty("page_id", page_id)
            bottom.addWidget(b)
            self._bottom_btns.append(b)
        bottom.addStretch(1)
        sway.addLayout(bottom)

        # 内容栈
        self.stack = QStackedWidget()
        body.addWidget(self.sidebar)
        body.addWidget(self.stack, 1)

        tm = ThemeManager.instance()
        self._apply_theme_icons()

        # 延迟注册页面：先显示欢迎页（极轻），再在事件循环空闲时加载全部页面模块。
        # 启动感知速度从 ~2s 提升到 <300ms（页面模块 import 约 1.4s 在后台进行）。
        self._install_resize()
        # 退出兜底：把防抖中的配置写入落盘
        QApplication.instance().aboutToQuit.connect(Config.flush)
        # 手动拖拽缩放状态（见 mousePressEvent：startSystemResize 在部分
        # Windows 无边框半透明窗口上左右/四角不生效，故四个方向全部手动实现）
        self._resize_edges: Qt.Edges = Qt.Edges()
        self._resize_geo = None       # 按下时的窗口 geometry（QRect）
        self._resize_pos = None       # 按下时的全局鼠标位置（QPoint）
        self._nav_anim: dict[str, object] = {}   # 分组折叠动画（group → anim）

        from PySide6.QtCore import QTimer as _QTimer
        def _late_init():
            from app.ui.pages import register_pages
            register_pages(self)
            self._build_nav()
            self.navigate("welcome")
            self._late_done = True
            self._start_idle_prebuild()
        self._late_done = False
        _QTimer.singleShot(30, _late_init)

        # Ctrl+K 快速启动面板
        sc_palette = QShortcut(QKeySequence("Ctrl+K"), self)
        sc_palette.setContext(Qt.ApplicationShortcut)
        sc_palette.activated.connect(self.show_palette)

        tm.changed.connect(self._on_theme_changed)

        # 侧栏实时时钟（每秒刷新，任何页面可见）
        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._update_side_clock)
        self._update_side_clock()
        self._clock_timer.start()

    # ================================================== 导航
    def _start_idle_prebuild(self):
        """启动稳定后在空闲时段逐个预构建页面（每 400ms 一个，单个 ≤~150ms）：
        消除"快速点菜单第一次进某页卡一下"——页面早已在后台建好。"""
        from PySide6.QtCore import QTimer
        from app.ui.worker import FnWorker

        def _warm_engine():
            """后台预热 Word 转换引擎探测（COM 启动 ~1s），避免首个转换页卡顿"""
            try:
                from app.core.converters import detect_word_engine
                detect_word_engine()
            except Exception:
                pass

        self._warm_worker = FnWorker(_warm_engine)
        self._warm_worker.start()

        # 预构建排序：轻页先行，重依赖页（pymupdf/PyAV）殿后——
        # 懒加载下它们的首访 import 很重，避免空闲期一次卡 1 秒以上
        _heavy = {"ocr", "videoedit", "vtools", "videoeditor"}
        self._prebuild_iter = iter(
            [p for p in self._pages
             if p["id"] not in self._page_widgets and p["id"] not in _heavy]
            + [p for p in self._pages
               if p["id"] not in self._page_widgets and p["id"] in _heavy])
        self._prebuild_timer = QTimer(self)
        self._prebuild_timer.setInterval(400)
        self._prebuild_timer.timeout.connect(self._prebuild_step)
        self._prebuild_timer.start()

    def _prebuild_step(self):
        it = getattr(self, "_prebuild_iter", None)
        if it is None:
            if getattr(self, "_prebuild_timer", None) is not None:
                self._prebuild_timer.stop()
            return
        try:
            meta = next(it)
        except StopIteration:
            self._prebuild_iter = None
            self._prebuild_timer.stop()
            return
        pid = meta["id"]
        try:
            if pid not in self._page_widgets:
                wdg = meta["factory"]()
                if hasattr(wdg, "set_page_meta"):
                    wdg.set_page_meta(meta["icon"],
                                      meta.get("tint", ThemeManager.instance().pal["accent"]))
                self._page_widgets[pid] = wdg
                # 后台往栈里塞页面时禁止重绘：用户正在浏览的页面不受扰动
                self.stack.setUpdatesEnabled(False)
                try:
                    self.stack.addWidget(wdg)
                finally:
                    self.stack.setUpdatesEnabled(True)
        except Exception:
            # 预构建失败不致命：用户点击时 navigate 会重试并给出提示
            pass

    def _update_side_clock(self):
        import datetime as _dt
        now = _dt.datetime.now()
        week = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][now.weekday()]
        self.side_clock_date.setText(f"{now.year:04d}-{now.month:02d}-{now.day:02d}  {week}")
        self.side_clock_time.setText(now.strftime("%H:%M:%S"))

    def register(self, page_id: str, title: str, subtitle: str, group: str,
                 icon_name: str, factory, keywords: str = "", tint: str = ""):
        self._pages.append(dict(id=page_id, title=title, subtitle=subtitle,
                                group=group, icon=icon_name, factory=factory,
                                keywords=keywords, tint=tint))

    def _build_nav(self):
        self._rebuild_nav()

    def _rebuild_nav(self):
        """可重复调用：清空后重建（★ 常用 + 可折叠场景组）。
        分组唯一来源 = scenes.py SCENES（与首页场景卡一致，用户只需一张心智地图）。"""
        current = getattr(self, "_current_id", "home")
        keyword = self.search.text() if hasattr(self, "search") else ""
        # 旧导航的折叠动画全部停掉：容器即将被重建，回调里的引用会失效
        for _g, _a in list(getattr(self, "_nav_anim", {}).items()):
            try:
                _a.stop()
            except RuntimeError:
                pass
        self._nav_anim = {}
        while self.nav_lay.count():
            item = self.nav_lay.takeAt(0)
            wd = item.widget()
            if wd is not None:
                wd.deleteLater()
            elif (sub := item.layout()) is not None:
                while sub.count():
                    sub_item = sub.takeAt(0)
                    if sub_item.widget():
                        sub_item.widget().deleteLater()
        self._nav_buttons = []
        self._section_labels = []
        self._fav_nav_ids: list[str] = []
        self._build_fav_section()
        from app.ui.scenes import SCENES, nav_group_of
        meta_by = {p["id"]: p for p in self._pages}
        # 首页按钮（无分组头，置于最上）
        if "home" in meta_by:
            p = meta_by["home"]
            btn = NavButton(p["id"], p["title"], p["icon"], p["keywords"])
            btn.clicked.connect(lambda _=False, pid=p["id"]: self.navigate(pid))
            self.nav_lay.addWidget(btn)
            self._nav_buttons.append(btn)
        # 场景分组（可折叠，记忆状态）
        self._nav_group_containers: dict[str, QWidget] = {}
        self._nav_group_counts: dict[str, int] = {}
        self._nav_group_colors: dict[str, str] = {}
        raw_collapsed = Config.get("nav/collapsed", None)
        all_names = sorted(name for name, _i, _c, _d, _t in SCENES)
        if raw_collapsed is None:
            collapsed = set()   # v1.41：默认全部分组展开（用户反馈全收起找不到工具）
            Config.set("nav/collapsed", [])
        elif sorted(raw_collapsed or []) == all_names:
            # 旧版「默认全收起」被写进了配置，迁移为全展开（一次性）
            collapsed = set()
            Config.set("nav/collapsed", [])
        else:
            collapsed = set(raw_collapsed or [])
        for name, _icon, _color, _desc, tools in SCENES:
            seen: list[str] = []
            for tid in tools:
                pid = tid.split("@")[0]
                if pid in meta_by and pid not in seen:
                    seen.append(pid)
            if not seen:
                continue
            header = QPushButton(f"{name}　{len(seen)}　▾")
            header.setObjectName("NavSectionBtn")
            header.setCursor(Qt.PointingHandCursor)
            _act = "收起" if name not in collapsed else "展开"
            header.setToolTip(f"点击{_act}「{name}」分组")
            header.clicked.connect(lambda _=False, g=name: self._toggle_nav_group(g))
            header.setStyleSheet(
                f"QPushButton#NavSectionBtn{{color:{_color};font-weight:800;}}")
            self.nav_lay.addWidget(header)
            self._section_labels.append(header)
            self._nav_group_colors[name] = _color
            container = QWidget()
            cl = QVBoxLayout(container)
            cl.setContentsMargins(0, 0, 0, 2)
            cl.setSpacing(4)
            for pid in seen:
                p = meta_by[pid]
                btn = NavButton(p["id"], p["title"], p["icon"], p["keywords"])
                btn.clicked.connect(lambda _=False, x=pid: self.navigate(x))
                cl.addWidget(btn)
                self._nav_buttons.append(btn)
            cl.setContentsMargins(16, 0, 0, 4)   # 子项缩进，层级清晰
            self.nav_lay.addWidget(container)
            self._nav_group_containers[name] = container
            self._nav_group_counts[name] = len(seen)
            self._apply_nav_collapse(name, name in collapsed)
        self._update_collapse_all_btn()
        # 底部弹性空隙：导航项不足时推到一处，避免中间大片空白
        while self.nav_lay.count() > 0:
            it = self.nav_lay.itemAt(self.nav_lay.count() - 1)
            if it.spacerItem():
                self.nav_lay.takeAt(self.nav_lay.count() - 1)
            else:
                break
        self.nav_lay.addStretch(1)
        self._filter_nav(keyword)
        for b in self._nav_buttons:
            b.setChecked(b.page_id == current)

    def _toggle_nav_all(self):
        """全部收起 ⇄ 全部展开（以配置为状态源；修复旧版配置写反导致
        按钮永远无法反向、重启后导航折叠状态与所见不符的问题）"""
        from app.ui.scenes import SCENES
        groups = [name for name, _i, _c, _d, _t in SCENES
                  if name in getattr(self, "_nav_group_containers", {})]
        collapsed_cfg = set(Config.get("nav/collapsed", []) or [])
        any_open = any(g not in collapsed_cfg for g in groups)
        target_collapsed = any_open        # 有展开的组 → 全部收起；反之全部展开
        Config.set("nav/collapsed", sorted(groups) if target_collapsed else [])
        for g in groups:
            self._apply_nav_collapse(g, target_collapsed, animate=True)
        self._update_collapse_all_btn()

    def _update_collapse_all_btn(self):
        if not hasattr(self, "nav_collapse_all_btn"):
            return
        n_open = sum(1 for g in self._nav_group_containers
                     if g not in set(Config.get("nav/collapsed", []) or []))
        self.nav_collapse_all_btn.setText(
            "⊞ 展开全部分组" if n_open == 0 else "⊟ 收起全部分组")

    def _apply_nav_collapse(self, group: str, collapsed: bool, animate: bool = False):
        """折叠/展开分组。animate=True 时用 150ms 高度动画平滑过渡，
        避免导航区瞬间跳变（用户反馈的"收起展开闪一下"）。
        动画用自驱 QTimer 实现（16ms 一帧），终态确定性落定，不依赖
        QPropertyAnimation 在各平台事件循环里的驱动差异。"""
        container = self._nav_group_containers.get(group)
        if container is None:
            return
        # 若上一次动画还没走完，立即落定到最终态，防止叠加撕裂
        old = self._nav_anim.pop(group, None)
        if old is not None:
            try:
                old.stop()
            except RuntimeError:
                pass
            self._nav_anim_final(group)
        n = self._nav_group_counts.get(group, 0)
        color = self._nav_group_colors.get(group, "")
        for lab in self._section_labels:
            if lab.objectName() == "NavSectionBtn" and lab.text().startswith(group):
                caret = "▸" if collapsed else "▾"
                lab.setText(f"{group}　{n}　{caret}")
                _act2 = "展开" if collapsed else "收起"
                lab.setToolTip(f"点击{_act2}「{group}」分组")
                lab.setStyleSheet(
                    f"QPushButton#NavSectionBtn{{color:{color};font-weight:800;}}")
                break
        will_show = not collapsed
        if container.isVisible() == will_show:
            return
        if not animate:
            container.setVisible(will_show)
            return
        from PySide6.QtCore import QTimer
        if collapsed:
            start_h = container.height() or container.sizeHint().height()
            end_h = 0
            container.setVisible(False)
            container.setVisible(True)      # 动画期间保持可见，结束时再隐藏
        else:
            container.setVisible(True)
            end_h = container.sizeHint().height()
            if end_h <= 0:                  # 布局未激活时兜底：按子项行高估算
                end_h = n * 34 + 6
            start_h = 0
        state = {"t0": time.monotonic(), "start": float(start_h), "end": float(end_h)}
        timer = QTimer(self)
        timer.setInterval(16)

        def _tick():
            try:
                t = min(1.0, (time.monotonic() - state["t0"]) / 0.15)
                eased = 1.0 - (1.0 - t) ** 3          # OutCubic
                h = state["start"] + (state["end"] - state["start"]) * eased
                container.setMaximumHeight(max(1, round(h)))
                if t >= 1.0:
                    timer.stop()
                    self._nav_anim_final(group, collapse_done=collapsed)
            except RuntimeError:
                timer.stop()                           # 容器已被销毁

        timer.timeout.connect(_tick)
        self._nav_anim[group] = timer
        timer.start()

    def _nav_anim_final(self, group: str, collapse_done: bool | None = None):
        """动画终态：解除高度约束；折叠完成时隐藏容器。"""
        self._nav_anim.pop(group, None)
        try:
            container = self._nav_group_containers.get(group)
            if container is not None:
                container.setMaximumHeight(16777215)
                if collapse_done:
                    container.setVisible(False)
        except RuntimeError:
            pass   # 容器已被销毁

    def _toggle_nav_group(self, group: str):
        collapsed = set(Config.get("nav/collapsed", []) or [])
        if group in collapsed:
            collapsed.discard(group)
        else:
            collapsed.add(group)
        Config.set("nav/collapsed", sorted(collapsed))
        self._apply_nav_collapse(group, group in collapsed, animate=True)

    def _build_fav_section(self):
        """★ 常用组：仅当收藏非空时显示；位于所有分组之前"""
        from app.core import favorites
        from app.ui.scenes import visible_pages
        valid = {p["id"] for p in visible_pages(self._pages)}
        favs = favorites.clean(valid)
        if not favs:
            self._fav_nav_ids = []
            return
        meta = {p["id"]: p for p in self._pages}
        lab = QLabel("★ 常用")
        lab.setObjectName("NavSection")
        self.nav_lay.addWidget(lab)
        self._section_labels.append(lab)
        for tid in favs:
            base = tid.split("@")[0]
            m = meta.get(base)
            if not m:
                continue
            btn = NavButton(tid, m["title"], m["icon"],
                            m.get("keywords", "") + " 常用 收藏")
            btn.clicked.connect(lambda _=False, pid=tid: self.navigate(pid))
            self.nav_lay.addWidget(btn)
            self._nav_buttons.append(btn)
            self._fav_nav_ids.append(tid)

    def refresh_favorites_ui(self):
        """收藏变更后统一入口：重建导航 + 刷新首页收藏区与场景卡（若已实例化）"""
        self._rebuild_nav()
        home = self._page_widgets.get("home")
        if home is not None:
            if hasattr(home, "refresh_favorites"):
                home.refresh_favorites()
            if hasattr(home, "refresh_scenes"):
                home.refresh_scenes()

    def toggle_favorite(self, tool_id: str):
        from app.core import favorites
        from app.ui.scenes import visible_pages
        valid = {p["id"] for p in visible_pages(self._pages)}
        ids, action = favorites.toggle(tool_id, valid)
        if action == "full":
            self.toast("收藏已满 16 个，请先移出部分", "warn")
            return
        self.refresh_favorites_ui()
        home = self._page_widgets.get("home")
        if home is not None and hasattr(home, "refresh_favorites"):
            home.refresh_favorites()
        self.toast("已收藏，首页与导航已同步" if action == "added" else "已取消收藏",
                   "success" if action == "added" else "info")

    def navigate(self, page_id: str):
        base, _, tab = page_id.partition("@")
        page = next((p for p in self._pages if p["id"] == base), None)
        if not page:
            return
        # 整个切换过程阻断重绘：QStackedWidget 换页 + 侧栏显隐 + 分组展开 +
        # 导航态刷新全部在同一帧内完成，杜绝"半成品画面一闪而过"。
        # （无边框半透明窗口在 Windows 上部分更新会被直接合成上屏，中间态肉眼可见）
        self.setUpdatesEnabled(False)
        try:
            if base not in self._page_widgets:
                try:
                    w = page["factory"]()
                except Exception:
                    # 页面构造失败不能静默吞掉：否则表现为"点菜单没反应"（v1.41 教训）
                    import traceback
                    traceback.print_exc()
                    self.toast(f"「{page['title']}」页面加载失败，请重启软件；"
                               "若反复出现请反馈日志", "error")
                    return
                if hasattr(w, "set_page_meta"):
                    w.set_page_meta(page["icon"], page.get("tint", ThemeManager.instance().pal["accent"]))
                self._page_widgets[base] = w
                self.stack.addWidget(w)
            self.stack.setCurrentWidget(self._page_widgets[base])
            # 欢迎页隐藏侧栏，其他页面显示侧栏
            if base == "welcome":
                self.sidebar.setVisible(False)
            else:
                self.sidebar.setVisible(True)
            # 当前页所在导航组若被折叠则自动展开（用户点其它组不受影响）
            from app.ui.scenes import nav_group_of
            g = nav_group_of(base)
            if g != "系统" and g in getattr(self, "_nav_group_containers", {}):
                collapsed = set(Config.get("nav/collapsed", []) or [])
                if g in collapsed:
                    self._apply_nav_collapse(g, False, animate=False)
                    collapsed.discard(g)
                    Config.set("nav/collapsed", sorted(collapsed))
                    self._update_collapse_all_btn()
            if tab:
                try:
                    idx = int(tab)
                    tws = self._page_widgets[base].findChildren(QTabWidget)
                    if tws and 0 <= idx < tws[0].count():
                        tws[0].setCurrentIndex(idx)
                except (ValueError, RuntimeError):
                    pass
            self._current_id = page_id
            for b in self._nav_buttons:
                b.setChecked(b.page_id == page_id)
            pal = ThemeManager.instance().pal
            for b in self._bottom_btns:
                active = b.property("page_id") == page_id
                b.setProperty("active", active)
                b.style().unpolish(b)
                b.style().polish(b)
                b.setIcon(icons.icon({"set": "settings", "history": "clock", "welcome": "home"}.get(b.property("page_id"), "info"),
                                     pal["accent"] if active else pal["text_sub"], 16))
            self.tb_title.setText(f"{page['title']} · 文档百宝箱")
            if base != "home":
                Config.add_recent(page_id)
                Config.bump("stat/nav_used")
                Config.bump_tool(base)
            self._refresh_home_recents()
        finally:
            self.setUpdatesEnabled(True)
            self.update()   # 完整状态一次性重绘，避免中间态被合成上屏

    def _refresh_home_recents(self):
        w = self._page_widgets.get("home")
        if w and hasattr(w, "refresh_recents"):
            w.refresh_recents()

    def _filter_nav(self, text: str):
        q = text.strip().lower()
        hits: dict[str, bool] = {}
        for b in self._nav_buttons:
            hit = not q or q in b.keywords
            b.setVisible(hit)
            hits[b.page_id] = hit
        # 分组可见性：搜索时显示有命中的组（强制展开），无搜索时遵循折叠状态
        from app.ui.scenes import SCENES, nav_group_of
        groups_hit: dict[str, bool] = {}
        page_group: dict[str, str] = {}
        for name, _i, _c, _d, tools in SCENES:
            for tid in tools:
                page_group[tid.split("@")[0]] = name
        for b in self._nav_buttons:
            g = page_group.get(b.page_id, "")
            if g:
                groups_hit[g] = groups_hit.get(g, False) or hits.get(b.page_id, False)
        searching = bool(q)
        collapsed_cfg = set(Config.get("nav/collapsed", []) or [])
        for lab in self._section_labels:
            if lab.objectName() != "NavSectionBtn":
                continue
            g = lab.text().split("　")[0]
            lab.setVisible(groups_hit.get(g, False))
            if searching and groups_hit.get(g):
                self._apply_nav_collapse(g, False)
        for g, container in getattr(self, "_nav_group_containers", {}).items():
            if searching:
                container.setVisible(groups_hit.get(g, False))
            else:
                # 清空搜索后：统一恢复用户配置的折叠状态
                #（搜索期间有的组被强制展开、有的被过滤隐藏）
                self._apply_nav_collapse(g, g in collapsed_cfg)

    def _toggle_theme(self):
        tm = ThemeManager.instance()
        tm.set_mode("dark" if not tm.is_dark() else "light")
        self._apply_theme()
        Config.set("ui/theme", tm.mode)

    def _apply_theme(self):
        tm = ThemeManager.instance()
        # 先清空再设新值：实测 Qt 对"清空→重设"有增量优化路径，
        # 直接 setStyleSheet(新值) 反而在 6000+ 控件下慢 3 倍（1.3s→3.9s）。
        QApplication.instance().setStyleSheet("")
        tm.apply(QApplication.instance())
        self._apply_theme_icons()

    def _on_theme_changed(self):
        self._apply_theme_icons()

    def _apply_theme_icons(self):
        pal = ThemeManager.instance().pal
        self.btn_min.setIcon(icons.icon("min", pal["text_sub"], 14))
        self.btn_max.setIcon(icons.icon("max" if not self.isMaximized() else "restore",
                                        pal["text_sub"], 14))
        self.btn_close.setIcon(icons.icon("close", pal["text_sub"], 14))
        self.btn_theme.setIcon(icons.icon("moon" if not pal["is_dark"] else "sun",
                                          pal["text_sub"], 15))
        for b in self._nav_buttons:
            b._refresh_icon(b.isChecked())
        for b in getattr(self, "_bottom_btns", []):
            b.setIcon(icons.icon({"set": "settings", "history": "clock", "welcome": "home"}.get(b.property("page_id"), "info"),
                                 pal["text_sub"], 16))
        if getattr(self, "_brand_pixmap", None) is None:
            from app.ui.appicon import brand_pixmap
            self._brand_pixmap = brand_pixmap(38)
            self.brand_icon.setPixmap(self._brand_pixmap)
            self.tb_icon.setPixmap(self._brand_pixmap)
            self.setWindowIcon(icons.qr_icon(pal["accent"], 64))
        # 搜索框放大镜图标
        if not getattr(self, "_search_icon_added", False):
            self._search_icon_added = True
            self._search_action = self.search.addAction(
                icons.icon("search", pal["text_dim"], 15), QLineEdit.LeadingPosition)

    # ================================================== Toast
    def toast(self, text: str, tone: str = "info"):
        if self._toast:
            self._toast.fade_out_and_close()
            self._toast = None
        t = Toast(text, tone, self)
        self._toast = t
        t.adjustSize()
        x = self.sidebar.width() + (self.width() - self.sidebar.width() - t.width()) // 2
        y = 52
        t.move(x, y)
        t.popup()
        self._toast_timer.start(3200 if tone != "error" else 5000)

    def _hide_toast(self):
        if self._toast:
            self._toast.fade_out_and_close()
            self._toast = None

    # ================================================== 无边框窗口行为
    def _toggle_max(self):
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()

    def paintEvent(self, ev):
        super().paintEvent(ev)

    def _update_frame_state(self):
        maximized = self.isMaximized()
        self.frame.setProperty("maximized", maximized)
        self.frame.style().unpolish(self.frame)
        self.frame.style().polish(self.frame)

    def showMaximized(self):
        super().showMaximized()
        self.layout().setContentsMargins(0, 0, 0, 0)
        self._update_frame_state()

    def showNormal(self):
        super().showNormal()
        self.layout().setContentsMargins(14, 14, 14, 14)
        self._update_frame_state()

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == e.Type.WindowStateChange:
            if self.isMaximized():
                self.layout().setContentsMargins(0, 0, 0, 0)
            else:
                self.layout().setContentsMargins(14, 14, 14, 14)
            self._update_frame_state()
            self.btn_max.setIcon(icons.icon("max" if not self.isMaximized() else "restore",
                                            ThemeManager.instance().pal["text_sub"], 14))

    def _is_on_titlebar(self, pos: QPoint) -> bool:
        """点是否落在标题栏空白区（排除右侧窗口按钮）——用于拖动与双击切换。

        用几何坐标判断而非 childAt()：点在标题文字/图标上时 childAt() 返回的是
        TitleBarLabel 等子控件，旧判断 `childAt(pos) is titlebar` 会漏判，导致
        双击标题文字无法最大化/还原（用户反馈"双击能全屏但退不出来"）。
        """
        p = pos.toPoint() if hasattr(pos, "toPoint") else QPoint(pos)
        if not self.titlebar.geometry().contains(p):
            return False
        # 窗口按钮区域不参与拖动/双击切换
        for b in (self.btn_theme, self.btn_min, self.btn_max, self.btn_close):
            # rect() 是按钮自身坐标系（0,0 起），与 mapFrom(self, p) 配套；
            # 若用 geometry()（相对 titlebar 的 1156,4,...）则永远匹配不上。
            if b.rect().adjusted(-4, -4, 4, 4).contains(b.mapFrom(self, p)):
                return False
        return True

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and not self.isMaximized():
            edges = self._edges_at(e.position().toPoint())
            if edges:
                # 手动拖拽缩放：不依赖 startSystemResize（它在部分 Windows 上
                # 只对上下边缘生效，左右/四角拖不动），手动实现四个方向全部可靠
                self._resize_edges = edges
                self._resize_geo = QRect(self.geometry())
                self._resize_pos = e.globalPosition().toPoint()
                return
            if self._is_on_titlebar(e.position()):
                self.windowHandle().startSystemMove()
                return
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if self._resize_edges:
            self._resize_edges = Qt.Edges()
            self._resize_geo = None
            self._resize_pos = None
        super().mouseReleaseEvent(e)

    def _apply_manual_resize(self, gp: QPoint):
        """按当前鼠标全局位置相对按下点的位移，调整对应边缘/角"""
        edges = self._resize_edges
        d = gp - self._resize_pos
        g = QRect(self._resize_geo)
        min_w = self.minimumWidth() or self.minimumSizeHint().width()
        min_h = self.minimumHeight() or self.minimumSizeHint().height()
        if edges & Qt.Edge.LeftEdge:
            # 向右拖不能窄于最小宽度（左边不超过右边界-最小宽）
            g.setLeft(min(g.left() + d.x(), g.right() - min_w + 1))
        elif edges & Qt.Edge.RightEdge:
            g.setRight(max(g.right() + d.x(), g.left() + min_w - 1))
        if edges & Qt.Edge.TopEdge:
            # 向上拖增高；向下拖收矮时不小于最小高度（top 不得越过 bottom-min_h）
            g.setTop(min(g.top() + d.y(), g.bottom() - min_h + 1))
        elif edges & Qt.Edge.BottomEdge:
            g.setBottom(max(g.bottom() + d.y(), g.top() + min_h - 1))
        self.setGeometry(g)

    def mouseDoubleClickEvent(self, e):
        if self._is_on_titlebar(e.position()):
            self._toggle_max()
            return
        super().mouseDoubleClickEvent(e)

    def _child_of(self, pos: QPoint):
        return self.childAt(pos)

    def _edges_at(self, pos: QPoint) -> Qt.Edges:
        if self.isMaximized():
            return Qt.Edges()
        r = self.rect()
        # 正常态窗口四周有 14px 透明阴影边，可见边框内缩 14px：
        # 热区必须覆盖整个透明带 + 可见边框内 6px，否则用户抓不到边缘
        lay = self.layout()
        m = RESIZE_MARGIN + (lay.contentsMargins().left() if lay else 0)
        edges = Qt.Edges()
        if pos.x() <= m:
            edges |= Qt.Edge.LeftEdge
        if pos.x() >= r.width() - m:
            edges |= Qt.Edge.RightEdge
        if pos.y() <= m:
            edges |= Qt.Edge.TopEdge
        if pos.y() >= r.height() - m:
            edges |= Qt.Edge.BottomEdge
        return edges

    def _install_resize(self):
        self.setMouseTracking(True)
        for child in self.findChildren(QWidget):
            child.setMouseTracking(True)

    @staticmethod
    def _resize_cursor_for(edges: Qt.Edges):
        E = Qt.Edge
        if edges == E.LeftEdge or edges == E.RightEdge:
            return Qt.SizeHorCursor
        if edges == E.TopEdge or edges == E.BottomEdge:
            return Qt.SizeVerCursor
        if edges == (E.TopEdge | E.LeftEdge) or edges == (E.BottomEdge | E.RightEdge):
            return Qt.SizeFDiagCursor
        if edges == (E.TopEdge | E.RightEdge) or edges == (E.BottomEdge | E.LeftEdge):
            return Qt.SizeBDiagCursor
        return None

    def mouseMoveEvent(self, e):
        # 拖拽缩放中：按全局位移更新窗口尺寸（鼠标被隐式捕获，出窗也持续收到移动）
        if self._resize_edges:
            if self.isMaximized():          # 拖拽中窗口被最大化 → 取消
                self._resize_edges = Qt.Edges()
                self._resize_geo = None
                self._resize_pos = None
            else:
                self._apply_manual_resize(e.globalPosition().toPoint())
                return
        if not self.isMaximized():
            cur = self._resize_cursor_for(self._edges_at(e.position().toPoint()))
            if cur is not None:
                self.setCursor(cur)
                super().mouseMoveEvent(e)
                return
        self.setCursor(Qt.ArrowCursor)
        super().mouseMoveEvent(e)

    # ================================================== 冒烟测试支持
    def smoke_visit_all(self):
        for p in self._pages:
            self.navigate(p["id"])
            QApplication.processEvents()
            import time
            t0 = time.time()
            while time.time() - t0 < 0.18:
                QApplication.processEvents()

    def showEvent(self, e):
        super().showEvent(e)
        self._register_hotkey()

    def _register_hotkey(self):
        """注册全局截图热键 Ctrl+Alt+A（Windows）"""
        if getattr(self, "_hotkey_ok", None) is not None:
            return
        if sys.platform != "win32":
            self._hotkey_ok = False
            return
        try:
            import ctypes
            from ctypes import wintypes
            self._hotkey_filter = _HotkeyFilter()
            QApplication.instance().installNativeEventFilter(self._hotkey_filter)
            self._hotkey_filter.fired.connect(self.start_screenshot)
            hwnd = wintypes.HWND(int(self.winId()))
            MOD_CONTROL_ALT_NOREPEAT = 0x2 | 0x1 | 0x4000
            ok = bool(ctypes.windll.user32.RegisterHotKey(hwnd, 0xDC01, MOD_CONTROL_ALT_NOREPEAT, ord("A")))
            self._hotkey_ok = ok
            self._hotkey_id = 0xDC01
        except Exception:
            self._hotkey_ok = False

    def start_screenshot(self, on_done=None):
        """全局入口：开始框选截图，结束后恢复窗口。
        关键：主窗隐藏期间必须关闭 Qt 的“最后窗口关闭即退出”，否则应用会直接退出。"""
        from app.ui import screenshot as _ss
        app = QApplication.instance()
        was_visible = self.isVisible() and not self.isMinimized()
        prev_quit_on_last = app.quitOnLastWindowClosed()
        app.setQuitOnLastWindowClosed(False)
        if was_visible:
            self.hide()

        def _done(msg: str):
            app.setQuitOnLastWindowClosed(prev_quit_on_last)
            if was_visible:
                self.show()
                self.raise_()
                self.activateWindow()
            if on_done is not None:
                on_done(msg)
            elif msg:
                self.toast(msg, "success")

        _ss.start_screenshot(_done, hide_widget=None)

    def _shot_done(self, msg: str):
        if msg:
            self.toast(msg, "success" if not msg.startswith(("保存失败",)) else "error")

    def show_palette(self):
        """Ctrl+K 快速启动：按名称/拼音/关键词过滤并直达工具"""
        if self._palette is None:
            self._palette = CommandPalette(self)
        self._palette.open_centered()

    def closeEvent(self, e):
        # 导出防误关：视频剪辑导出进行中弹确认
        ve = self._page_widgets.get("videoedit")
        if ve is not None and getattr(ve, "_exporting", False):
            r = QMessageBox.question(self, "导出进行中",
                                     "视频正在导出，关闭将中断导出（不会产生半成品文件）。确定要关闭吗？")
            if r != QMessageBox.StandardButton.Yes:
                e.ignore()
                return
        if ve is not None:
            try:
                ve._stop_decode_worker()   # 收尾后台解码线程
            except Exception:
                pass
        from app.core.config import Config
        if getattr(self, "_hotkey_ok", False):
            try:
                import ctypes
                ctypes.windll.user32.UnregisterHotKey(int(self.winId()), 0xDC01)
            except Exception:
                pass
        Config.s().sync()
        super().closeEvent(e)
