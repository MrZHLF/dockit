# -*- coding: utf-8 -*-
"""图标系统：优先使用 Windows 内置 Segoe Fluent Icons / Segoe MDL2 Assets 字体图标，
个别图标用 QPainter 自绘，保证任何 Windows 10/11 上都清晰可用。"""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPixmap

GLYPHS = {
    "home": "\uE80F", "doc": "\uE8A5", "edit": "\uE70F", "page": "\uE7C3",
    "lib": "\uE8A9", "photo": "\uEB9F", "clock": "\uE823", "calendar": "\uE787",
    "search": "\uE721", "folder": "\uE8B7", "open": "\uE838", "add": "\uE710",
    "remove": "\uE74D", "clear": "\uE894", "copy": "\uE8C8", "save": "\uE74E",
    "play": "\uE768", "check": "\uE73E", "error": "\uE783", "warn": "\uE7BA",
    "info": "\uE946", "refresh": "\uE72C", "download": "\uE896", "settings": "\uE713",
    "sun": "\uE706", "moon": "\uE708", "lock": "\uE72E", "swap": "\uE8AB",
    "up": "\uE70E", "down": "\uE70D", "min": "\uE921", "max": "\uE922",
    "restore": "\uE923", "close": "\uE8BB", "updown": "\uE8CB", "eye": "\uE7B3",
    "camera": "\uE722", "code": "\uE943", "color": "\uE790", "globe": "\uE774",
}

_ICON_FONT: str | None = None


def _is_icon_char(text: str) -> bool:
    """是否为私有区（MDL2/Fluent 图标）字符"""
    return any(0xE000 <= ord(c) <= 0xF8FF for c in text)


def icon_font_family() -> str:
    global _ICON_FONT
    if _ICON_FONT is None:
        from PySide6.QtGui import QFontDatabase
        fams = set(QFontDatabase.families())
        for fam in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
            if fam in fams:
                _ICON_FONT = fam
                break
        else:
            _ICON_FONT = ""
    return _ICON_FONT


def _pm(w: int, h: int) -> QPixmap:
    pm = QPixmap(w, h)
    pm.fill(Qt.transparent)
    return pm


def glyph_pixmap(text: str, color, px: int = 20, font_family: str | None = None,
                 bold: bool = False, scale: int = 3) -> QPixmap:
    pm = _pm(px * scale, px * scale)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setRenderHint(QPainter.TextAntialiasing)
    # 私有区字符必须用图标字体渲染，否则显示为豆腐块
    if font_family:
        fam = font_family
    elif _is_icon_char(text):
        fam = icon_font_family() or "Segoe MDL2 Assets"
    else:
        fam = "Segoe UI"
    # 关键：必须用 pixelSize。QFont 的第二参数是 pointSize（1pt≈1.33px），
    # 用它会导致实际字号超过画布、墨迹撑满 em 框的字形（相机/眼睛/代码等）被裁边。
    f = QFont(fam)
    f.setPixelSize(max(1, round(px * scale * 0.82)))
    f.setBold(bold)
    p.setFont(f)
    # 宽字形自适应：横向超过画布则按比例缩小（如相册/库等宽图标）
    text = str(text)
    adv = p.fontMetrics().horizontalAdvance(text)
    if adv > pm.width():
        f.setPixelSize(max(1, int(f.pixelSize() * pm.width() / adv)))
        p.setFont(f)
    p.setPen(QColor(color))
    # TextDontClip + 外扩矩形：字形墨迹允许超出逻辑矩形，不再被 drawText 裁剪
    m = pm.width()  # 外扩一圈，足够任何字形溢出
    p.drawText(QRectF(-m, -m, pm.width() + 2 * m, pm.height() + 2 * m),
               Qt.AlignCenter | Qt.TextDontClip, text)
    p.end()
    pm.setDevicePixelRatio(scale)
    return pm


def icon(name: str, color=None, px: int = 20) -> QIcon:
    """name 可以是 GLYPHS 键、任意 Unicode 字符或文字（如 "{ }"）"""
    from app.ui.theme import ThemeManager
    if color is None:
        pal = ThemeManager.instance().pal
        color = pal["text_sub"]
    glyph = GLYPHS.get(name, name)
    fam = icon_font_family() or None
    return QIcon(glyph_pixmap(glyph, color, px, font_family=fam))


def text_icon(text: str, color=None, px: int = 20, bold: bool = True) -> QIcon:
    from app.ui.theme import ThemeManager
    if color is None:
        color = ThemeManager.instance().pal["accent"]
    return QIcon(glyph_pixmap(text, color, px, bold=bold))


def qr_pixmap(color, px: int = 20, scale: int = 3) -> QPixmap:
    """自绘二维码风格图标"""
    pm = _pm(px * scale, px * scale)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    c = QColor(color)
    s = pm.width()
    cell = s / 9.0
    def block(r, cidx, w=1, h=1):
        p.fillRect(QRectF(cidx * cell, r * cell, cell * w, cell * h), c)
    # 三个定位角
    for (r, cidx) in ((0, 0), (0, 6), (6, 0)):
        p.fillRect(QRectF(cidx * cell, r * cell, cell * 3, cell * 3), c)
        p.fillRect(QRectF(cidx * cell + cell * 0.7, r * cell + cell * 0.7,
                          cell * 1.6, cell * 1.6), QColor(0, 0, 0, 0))
        p.fillRect(QRectF(cidx * cell + cell, r * cell + cell, cell, cell), QColor(255, 255, 255))
        p.fillRect(QRectF(cidx * cell + cell * 1.25, r * cell + cell * 1.25,
                          cell * 0.5, cell * 0.5), c)
    # 固定点阵
    for (r, cidx) in ((0, 5), (1, 5), (3, 0), (3, 3), (3, 6), (4, 1), (4, 4), (4, 7),
                      (5, 2), (5, 5), (6, 5), (7, 4), (7, 6), (8, 3), (8, 7), (5, 8), (8, 0)):
        block(r, cidx)
    p.end()
    pm.setDevicePixelRatio(scale)
    return pm


def qr_icon(color=None, px: int = 20) -> QIcon:
    from app.ui.theme import ThemeManager
    if color is None:
        color = ThemeManager.instance().pal["text_sub"]
    return QIcon(qr_pixmap(color, px))


_EXT_COLORS = {
    "doc": ("DOC", "#2B579A"), "docx": ("DOC", "#2B579A"),
    "pdf": ("PDF", "#E4442E"),
    "xls": ("XLS", "#217346"), "xlsx": ("XLS", "#217346"), "csv": ("CSV", "#217346"),
    "ppt": ("PPT", "#D24726"), "pptx": ("PPT", "#D24726"),
    "png": ("PNG", "#8B5CF6"), "jpg": ("JPG", "#8B5CF6"), "jpeg": ("JPG", "#8B5CF6"),
    "webp": ("WEBP", "#8B5CF6"), "bmp": ("BMP", "#8B5CF6"), "gif": ("GIF", "#8B5CF6"),
    "ico": ("ICO", "#8B5CF6"),
}


def ext_badge(suffix: str, px: int = 34) -> QIcon:
    ext = suffix.lower().lstrip(".")
    label, color = _EXT_COLORS.get(ext, (ext[:3].upper() or "?", "#64748B"))
    scale = 3
    pm = _pm(px * scale, px * scale)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    r = QRectF(1, 1, pm.width() - 2, pm.height() - 2)
    path = QPainterPath()
    path.addRoundedRect(r, pm.width() * 0.22, pm.width() * 0.22)
    p.fillPath(path, QColor(color))
    f = QFont("Segoe UI", int(px * scale * (0.30 if len(label) <= 3 else 0.26)))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("white"))
    p.drawText(r, Qt.AlignCenter, label)
    p.end()
    pm.setDevicePixelRatio(scale)
    return QIcon(pm)
