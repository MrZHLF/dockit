# -*- coding: utf-8 -*-
"""诗词启蒙：内置 615 篇蒙学与古诗词（唐诗三百首/千家诗/声律启蒙/三字经…），
随机一首 / 每日一诗 / 背诵挖空 / 收藏 / 搜索 / 简繁切换。数据来自开源项目 chinese-poetry（MIT）。"""
import datetime as dt
import os

from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSizePolicy, QVBoxLayout, QWidget)

from app.core import poetry_lib as P
from app.core.config import Config
from app.ui import icons
from app.ui.widgets import (Card, DropList, PageTemplate, copy_btn, ghost_btn,
                            note_card, primary_btn)

FONT_KAI = "font-family:'KaiTi','楷体',SimSun,serif;"


class PoetryPage(PageTemplate):
    def __init__(self):
        super().__init__("诗词启蒙", "615 篇蒙学经典与古诗词：随机一首、每日一诗、背诵挖空（离线）",
                         max_width=1400)
        self.current: dict | None = None
        self.cloze_data: list = []
        self.cloze_reveal = 0
        self.mode = "normal"          # normal / cloze

        # ---------- 工具行 ----------
        c0 = Card()
        l0 = c0.layout()
        l0.setContentsMargins(12, 10, 12, 10)
        r0 = QHBoxLayout()
        r0.setSpacing(6)
        r0.addWidget(QLabel("分类"))
        self.kind_combo = QComboBox()
        self.kind_combo.addItem("全部")
        for k, n in P.kinds_with_count():
            self.kind_combo.addItem(f"{k}（{n}）")
        self.kind_combo.setMinimumWidth(150)
        r0.addWidget(self.kind_combo)
        r0.addWidget(QLabel("搜索"))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("标题 / 作者 / 诗句关键字")
        r0.addWidget(self.search_edit, 1)
        r0.addWidget(QLabel("范围"))
        self.range_combo = QComboBox()
        self.range_combo.addItems(["全部", "仅收藏"])
        r0.addWidget(self.range_combo)
        l0.addLayout(r0)

        r1 = QHBoxLayout()
        r1.setSpacing(6)
        self.rand_btn = primary_btn("🎲 随机一首", "play")
        self.rand_btn.setToolTip("从当前分类/搜索/收藏范围中随机抽一篇（快捷键 Ctrl+Enter）")
        r1.addWidget(self.rand_btn)
        self.today_btn = ghost_btn("每日一诗", "calendar")
        self.today_btn.setToolTip("每天固定一篇（按日期轮换）")
        r1.addWidget(self.today_btn)
        self.fav_btn = ghost_btn("☆ 收藏此篇", "add")
        r1.addWidget(self.fav_btn)
        self.cloze_btn = ghost_btn("背诵模式", "eye")
        self.cloze_btn.setToolTip("把整句挖空，逐句显示，考考孩子背得熟不熟")
        r1.addWidget(self.cloze_btn)
        self.share_btn = ghost_btn("生成分享图", "save")
        self.share_btn.setToolTip("把当前这首诗渲染成精美卡片 PNG，方便发朋友圈/群里分享")
        self.share_btn.clicked.connect(self._export_share_card)
        r1.addWidget(self.share_btn)
        self.copy_btn = copy_btn(lambda: self._copy_text(), self.toast, "复制诗词文本")
        r1.addWidget(self.copy_btn)
        self.hans_btn = ghost_btn("繁", None)
        self.hans_btn.setToolTip("切换简体 / 繁体显示（当前显示简体，点击切繁体）")
        r1.addWidget(self.hans_btn)
        r1.addStretch(1)
        self.pool_label = QLabel("")
        self.pool_label.setObjectName("HintLabel")
        r1.addWidget(self.pool_label)
        l0.addLayout(r1)

        # 收藏区
        self.fav_flow_holder = QWidget()
        self.fav_lay = QHBoxLayout(self.fav_flow_holder)
        self.fav_lay.setContentsMargins(0, 0, 0, 0)
        self.fav_lay.setSpacing(6)
        l0.addWidget(self.fav_flow_holder)
        self.body.addWidget(c0)

        # ---------- 展示卡 ----------
        show = Card()
        sl = show.layout()
        self.poem_title = QLabel("点「🎲 随机一首」开始 · 每日一诗按日期轮换")
        self.poem_title.setObjectName("PageTitle")
        self.poem_title.setAlignment(Qt.AlignCenter)
        self.poem_title.setWordWrap(True)
        sl.addWidget(self.poem_title)
        self.poem_author = QLabel("")
        self.poem_author.setObjectName("HintLabel")
        self.poem_author.setAlignment(Qt.AlignCenter)
        sl.addWidget(self.poem_author)
        self.poem_body = QLabel("")
        self.poem_body.setAlignment(Qt.AlignCenter)
        self.poem_body.setWordWrap(True)
        self.poem_body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._apply_poem_style()
        self.poem_body.setMinimumHeight(220)
        self.poem_body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        sl.addWidget(self.poem_body, 1)
        self.cloze_row = QHBoxLayout()
        self.cloze_row.setSpacing(6)
        self.next_btn = ghost_btn("显示下一句", "eye")
        self.next_btn.clicked.connect(self._reveal_next)
        self.cloze_row.addWidget(self.next_btn)
        self.all_btn = ghost_btn("全部显示", "check")
        self.all_btn.clicked.connect(self._reveal_all)
        self.cloze_row.addWidget(self.all_btn)
        self.again_btn = ghost_btn("重新挖空", "refresh")
        self.again_btn.clicked.connect(self._cloze_again)
        self.cloze_row.addWidget(self.again_btn)
        self.exit_btn = ghost_btn("退出背诵", "close")
        self.exit_btn.clicked.connect(self._cloze_off)
        self.cloze_row.addWidget(self.exit_btn)
        self.cloze_holder = QWidget()
        self.cloze_holder.setLayout(self.cloze_row)
        self.cloze_holder.setVisible(False)
        sl.addWidget(self.cloze_holder)
        self.body.addWidget(show, 1)
        note_card(self.body, ["诗词数据来自开源项目 chinese-poetry（MIT），内置离线 615 篇；"
                              "背诵模式按整句挖空，适合家长考孩子。"])

        # ---------- 信号 ----------
        from app.ui.theme import ThemeManager
        ThemeManager.instance().changed.connect(lambda *_a: self._apply_poem_style())
        self.rand_btn.clicked.connect(self._random)
        from app.ui.widgets import bind_run_shortcut
        bind_run_shortcut(self, self._random)
        self.today_btn.clicked.connect(self._today)
        self.fav_btn.clicked.connect(self._toggle_fav)
        self.cloze_btn.clicked.connect(self._toggle_cloze)
        self.hans_btn.clicked.connect(self._toggle_script)
        self.kind_combo.currentIndexChanged.connect(self._refresh_pool)
        self.range_combo.currentIndexChanged.connect(self._refresh_pool)
        self.search_edit.returnPressed.connect(self._refresh_pool)

        self._show_today_default()

    def _apply_poem_style(self):
        """诗词正文字色跟随主题（深色模式下不再隐形）"""
        from app.ui.theme import ThemeManager
        pal = ThemeManager.instance().pal
        self.poem_body.setStyleSheet(
            f"{FONT_KAI}font-size:18px;line-height:1.9;color:{pal['text']};"
            f"padding:8px 6px;")

    # ---------------- 分享图 ----------------
    def _render_share_card(self) -> QImage:
        """渲染分享卡片（900×1200，米色宣纸底 + 楷体排版），失败抛异常"""
        it = self.current
        title = it["title"]
        author = it["author"] or "佚名"
        src = (it["raw_paragraphs"] if self.hans_btn.text() == "简"
               else it["paragraphs"])
        lines = [ln for para in src for ln in para.split("\n") if ln.strip()]
        if not lines:
            raise ValueError("当前诗词内容为空")

        W, H = 900, 1200
        img = QImage(W, H, QImage.Format_ARGB32_Premultiplied)
        img.fill(QColor("#FBF7EE"))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        # 背景：纵向米色渐变 + 角落淡装饰圆
        grad = QLinearGradient(0, 0, 0, H)
        grad.setColorAt(0.0, QColor("#FDFAF2"))
        grad.setColorAt(1.0, QColor("#F3ECDB"))
        p.fillRect(0, 0, W, H, grad)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0x2E, 0x6B, 0xE6, 14))
        p.drawEllipse(W - 190, -110, 320, 320)
        p.setBrush(QColor(0xE8, 0xA3, 0x3D, 16))
        p.drawEllipse(-120, H - 200, 300, 300)
        # 双线边框（外粗内细，传统装裱感）
        ink = QColor("#4A4438")
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(0x8A, 0x7E, 0x66, 150), 3))
        p.drawRoundedRect(QRectF(26, 26, W - 52, H - 52), 18, 18)
        p.setPen(QPen(QColor(0x8A, 0x7E, 0x66, 90), 1.2))
        p.drawRoundedRect(QRectF(38, 38, W - 76, H - 76), 12, 12)

        def _text(center_y, text, px, bold, color, family="'KaiTi','楷体',SimSun,serif"):
            f = p.font()
            f.setFamily(family.split(",")[0].strip("'"))
            f.setFamilies([seg.strip().strip("'") for seg in family.split(",")])
            f.setPixelSize(px)
            f.setBold(bold)
            p.setFont(f)
            p.setPen(QPen(color))
            p.drawText(QRectF(60, center_y - px, W - 120, px * 2),
                       Qt.AlignHCenter | Qt.AlignVCenter, text)

        # 顶部栏目
        _text(96, "诗 词 启 蒙", 22, False, QColor(0x8A, 0x7E, 0x66))
        # 标题 / 作者
        _text(190, f"《{title}》", 40, True, ink)
        _text(256, author, 20, False, QColor(0x6E, 0x66, 0x56))
        # 分隔花饰
        f = p.font(); f.setPixelSize(18); p.setFont(f)
        p.setPen(QPen(QColor(0xA8, 0x9C, 0x82)))
        p.drawText(QRectF(0, 300, W, 30), Qt.AlignHCenter, "— ❖ —")
        # 正文（楷体居中：超宽行按像素宽度自动换行、标点不悬行首，整块垂直居中）
        from PySide6.QtGui import QFont, QFontMetrics
        body_px = 24 if len(lines) <= 8 else (20 if len(lines) <= 14 else 17)
        max_w = W - 170
        no_lead = "、。！？；：）」』》"
        while True:
            bf = QFont()
            bf.setFamilies(["KaiTi", "楷体", "SimSun", "serif"])
            bf.setPixelSize(body_px)
            fm = QFontMetrics(bf)
            wrapped = []
            for ln in lines:
                cur = ""
                for ch in ln:
                    if cur and fm.horizontalAdvance(cur + ch) > max_w:
                        if ch in no_lead:
                            cur += ch
                            wrapped.append(cur)
                            cur = ""
                        else:
                            wrapped.append(cur)
                            cur = ch
                    else:
                        cur += ch
                if cur:
                    wrapped.append(cur)
            line_h = int(body_px * 1.9)
            if line_h * len(wrapped) <= H - 520 or body_px <= 14:
                break
            body_px -= 1
        y0 = 350 + max(0, ((H - 500) - line_h * len(wrapped)) // 2)
        for i, ln in enumerate(wrapped):
            _text(y0 + line_h * i + line_h // 2, ln, body_px, False, ink)
        # 底部：日期 + 品牌小字
        today = dt.date.today().strftime("%Y 年 %m 月 %d 日")
        _text(H - 118, today, 17, False, QColor(0x6E, 0x66, 0x56))
        _text(H - 74, "文档百宝箱 · 诗词启蒙 · 本地离线", 15, False,
              QColor(0x9A, 0x92, 0x80))
        # 右下角公众号二维码（白衬底 + 细边框，推广闭环）
        qr_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
            os.path.dirname(os.path.abspath(__file__))))), "assets", "oa_qrcode.jpg")
        if os.path.exists(qr_path):
            qr = QImage(qr_path)
            if not qr.isNull():
                qs = 104
                # 定位在内层线框（38 ~ W-38 / H-38）内，四周留 16px 净空：
                # 旧值按外框 26 算还再减 12~14，白衬底实际到 868/1170，
                # 越过内框右/下边（862/1162）压住了装裱双线。
                qx = W - 38 - 16 - qs
                qy = H - 38 - 16 - qs
                p.setBrush(QColor("#FFFFFF"))
                p.setPen(QPen(QColor(0x8A, 0x7E, 0x66, 110), 1.2))
                p.drawRoundedRect(QRectF(qx - 8, qy - 8, qs + 16, qs + 16), 10, 10)
                p.drawImage(qx, qy, qr.scaled(qs, qs,
                                              Qt.KeepAspectRatio,
                                              Qt.SmoothTransformation))
        p.end()
        return img

    def _export_share_card(self):
        if not self.current:
            self.toast("请先选一首诗", "warn")
            return
        try:
            img = self._render_share_card()
        except ValueError as e:
            self.toast(str(e), "warn")
            return
        default_name = f"诗词分享_{self.current['title']}.png"
        path, _sel = QFileDialog.getSaveFileName(self.window(), "保存分享图",
                                                 os.path.join(os.path.expanduser("~"),
                                                              "Pictures", default_name),
                                                 "PNG 图片 (*.png)")
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        img.save(path)
        self.toast(f"分享图已保存：{path}", "success")

    # ---------------- 渲染 ----------------
    def _render(self, it: dict):
        self.current = it
        note = f"（{it['note']}）" if it.get("note") else ""
        self.poem_title.setText(f"《{it['title']}》{note}")
        author = it["author"] or "佚名"
        self.poem_author.setText(f"{author} · {it['kind']}"
                                 + ("　★ 已收藏" if P.is_fav(it["key"]) else ""))
        if self.mode == "cloze":
            self._render_cloze()
        else:
            # paragraphs 已是简体、raw_paragraphs 是繁体原文，直接取用；
            # 不要渲染时再跑 zhconv（首次 import 该库 ~300ms，卡菜单）
            src = (it["raw_paragraphs"] if self.hans_btn.text() == "简"
                   else it["paragraphs"])
            self.poem_body.setText("\n".join(src))
        self.fav_btn.setText("★ 已收藏" if P.is_fav(it["key"]) else "☆ 收藏此篇")
        self._refresh_fav_flow()

    def _copy_text(self):
        from PySide6.QtWidgets import QApplication
        if not self.current:
            return
        src = (self.current["raw_paragraphs"] if self.hans_btn.text() == "简"
               else self.current["paragraphs"])
        text = (f"《{self.current['title']}》\n{self.current['author']}\n"
                + "\n".join(src))
        QApplication.clipboard().setText(text)
        self.toast("诗词文本已复制", "success")

    # ---------------- 动作 ----------------
    def _pool(self):
        kind = self.kind_combo.currentText().split("（")[0]
        if kind == "全部":
            kind = ""
        return P.pool(kind, self.search_edit.text(), self.range_combo.currentIndex() == 1)

    def _refresh_pool(self):
        p = self._pool()
        self.pool_label.setText(f"当前范围 {len(p)} 篇")

    def _random(self):
        p = self._pool()
        if not p:
            self.toast("当前范围内没有篇目，请调整分类/搜索/收藏范围", "warn")
            return
        import random as _r
        it = _r.choice(p)
        if len(p) > 1 and self.current and it["key"] == self.current["key"]:
            it = _r.choice([x for x in p if x["key"] != self.current["key"]])
        self.mode = "normal"
        self._sync_cloze_ui()
        self._render(it)

    def _today(self):
        it = P.today_one(self.kind_combo.currentText().split("（")[0]
                         if not self.kind_combo.currentText().startswith("全部") else "")
        if it:
            self.mode = "normal"
            self._sync_cloze_ui()
            self._render(it)
            self.toast(f"今日一诗：《{it['title']}》"
                       f"（{dt.date.today().strftime('%m 月 %d 日')}）", "info")

    def _show_today_default(self):
        it = P.today_one()
        if it:
            self._render(it)
        self._refresh_pool()
        self._refresh_fav_flow()

    def _toggle_fav(self):
        if not self.current:
            self.toast("请先随机或选择一篇", "warn")
            return
        action = P.toggle_fav(self.current["key"])
        self._render(self.current)
        if action == "added":
            self.toast("已加入收藏，可把范围切到「仅收藏」抽背", "success")
        else:
            self.toast("已取消收藏", "info")

    # ---------------- 背诵挖空 ----------------
    def _toggle_cloze(self):
        if not self.current:
            self.toast("请先随机或选择一篇", "warn")
            return
        if self.mode == "cloze":
            self._cloze_off()
            return
        self.mode = "cloze"
        self.cloze_data = P.make_cloze(self.current["paragraphs"], 0.4)
        self.cloze_reveal = 0
        self._sync_cloze_ui()
        self._render_cloze()
        self.toast("背诵模式：被挖掉的句子点「显示下一句」逐句揭示", "info")

    def _cloze_off(self):
        self.mode = "normal"
        self._sync_cloze_ui()
        if self.current:
            self._render(self.current)

    def _sync_cloze_ui(self):
        self.cloze_holder.setVisible(self.mode == "cloze")
        self.cloze_btn.setText("退出背诵" if self.mode == "cloze" else "背诵模式")

    def _render_cloze(self):
        parts = []
        shown = len(self.cloze_data) - self._hidden_count()
        for i, seg in enumerate(self.cloze_data):
            if seg["hidden"] and i >= self.cloze_reveal:
                parts.append("＿" * max(4, len(seg["text"])))
            else:
                parts.append(seg["text"])
        self.poem_body.setText("\n".join(parts))
        remain = self._hidden_count()
        self.next_btn.setText(f"显示下一句（剩 {remain}）")
        self.next_btn.setEnabled(remain > 0)

    def _hidden_count(self):
        return sum(1 for i, seg in enumerate(self.cloze_data)
                   if seg["hidden"] and i >= self.cloze_reveal)

    def _reveal_next(self):
        total = len(self.cloze_data)
        for i in range(total):
            seg = self.cloze_data[i]
            if seg["hidden"] and i >= self.cloze_reveal:
                self.cloze_reveal = i + 1
                break
        self._render_cloze()

    def _reveal_all(self):
        self.cloze_reveal = len(self.cloze_data)
        self._render_cloze()

    def _cloze_again(self):
        self.cloze_data = P.make_cloze(self.current["paragraphs"], 0.4)
        self.cloze_reveal = 0
        self._render_cloze()

    # ---------------- 简繁 ----------------
    def _toggle_script(self):
        self.hans_btn.setText("繁" if self.hans_btn.text() == "简" else "简")
        if self.current:
            self._render(self.current)

    # ---------------- 收藏 chips ----------------
    def _refresh_fav_flow(self):
        while self.fav_lay.count():
            item = self.fav_lay.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        favs = P.get_favs()
        if not favs:
            return
        tip = QLabel("收藏：")
        tip.setObjectName("HintLabel")
        self.fav_lay.addWidget(tip)
        for key in favs[:12]:
            it = P.get_by_key(key)
            if not it:
                continue
            b = QPushButton(f"《{it['title'][:8]}》")
            b.setObjectName("Soft")
            b.setCursor(Qt.PointingHandCursor)
            b.setFixedHeight(26)
            b.setToolTip(f"{it['author']} · 点击查看")
            b.clicked.connect(lambda _=False, k=key: self._open_by_key(k))
            self.fav_lay.addWidget(b)
        self.fav_lay.addStretch(1)

    def _open_by_key(self, key: str):
        it = P.get_by_key(key)
        if it:
            self._render(it)

    def _refresh_pool_label(self):
        pass
