# -*- coding: utf-8 -*-
"""主题系统：浅色/深色/跟随系统 + 4 套主题色，输出整套 QSS。
按钮指示器等图标以 SVG 缓存文件方式注入样式表，无需外部资源。"""
import os

from PySide6.QtCore import QObject, Signal

ACCENTS = {
    "blue": {"light": "#2E6BE6", "dark": "#5B8FF0"},
    "green": {"light": "#159957", "dark": "#34C383"},
    "violet": {"light": "#7B5BE6", "dark": "#9B82F5"},
    "orange": {"light": "#E8611C", "dark": "#F57D3A"},
}
ACCENT_COLORS = {k: v["light"] for k, v in ACCENTS.items()}
ACCENT_NAMES = {"blue": "科技蓝", "green": "翡翠绿", "violet": "优雅紫", "orange": "活力橙"}


def _mix(c1: str, c2: str, ratio: float) -> str:
    """c1 向 c2 混合 ratio (0~1)"""
    a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
    r = tuple(round(a[i] + (b[i] - a[i]) * ratio) for i in range(3))
    return "#%02X%02X%02X" % r


def _alpha(hex_color: str, a: float) -> str:
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (1, 3, 5))
    return f"rgba({r},{g},{b},{a})"


LIGHT = {
    "is_dark": False,
    "bg": "#F2F4F8", "sidebar": "#FBFCFE", "card": "#FFFFFF", "card_hover": "#F7F9FC",
    "border": "#E4E8EF", "border_strong": "#C9D0DB",
    "text": "#1F2329", "text_sub": "#5F6673", "text_dim": "#9AA1AC",
    "accent": "#2E6BE6", "accent_hover": "#275DCB", "accent_press": "#2150B4",
    "accent_tint": "#EAF1FE", "accent_text": "#FFFFFF",
    "success": "#16A34A", "warn": "#D97706", "danger": "#E5484D",
    "success_tint": "#E8F7EE", "warn_tint": "#FDF3E3", "danger_tint": "#FDECEC",
    "shadow": "rgba(23,32,55,70)", "tooltip_bg": "#2A2F3A", "tooltip_text": "#F2F4F8",
    "chip_bg": "#F1F3F7",
}

DARK = {
    "is_dark": True,
    "bg": "#15171C", "sidebar": "#1B1E24", "card": "#20242B", "card_hover": "#262B34",
    "border": "#2C313A", "border_strong": "#3A404C",
    "text": "#E7EAF0", "text_sub": "#9AA3B2", "text_dim": "#626B7A",
    "accent": "#5B8FF0", "accent_hover": "#6E9DF3", "accent_press": "#4A7BD9",
    "accent_tint": "#263248", "accent_text": "#FFFFFF",
    "success": "#34C383", "warn": "#E8A33D", "danger": "#F0656A",
    "success_tint": "#1E3329", "warn_tint": "#352B1C", "danger_tint": "#3A2224",
    "shadow": "rgba(0,0,0,140)", "tooltip_bg": "#31363F", "tooltip_text": "#E7EAF0",
    "chip_bg": "#262B33",
}

FONT = 'font-family:"Microsoft YaHei UI","Microsoft YaHei","PingFang SC",sans-serif;'
MONO = 'font-family:"Cascadia Mono",Consolas,"Courier New",monospace;'


class ThemeManager(QObject):
    """主题单例；任何界面可通过 ThemeManager.instance() 读取当前调色板"""
    _inst: "ThemeManager | None" = None
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.mode = "auto"      # auto / light / dark
        self.accent_id = "blue"
        self._pal: dict = dict(LIGHT)
        # 构造期即完成派生键计算：任何控件在 apply() 之前绘制也不会缺键
        # （曾因 hero_top 缺失导致 HeroCard 首绘 KeyError、整窗绘制损坏）
        m = self.resolve_mode()
        acc = ACCENTS.get(self.accent_id, ACCENTS["blue"])[m]
        self._derive(self._pal, acc, m)

    @classmethod
    def instance(cls) -> "ThemeManager":
        if cls._inst is None:
            cls._inst = ThemeManager()
        return cls._inst

    # ---------- 解析 ----------
    def resolve_mode(self) -> str:
        if self.mode in ("light", "dark"):
            return self.mode
        return "dark" if _system_prefers_dark() else "light"

    @property
    def pal(self) -> dict:
        return self._pal

    def is_dark(self) -> bool:
        return self._pal["is_dark"]

    def svg_dir(self) -> str:
        from app.core.config import data_dir
        d = os.path.join(data_dir(), "cache", "svg")
        os.makedirs(d, exist_ok=True)
        return d

    # ---------- 应用 ----------
    def _derive(self, base: dict, acc: str, m: str):
        """从主色派生全部过渡色（构造期与 apply 共用）"""
        base["accent"] = acc
        base["accent_hover"] = _mix(acc, "#000000" if m == "light" else "#FFFFFF", 0.12)
        base["accent_press"] = _mix(acc, "#000000" if m == "light" else "#FFFFFF", 0.24)
        base["accent_tint"] = _mix(base["card"], acc, 0.10)
        # 渐变与层次
        light = m == "light"
        base["grad_top"] = _mix(acc, "#FFFFFF", 0.22 if light else 0.14)
        base["grad_hover_top"] = _mix(acc, "#FFFFFF", 0.34 if light else 0.24)
        base["bg_top"] = _mix(base["bg"], "#FFFFFF" if light else "#232838", 0.5)
        base["sidebar_top"] = _mix(base["sidebar"], "#FFFFFF" if light else "#242A38", 0.4)
        # Hero 横幅：浅色用亮渐变，深色用深邃渐变保证白字对比度
        if light:
            base["hero_top"] = _mix(acc, "#FFFFFF", 0.10)
            base["hero_bottom"] = _mix(acc, "#000000", 0.18)
        else:
            base["hero_top"] = _mix(acc, "#0A1024", 0.35)
            base["hero_bottom"] = _mix(acc, "#0A1024", 0.62)

    def apply(self, app):
        m = self.resolve_mode()
        base = dict(DARK if m == "dark" else LIGHT)
        acc = ACCENTS.get(self.accent_id, ACCENTS["blue"])[m]
        self._derive(base, acc, m)
        self._pal = base
        self._write_svgs()
        app.setStyleSheet(build_qss(base))
        # 仅继承自 QWidget{color} 规则的文本在切换主题时 palette 不自动更新，
        # 会滞留旧色变"暗底暗字"，需要手动重抛光。
        # 性能：逛完所有页面后 allWidgets() 可达 6000+，逐个 unpolish/polish
        # 要 500ms+；而 setStyleSheet 本身已让所有控件重绘，这里只需补那些
        # 设置了「动态属性/自定义 QSS」且当前可见的控件——其余控件在下次
        # 显示时 Qt 会自动按新样式表抛光，无需现在遍历。
        from PySide6.QtWidgets import QWidget
        for wdg in app.topLevelWidgets():
            if wdg.isHidden():
                continue
            stack = [wdg]
            while stack:
                cur = stack.pop()
                if cur.isHidden():
                    continue
                # 只在有动态属性时才手动补抛光（样式表靠它切换 color 等）
                if cur.dynamicPropertyNames():
                    try:
                        cur.style().unpolish(cur)
                        cur.style().polish(cur)
                        cur.update()
                    except Exception:
                        pass
                stack.extend(cur.findChildren(QWidget, options=__import__(
                    "PySide6.QtCore", fromlist=["Qt"]).Qt.FindDirectChildrenOnly))
        self.changed.emit()

    def set_mode(self, mode: str):
        self.mode = mode
        from app.core.config import Config
        Config.set("ui/theme", mode)

    def set_accent(self, accent_id: str):
        self.accent_id = accent_id
        from app.core.config import Config
        Config.set("ui/accent", accent_id)

    # ---------- SVG 指示器 ----------
    def _write_svgs(self):
        d = self.svg_dir()
        p = self._pal
        svgs = {
            "check.svg": f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M3 8.5 6.6 12 13 4.6" fill="none" stroke="white" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
            "check-accent.svg": f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M3 8.5 6.6 12 13 4.6" fill="none" stroke="{p["accent"]}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
            "chev-down.svg": f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M4 6.2 8 10.2 12 6.2" fill="none" stroke="{p["text_sub"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
            "chev-up.svg": f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M4 9.8 8 5.8 12 9.8" fill="none" stroke="{p["text_sub"]}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>',
            "radio.svg": f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><circle cx="8" cy="8" r="3.2" fill="{p["accent"]}"/></svg>',
            "close-x.svg": f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M4.5 4.5 11.5 11.5 M11.5 4.5 4.5 11.5" stroke="{p["text_sub"]}" stroke-width="1.6" stroke-linecap="round"/></svg>',
        }
        self.svg_paths = {}
        for name, content in svgs.items():
            path = os.path.join(d, name).replace("\\", "/")
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
            self.svg_paths[name] = path


def _system_prefers_dark() -> bool:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            v, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
            return v == 0
    except Exception:
        return False


def build_qss(p: dict) -> str:
    svg = getattr(ThemeManager.instance(), "svg_paths", {})
    check = svg.get("check.svg", "")
    chev_d = svg.get("chev-down.svg", "")
    chev_u = svg.get("chev-up.svg", "")
    radio = svg.get("radio.svg", "")

    return f"""
* {{ outline: none; }}
QWidget {{ {FONT} font-size: 14px; color: {p['text']}; }}
QMainWindow, QDialog {{ background: {p['bg']}; }}
QToolTip {{ background: {p['tooltip_bg']}; color: {p['tooltip_text']}; border: none;
  padding: 6px 10px; border-radius: 6px; }}

/* ---------- 根容器 ---------- */
#RootFrame {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
   stop:0 {p['bg_top']}, stop:1 {p['bg']}); border: 1px solid {p['border']}; border-radius: 12px; }}
#RootFrame[maximized="true"] {{ border-radius: 0px; }}
#TitleBar {{ background: transparent; }}
#TitleBarLabel {{ color: {p['text_sub']}; font-size: 12.5px; font-weight: 600; }}
#WinBtn {{ background: transparent; border: none; border-radius: 0px; color: {p['text_sub']}; }}
#WinBtn:hover {{ background: {p['chip_bg']}; color: {p['text']}; }}
#WinBtn[danger="true"]:hover {{ background: #E5484D; color: white; }}

/* ---------- 侧边栏 ---------- */
#SideBar {{ background: {p['sidebar']}; border-right: 1px solid {p['border']}; }}
#BrandTile {{ background: qlineargradient(x1:0,y1:0,x2:1,y2:1,
   stop:0 {p['accent']}, stop:1 {p['accent_press']}); border-radius: 10px; }}
#BrandName {{ font-size: 15px; font-weight: 700; }}
#BrandVer {{ color: {p['text_dim']}; font-size: 11px; }}
#LocalBadge {{ color: {p['success']}; background: {p['success_tint']};
  border-radius: 8px; padding: 3px 10px; font-size: 11px; font-weight: 600; }}
#NavSearch {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 8px;
  padding: 6px 10px 6px 30px; color: {p['text']}; }}
#NavSearch:focus {{ border: 1px solid {p['accent']}; }}
#SideClock {{ background: {p['accent_tint']}; border-radius: 10px; }}
#SideClockDate {{ color: {p['text_sub']}; font-size: 12.5px; font-weight: 600; }}
#SideClockTime {{ color: {p['accent']}; font-family: 'Cascadia Mono',Consolas,monospace;
  font-size: 22px; font-weight: 800; letter-spacing: 1px; }}
#NavSection {{ color: {p['text_dim']}; font-size: 11px; font-weight: 700; padding: 7px 14px 2px; }}
#NavSectionBtn {{ text-align: left; background: transparent; border: none;
                 font-size: 14px; font-weight: 800; padding: 9px 12px 5px; letter-spacing: 0.5px; }}
#NavSectionBtn:hover {{ background: {p['chip_bg']}; border-radius: 8px; }}
#NavCollapseAll {{ background: transparent; border: none; color: {p['text_dim']};
                   font-size: 12.5px; padding: 4px 12px; text-align: left; }}
#NavCollapseAll:hover {{ color: {p['accent']}; background: {p['chip_bg']}; border-radius: 6px; }}
#NavItem {{ background: transparent; border: 3px solid transparent; border-radius: 8px;
  color: {p['text_sub']}; padding: 4px 8px 4px 9px; text-align: left; font-size: 12.5px; }}
#NavItem:hover {{ background: {p['chip_bg']}; color: {p['text']}; }}
#NavItem:checked {{ background: {p['accent_tint']}; color: {p['accent']};
  font-weight: 600; border-left: 3px solid {p['accent']}; padding-left: 9px; }}
#NavIcon[active="true"] {{ background: {p['accent_tint']}; color: {p['accent']}; }}

/* ---------- 卡片与排版 ---------- */
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
#PageTitle {{ font-size: 22px; font-weight: 700; }}
#PageSub {{ color: {p['text_sub']}; font-size: 12.5px; }}
#Card {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 14px; }}
#CardTitle {{ font-size: 14px; font-weight: 700; }}
#CardDesc {{ color: {p['text_sub']}; font-size: 12.5px; }}
#HintLabel {{ color: {p['text_dim']}; font-size: 12.5px; }}
#BigLabel {{ font-size: 20px; font-weight: 700; {MONO} }}
#Mono {{ {MONO} }}

/* ---------- 输入控件 ---------- */
QLineEdit, QPlainTextEdit, QTextEdit, QSpinBox, QDoubleSpinBox {{
  background: {p['card']}; border: 1px solid {p['border']}; border-radius: 8px;
  padding: 7px 10px; color: {p['text']}; selection-background-color: {p['accent']};
  selection-color: white; }}
QPlainTextEdit, QTextEdit {{ padding: 9px 11px; }}
QLineEdit:hover, QPlainTextEdit:hover, QTextEdit:hover {{
  border: 1px solid {p['border_strong']}; }}
QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QSpinBox:focus {{
  border: 1px solid {p['accent']}; }}
QLineEdit[readonly="true"] {{ background: {p['chip_bg']}; color: {p['text']}; }}
QLineEdit[error="true"] {{ border: 1px solid {p['danger']}; }}
QLineEdit[error="true"]:focus {{ border: 1px solid {p['danger']}; }}
QLineEdit:disabled, QPlainTextEdit:disabled, QTextEdit:disabled {{
  background: {p['chip_bg']}; color: {p['text_dim']}; }}
QLineEdit::placeholder, QPlainTextEdit::placeholder {{
  color: {p['text_dim']}; }}

/* ---------- 树/表格视图（输出历史等；避免深色模式下白底刺眼） ---------- */
QTreeWidget, QTreeView, QTableWidget, QTableView {{
  background: {p['card']}; alternate-background-color: {p['card_hover']};
  border: 1px solid {p['border']}; border-radius: 8px; color: {p['text']}; }}
QTreeWidget::item, QTreeView::item {{ padding: 3px 2px; }}
QTreeWidget::item:selected, QTreeView::item:selected,
QTableWidget::item:selected, QTableView::item:selected {{
  background: {p['accent_tint']}; color: {p['text']}; }}
QTreeWidget::item:hover, QTreeView::item:hover {{ background: {p['card_hover']}; }}
QHeaderView {{ background: transparent; border: none; }}
QHeaderView::section {{
  background: {p['chip_bg']}; color: {p['text_sub']}; padding: 5px 8px;
  border: none; border-right: 1px solid {p['border']}; }}

/* ---------- 空态引导 ---------- */
#EmptyIcon {{ font-size: 40px; background: transparent; }}
#EmptyTitle {{ color: {p['text_sub']}; font-size: 14px; font-weight: 700;
  background: transparent; }}
#EmptyHint {{ color: {p['text_dim']}; font-size: 12px; background: transparent; }}
QComboBox {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 8px;
  padding: 6px 10px; color: {p['text']}; }}
QComboBox:hover {{ border-color: {p['border_strong']}; }}
QComboBox:focus {{ border: 1px solid {p['accent']}; }}
QComboBox::drop-down {{ border: none; width: 26px; }}
QComboBox::down-arrow {{ image: url({chev_d}); width: 14px; height: 14px; margin-right: 4px; }}
QComboBox QAbstractItemView {{ background: {p['card']}; border: 1px solid {p['border']};
  border-radius: 8px; padding: 4px; selection-background-color: {p['accent_tint']};
  selection-color: {p['accent']}; outline: none; }}

QCheckBox, QRadioButton {{ spacing: 8px; color: {p['text']}; }}
QCheckBox::indicator, QRadioButton::indicator {{ width: 17px; height: 17px; border-radius: 5px;
  border: 1.5px solid {p['border_strong']}; background: {p['card']}; }}
QCheckBox::indicator:hover, QRadioButton::indicator:hover {{
  border-color: {p['accent']}; background: {p['accent_tint']}; }}
QCheckBox::indicator:checked {{ border-color: {p['accent']}; background: {p['accent']};
  image: url({check}); }}
QCheckBox::indicator:indeterminate {{ border-color: {p['accent']}; background: {p['accent_tint']}; }}
QRadioButton::indicator {{ border-radius: 9px; }}
QRadioButton::indicator:checked {{ border: 5px solid {p['accent']}; background: {p['card']};
  image: none; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {p['text_dim']}; }}

QSlider::groove:horizontal {{ height: 5px; border-radius: 2px; background: {p['chip_bg']}; }}
QSlider::sub-page:horizontal {{ background: {p['accent']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 16px; height: 16px; margin: -6px 0;
  border-radius: 8px; background: white; border: 2px solid {p['accent']}; }}
QSlider::handle:horizontal:hover {{ background: {p['accent_tint']}; }}

/* ---------- 按钮 ---------- */
QPushButton {{ background: {p['card']}; border: 1px solid {p['border_strong']};
  border-radius: 8px; padding: 7px 16px; color: {p['text']}; font-weight: 600; }}
QPushButton:hover {{ background: {p['card_hover']}; border-color: {p['accent']};
  color: {p['accent']}; }}
QPushButton:pressed {{ background: {p['chip_bg']}; }}
QPushButton:disabled {{ color: {p['text_dim']}; border-color: {p['border']};
  background: {p['card']}; }}
QPushButton#Primary {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
  stop:0 {p['grad_top']}, stop:1 {p['accent']}); border: none; color: {p['accent_text']};
  padding: 8px 24px; border-radius: 9px; }}
QPushButton#Primary:hover {{ background: qlineargradient(x1:0,y1:0,x2:0,y2:1,
  stop:0 {p['grad_hover_top']}, stop:1 {p['accent_hover']}); }}
QPushButton#Primary:pressed {{ background: {p['accent_press']}; }}
QPushButton#Primary:disabled {{ background: {p['border']}; color: {p['card']}; }}
QPushButton#Danger {{ background: transparent; border: 1px solid {p['danger']};
  color: {p['danger']}; }}
QPushButton#Danger:hover {{ background: {p['danger_tint']}; }}
QPushButton#Soft {{ background: {p['accent_tint']}; border: 1px solid transparent;
  color: {p['accent']}; font-weight: 600; padding: 7px 18px; border-radius: 9px; }}
QPushButton#Soft:hover {{ background: {p['accent']}; color: {p['accent_text']}; }}
QPushButton#Soft:pressed {{ background: {p['accent_press']}; color: {p['accent_text']}; }}
QPushButton#Soft:disabled {{ background: {p['chip_bg']}; color: {p['text_dim']}; }}
QPushButton#Ghost {{ background: transparent; border: 1px solid {p['border_strong']};
  color: {p['text_sub']}; font-weight: 500; padding: 7px 16px; border-radius: 9px; }}
QPushButton#Ghost:hover {{ background: {p['chip_bg']}; color: {p['accent']};
  border-color: {p['accent']}; }}
QPushButton#IconBtn {{ background: transparent; border: none; border-radius: 6px;
  padding: 5px; }}
QPushButton#IconBtn:hover {{ background: {p['chip_bg']}; }}
QPushButton#NavIcon {{ background: transparent; border: none; border-radius: 8px;
  color: {p['text_sub']}; padding: 6px; }}
QPushButton#NavIcon:hover {{ background: {p['chip_bg']}; }}

/* ---------- 列表 / 拖放区 ---------- */
#DropArea {{ border: 1.6px dashed {p['border_strong']}; border-radius: 12px;
  background: {p['card']}; }}
#DropArea[drag="true"] {{ border: 1.6px dashed {p['accent']};
  background: {p['accent_tint']}; }}
#DropHint {{ color: {p['text_dim']}; font-size: 12.5px; }}
QListWidget {{ background: transparent; border: none; }}
#FileRow {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 9px; }}
#FileRow[selected="true"] {{ border-color: {p['accent']}; }}
#FileName {{ font-weight: 600; }}
#FileSize {{ color: {p['text_dim']}; font-size: 12.5px; }}

/* ---------- 状态徽标 ---------- */
#Chip {{ border-radius: 9px; padding: 2px 10px; font-size: 12.5px; font-weight: 600; }}
#Chip[tone="pending"] {{ background: {p['chip_bg']}; color: {p['text_sub']}; }}
#Chip[tone="working"] {{ background: {p['accent_tint']}; color: {p['accent']}; }}
#Chip[tone="ok"] {{ background: {p['success_tint']}; color: {p['success']}; }}
#Chip[tone="fail"] {{ background: {p['danger_tint']}; color: {p['danger']}; }}
#Chip[tone="warn"] {{ background: {p['warn_tint']}; color: {p['warn']}; }}
#Chip[tone="info"] {{ background: {p['accent_tint']}; color: {p['accent']}; }}

/* ---------- 标签页 ---------- */
QTabWidget::pane {{ border: none; border-top: 1px solid {p['border']}; top: -1px; }}
QTabBar::tab {{ background: transparent; color: {p['text_sub']}; padding: 7px 16px;
  margin-right: 4px; border-radius: 8px; font-weight: 600; }}
QTabBar::tab:hover {{ background: {p['chip_bg']}; color: {p['text']}; }}
QTabBar::tab:selected {{ background: {p['accent_tint']}; color: {p['accent']}; }}

/* ---------- 滚动条 ---------- */
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {p['border_strong']}; border-radius: 4px;
  min-height: 32px; }}
QScrollBar::handle:vertical:hover {{ background: {p['text_dim']}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {p['border_strong']}; border-radius: 4px;
  min-width: 32px; }}
QScrollBar::handle:horizontal:hover {{ background: {p['text_dim']}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{ background: transparent; }}

/* ---------- 进度 ---------- */
#BusyTrack {{ background: {p['chip_bg']}; border-radius: 3px; }}

/* ---------- 场景 chip / 收藏 chip（首页） ---------- */
#SceneChip, #FavChip {{ background: {p['card']}; border: 1px solid {p['border']};
  border-radius: 10px; }}
#SceneChip:hover, #FavChip:hover {{ border-color: {p['accent']};
  background: {p['card_hover']}; }}
#SceneChip[fav="true"] {{ border-color: {p['warn']}; }}
#SceneChipTitle {{ font-size: 12.5px; font-weight: 600; color: {p['text']}; }}
#SceneChipIcon {{ border-radius: 8px; }}
#FavStar {{ color: {p['text_dim']}; font-size: 14px; background: transparent;
  border: none; padding: 0 2px; }}
#FavStar[fav="true"] {{ color: {p['warn']}; font-weight: 800; }}
#FavStar:hover {{ color: {p['warn']}; }}
#FavRemove {{ color: {p['text_dim']}; background: transparent; border: none;
  border-radius: 6px; font-size: 14px; font-weight: 700; padding: 0; }}
#FavRemove:hover {{ color: white; background: {p['danger']}; }}

/* ---------- 快捷卡片（首页） ---------- */
#QuickCard {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 14px; }}
#QuickCard:hover {{ border-color: {p['accent']}; background: {p['card_hover']}; }}
#QuickTitle {{ font-size: 14px; font-weight: 700; }}
#QuickDesc {{ color: {p['text_sub']}; font-size: 12.5px; }}
#StatNum {{ font-size: 20px; font-weight: 800; {MONO} }}
#StatLabel {{ color: {p['text_sub']}; font-size: 12.5px; }}
#PageIconChip {{ border-radius: 11px; }}
#HeroTitle {{ color: white; font-size: 22px; font-weight: 800; }}
#HeroSub {{ color: rgba(255,255,255,0.84); font-size: 12.5px; }}
#HeroChip {{ background: rgba(255,255,255,0.14); border-radius: 10px; }}
#HeroChipNum {{ color: white; font-size: 17px; font-weight: 800; {MONO} }}
#HeroChipLabel {{ color: rgba(255,255,255,0.8); font-size: 11px; }}

/* ---------- Toast ---------- */
#Toast {{ background: {p['tooltip_bg']}; border-radius: 10px; }}
#ToastLabel {{ color: {p['tooltip_text']}; font-size: 12.5px; font-weight: 600; }}

/* ---------- 日期控件 ---------- */
QDateEdit, QDateTimeEdit, QTimeEdit {{ background: {p['card']};
  border: 1px solid {p['border']}; border-radius: 8px; padding: 7px 10px; {MONO} }}
QDateEdit:focus, QDateTimeEdit:focus {{ border: 1px solid {p['accent']}; }}
QDateEdit::drop-down, QDateTimeEdit::drop-down {{ border: none; width: 24px; }}
QDateEdit::down-arrow, QDateTimeEdit::down-arrow {{ image: url({chev_d});
  width: 14px; height: 14px; margin-right: 4px; }}
QSpinBox::up-button, QDoubleSpinBox::up-button {{ width: 20px; border: none;
  background: transparent; subcontrol-position: top right; }}
QSpinBox::down-button, QDoubleSpinBox::down-button {{ width: 20px; border: none;
  background: transparent; subcontrol-position: bottom right; }}
QSpinBox::up-arrow {{ image: url({chev_u}); width: 12px; height: 12px; }}
QSpinBox::down-arrow {{ image: url({chev_d}); width: 12px; height: 12px; }}

QCalendarWidget QWidget {{ alternate-background-color: {p['chip_bg']}; }}
QCalendarWidget QAbstractItemView {{ background: {p['card']};
  selection-background-color: {p['accent']}; selection-color: white; }}

/* ---------- 分组框 ---------- */
QGroupBox {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 12px;
  margin-top: 12px; padding-top: 4px; font-weight: 700; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 14px; top: 1px; color: {p['text']}; }}

/* ---------- 菜单 ---------- */
QMenu {{ background: {p['card']}; border: 1px solid {p['border']}; border-radius: 10px;
  padding: 6px; }}
QMenu::item {{ padding: 7px 18px; border-radius: 6px; }}
QMenu::item:selected {{ background: {p['accent_tint']}; color: {p['accent']}; }}
QMenu::item:disabled {{ color: {p['text_dim']}; }}
QMenu::separator {{ height: 1px; background: {p['border']}; margin: 5px 8px; }}

/* ---------- 进度条（OCR/批量任务等） ---------- */
QProgressBar {{ background: {p['chip_bg']}; border: none; border-radius: 4px;
  height: 8px; text-align: center; color: transparent; }}
QProgressBar::chunk {{ background: {p['accent']}; border-radius: 4px; }}

/* ---------- 列表视图（输出历史/模板库等） ---------- */
QListView {{ background: transparent; border: none; }}
QListView::item {{ padding: 6px 8px; border-radius: 8px; }}
QListView::item:hover {{ background: {p['card_hover']}; }}
QListView::item:selected {{ background: {p['accent_tint']}; color: {p['text']}; }}

/* ---------- 杂项 ---------- */
QScrollBar:vertical:hover {{ background: {p['chip_bg']}; }}
QScrollBar:horizontal:hover {{ background: {p['chip_bg']}; }}
QAbstractItemView {{ outline: none; }}
QAbstractScrollArea::corner {{ background: transparent; }}
"""
