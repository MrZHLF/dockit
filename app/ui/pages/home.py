# -*- coding: utf-8 -*-
"""首页：Hero + 我的收藏 + 场景入口（31 工具全覆盖）+ 最近使用 + 小贴士"""
import datetime as dt

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy,
                               QVBoxLayout, QWidget)

from app.core import favorites
from app.core.config import Config
from app.ui import icons
from app.ui.flowlayout import FlowLayout
from app.ui.worker import FnWorker
from app.ui.widgets import primary_btn
from app.ui.scenes import HIDDEN_PAGES, resolve_tools, visible_pages

_SCENE_DESCS = {
    "文档办公": "转格式 · 修文档 · 识别文字",
    "图片与视频": "修图 · 截屏 · 做表情包",
    "文本处理": "字数 · 竖排 · 打乱",
    "教学家长": "出卷 · 字帖 · 错题",
    "效率工具": "计算 · 换算 · 转盘",
    "开发调试": "接口 · 代码 · 正则",
}
from app.ui.theme import ThemeManager
from app.ui.widgets import Card


class HeroCard(QFrame):
    """首页渐变横幅：问候语 + 日期 + 内嵌统计芯片，背景带装饰圆"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(128)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(28, 20, 24, 20)
        lay.setSpacing(14)
        col = QVBoxLayout()
        col.setSpacing(4)
        self.title = QLabel()
        self.title.setObjectName("HeroTitle")
        self.sub = QLabel()
        self.sub.setObjectName("HeroSub")
        col.addWidget(self.title)
        col.addWidget(self.sub)
        lay.addLayout(col, 1)

        self._chips: list = []
        for _key, label in (("stat/converted", "累计转换 / 处理"), ("stat/nav_used", "工具使用次数"),
                            ("privacy", "文件上传统计")):
            chip = QFrame()
            chip.setObjectName("HeroChip")
            cl = QHBoxLayout(chip)
            cl.setContentsMargins(14, 8, 14, 8)
            cl.setSpacing(8)
            num = QLabel("0")
            num.setObjectName("HeroChipNum")
            lab = QLabel(label)
            lab.setObjectName("HeroChipLabel")
            cl.addWidget(num)
            cl.addWidget(lab)
            lay.addWidget(chip)
            self._chips.append((num, lab))
        lay.addStretch(1)

        # ---- 天气（右上角，点击设置城市；数据来自开放接口 Open-Meteo） ----
        self.weather = QFrame()
        self.weather.setObjectName("HeroChip")
        self.weather.setCursor(Qt.PointingHandCursor)
        self.weather.setToolTip("点击设置城市（数据来自开放接口 Open-Meteo，仅查询时联网）")
        wl = QHBoxLayout(self.weather)
        wl.setContentsMargins(14, 8, 14, 8)
        wl.setSpacing(10)
        self.w_icon = QLabel("🌤️")
        self.w_icon.setStyleSheet("font-size:26px;background:transparent;")
        wl.addWidget(self.w_icon)
        self.w_temp = QLabel("--°")
        self.w_temp.setStyleSheet(
            "color:white;font-size:22px;font-weight:800;background:transparent;")
        wl.addWidget(self.w_temp)
        wcol = QVBoxLayout()
        wcol.setSpacing(4)
        self.w_city = QLabel("设置城市天气")
        self.w_city.setStyleSheet(
            "color:white;font-size:12px;font-weight:600;background:transparent;")
        self.w_detail = QLabel("点击选择 · 3 天预报")
        self.w_detail.setStyleSheet(
            "color:rgba(255,255,255,0.75);font-size:10.5px;background:transparent;")
        wcol.addWidget(self.w_city)
        wcol.addWidget(self.w_detail)
        wl.addLayout(wcol)
        lay.addWidget(self.weather)
        self.on_weather_click = None   # 由 HomePage 注入
    def mousePressEvent(self, e):
        if self.on_weather_click and self.weather.underMouse():
            self.on_weather_click()
            return
        super().mousePressEvent(e)

    def set_stats(self, converted: int, used: int):
        self._chips[0][0].setText(str(converted))
        self._chips[1][0].setText(str(used))
        self._chips[2][0].setText("0")

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        pal = ThemeManager.instance().pal
        from PySide6.QtCore import QRectF
        r = QRectF(self.rect()).adjusted(0, 0, -1, -1)
        path = QPainterPath()
        path.addRoundedRect(r, 16, 16)
        grad = QLinearGradient(0, 0, self.width(), self.height())
        grad.setColorAt(0.0, QColor(pal["hero_top"]))
        grad.setColorAt(1.0, QColor(pal["hero_bottom"]))
        p.fillPath(path, QBrush(grad))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 20))
        p.drawEllipse(self.width() - 150, -70, 240, 240)
        p.setBrush(QColor(255, 255, 255, 14))
        p.drawEllipse(self.width() - 60, 40, 130, 130)
        p.setBrush(QColor(255, 255, 255, 10))
        p.drawEllipse(self.width() - 330, 60, 90, 90)
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(255, 255, 255, 26), 1.2))
        p.drawEllipse(self.width() - 120, -40, 180, 180)
        p.end()


class HomePage(QFrame):
    def __init__(self, win):
        super().__init__()
        self.win_ref = win
        self.navigate = win.navigate
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        from PySide6.QtWidgets import QScrollArea
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setAlignment(Qt.AlignHCenter)
        content = QWidget()
        content.setMaximumWidth(1400)
        root.addWidget(scroll)
        scroll.setWidget(content)
        self._scroll = scroll
        self._content = content
        self._content_max = 1400
        body = QVBoxLayout(content)
        body.setContentsMargins(28, 20, 28, 20)
        body.setSpacing(14)

        now = dt.datetime.now()
        hour = now.hour
        greet = "早上好" if hour < 6 else ("上午好" if hour < 12 else ("中午好" if hour < 14 else ("下午好" if hour < 18 else "晚上好")))
        week = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"][now.weekday()]

        self.hero = HeroCard()
        self.hero.on_weather_click = self._weather_dialog
        QTimer.singleShot(400, self._weather_load)
        self.hero.title.setText(f"{greet}，今天想处理点什么？")
        self.hero.sub.setText(f"{now.year} 年 {now.month} 月 {now.day} 日 {week} · 文件处理全部在本地完成，不上传任何数据")
        body.addWidget(self.hero)

        # ---------------- ★ 我的收藏 ----------------
        self._fav_card = Card()
        fl = self._fav_card.layout()
        frow = QHBoxLayout()
        ft = QLabel("★ 我的收藏")
        ft.setObjectName("CardTitle")
        frow.addWidget(ft)
        fhint = QLabel("点击打开 · 悬停后点 × 移出 · 最多 16 个")
        fhint.setObjectName("HintLabel")
        frow.addStretch(1)
        frow.addWidget(fhint)
        fl.addLayout(frow)
        self._fav_flow = FlowLayout(None, 8)
        fl.addLayout(self._fav_flow)
        self._fav_empty = QLabel("还没有收藏 —— 在工具卡片上点 ☆，或右键左侧导航项即可收藏")
        self._fav_empty.setObjectName("HintLabel")
        fl.addWidget(self._fav_empty)
        body.addWidget(self._fav_card)

        # ---------------- 场景入口（31 工具全覆盖） ----------------
        self._scenes_card = Card()
        sl = self._scenes_card.layout()
        srow = QHBoxLayout()
        st = QLabel("场景入口")
        st.setObjectName("CardTitle")
        srow.addWidget(st)
        srow.addStretch(1)
        self._scene_hint = QLabel("")
        self._scene_hint.setObjectName("HintLabel")
        srow.addWidget(self._scene_hint)
        sl.addLayout(srow)
        self._scenes_holder = QWidget()
        self._scenes_holder_lay = QVBoxLayout(self._scenes_holder)
        self._scenes_holder_lay.setContentsMargins(0, 0, 0, 0)
        self._scenes_holder_lay.setSpacing(14)
        sl.addWidget(self._scenes_holder)
        body.addWidget(self._scenes_card)
        self.refresh_scenes()

        # ---------------- 最近使用 ----------------
        rec_card = Card()
        rl = rec_card.layout()
        rrow = QHBoxLayout()
        rt = QLabel("最近使用")
        rt.setObjectName("CardTitle")
        rrow.addWidget(rt)
        rrow.addStretch(1)
        rl.addLayout(rrow)
        self.recents_row = QHBoxLayout()
        self.recents_row.setSpacing(8)
        rl.addLayout(self.recents_row)
        self._recent_buttons: list = []
        body.addWidget(rec_card)

        # ---------------- 使用足迹（高频工具看板） ----------------
        foot_card = Card()
        fl = foot_card.layout()
        frow = QHBoxLayout()
        ft = QLabel("使用足迹")
        ft.setObjectName("CardTitle")
        frow.addWidget(ft)
        frow.addStretch(1)
        self._foot_summary = QLabel("")
        self._foot_summary.setObjectName("HintLabel")
        frow.addWidget(self._foot_summary)
        fl.addLayout(frow)
        self._foot_body = QVBoxLayout()
        self._foot_body.setSpacing(7)
        fl.addLayout(self._foot_body)
        body.addWidget(foot_card)

        # ---------------- 快捷键 ----------------
        keys = Card()
        kl = keys.layout()
        kt = QLabel("快捷键")
        kt.setObjectName("CardTitle")
        kl.addWidget(kt)
        krow = QLabel(
            "<b>Ctrl+K</b> 快速启动任意工具　　<b>Ctrl+Enter</b> 当前页直接执行　　"
            "<b>Ctrl+Alt+A</b> 全局截图　　<b>Ctrl+V</b> 错题本粘贴截图")
        krow.setObjectName("HintLabel")
        krow.setTextInteractionFlags(Qt.TextSelectableByMouse)
        kl.addWidget(krow)
        body.addWidget(keys)

        # ---------------- 小贴士 ----------------
        tips = Card()
        tl = tips.layout()
        tt = QLabel("使用小贴士")
        tt.setObjectName("CardTitle")
        tl.addWidget(tt)
        pal = ThemeManager.instance().pal
        for icon_name, text, color in [
            ("lock", "隐私安全：文件处理全部在本地完成，不上传任何文件；仅「接口调试 / 网络工具」由你主动发起网络访问。", pal["success"]),
            ("camera", "截图：点「截图工具」或随时按 Ctrl+Alt+A 全局热键，框选后一键复制 / 保存。", pal["accent"]),
            ("warn", "常用工具点卡片右上角 ☆ 收藏，会同时置顶在首页和左侧导航。", pal["warn"]),
        ]:
            row = QHBoxLayout()
            row.setSpacing(8)
            dot = QLabel("●")
            dot.setStyleSheet(f"color:{color};font-size:12px;")
            row.addWidget(dot)
            t = QLabel(text)
            t.setObjectName("HintLabel")
            t.setWordWrap(True)
            row.addWidget(t, 1)
            tl.addLayout(row)
        body.addWidget(tips)
        body.addStretch(1)

        self._refresh_stats()
        self.refresh_favorites()
        self.refresh_recents()
        self.refresh_footprints()
        ThemeManager.instance().changed.connect(self._refresh_stats)
        ThemeManager.instance().changed.connect(self.refresh_footprints)

    # ---------------- 场景入口 ----------------
    def refresh_scenes(self):
        """重建全部场景卡（收藏状态变化后调用，保证 chip 星标与实际一致）"""
        # 清空旧场景卡
        while self._scenes_holder_lay.count():
            item = self._scenes_holder_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        scenes = resolve_tools(self.win_ref._pages)
        total = sum(len(tools) for _n, _i, _c, tools in scenes)
        self._scene_hint.setText(f"{total} 个工具全覆盖 · 点 ☆ 收藏常用")
        collapsed_scenes = set(Config.get("home/collapsed_scenes", []) or [])
        self._scene_cards: dict[str, tuple] = {}
        for name, icon_name, color, tools in scenes:
            sub = Card()
            sl2 = sub.layout()
            sl2.setSpacing(6)
            head = QHBoxLayout()
            head.setSpacing(8)
            ic = QLabel()
            ic.setPixmap(icons.icon(icon_name, color, 18).pixmap(18, 18))
            ic.setFixedSize(20, 20)
            ic.setAlignment(Qt.AlignCenter)
            head.addWidget(ic)
            nt = QLabel(name)
            nt.setObjectName("CardTitle")
            head.addWidget(nt)
            cnt = QLabel(f"{len(tools)} 个工具 · {_SCENE_DESCS.get(name, '')}")
            cnt.setObjectName("HintLabel")
            head.addWidget(cnt)
            head.addStretch(1)
            toggle = QPushButton("收起 ▴" if name not in collapsed_scenes else "展开 ▾")
            toggle.setObjectName("HintLabel")
            toggle.setCursor(Qt.PointingHandCursor)
            toggle.setFlat(True)
            toggle.setStyleSheet("background:transparent;border:none;color:#9AA1AC;"
                                 "font-size:12px;padding:2px 6px;")
            toggle.clicked.connect(lambda _=False, g=name: self._toggle_scene_card(g))
            head.addWidget(toggle)
            sl2.addLayout(head)
            flow = FlowLayout(None, 6)
            if name in collapsed_scenes:
                # 折叠：只显示前 6 个工具
                for tool in tools[:6]:
                    flow.addWidget(self._tool_chip(tool))
            else:
                for tool in tools:
                    flow.addWidget(self._tool_chip(tool))
            sl2.addLayout(flow)
            self._scene_cards[name] = (tools, color, icon_name)
            self._scenes_holder_lay.addWidget(sub)

    def _toggle_scene_card(self, name: str):
        """首页场景卡 折叠/展开（记忆状态）"""
        collapsed = set(Config.get("home/collapsed_scenes", []) or [])
        if name in collapsed:
            collapsed.discard(name)
        else:
            collapsed.add(name)
        Config.set("home/collapsed_scenes", sorted(collapsed))
        self.refresh_scenes()

    def _tool_chip(self, tool: dict) -> QFrame:
        """场景入口 chip：图标 + 名称 + 收藏星（hover 显示，已收藏常显）"""
        fav = favorites.is_fav(tool["id"])
        chip = QFrame()
        chip.setObjectName("SceneChip")
        if fav:
            chip.setProperty("fav", True)
        chip.setFixedHeight(56)
        chip.setMinimumWidth(122)
        chip.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        chip.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(chip)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(8)
        holder = QLabel()
        holder.setObjectName("SceneChipIcon")
        holder.setFixedSize(28, 28)
        holder.setAlignment(Qt.AlignCenter)
        holder.setStyleSheet(f"background:{tool['tint']}22;border-radius:8px;")
        icon_name = tool["icon"]
        ic = icons.qr_icon(tool["tint"], 18) if icon_name == "qrcode" else \
            icons.text_icon(icon_name, tool["tint"], 17) if len(icon_name) <= 3 else \
            icons.icon(icon_name, tool["tint"], 18)
        holder.setPixmap(ic.pixmap(20, 20))
        lay.addWidget(holder)
        title = QLabel(tool["title"])
        title.setObjectName("SceneChipTitle")
        lay.addWidget(title, 1)
        star = QLabel("★" if fav else "☆")
        star.setObjectName("FavStar")
        if fav:
            star.setProperty("fav", True)
        star.setFixedSize(18, 18)
        star.setAlignment(Qt.AlignCenter)
        star.setVisible(fav)
        star.setCursor(Qt.PointingHandCursor)
        lay.addWidget(star)

        def toggle_star(e):
            e.accept()   # 阻止冒泡到 chip（否则会同时打开工具页）
            ids, action = favorites.toggle(tool["id"],
                                           {p["id"] for p in visible_pages(self.win_ref._pages)})
            if action == "full":
                self.win_ref.toast("收藏已满 16 个，请先移出部分", "warn")
                return
            self.win_ref.refresh_favorites_ui()   # 含场景 chips 全量刷新 + 导航 + 收藏区
            self.win_ref.toast("已收藏，首页与导航已同步" if action == "added" else "已取消收藏",
                               "success" if action == "added" else "info")
        star.mousePressEvent = toggle_star

        def open_tool(e):
            self.win_ref.navigate(tool["id"])
        chip.mousePressEvent = open_tool

        def show_star(_e):
            star.setVisible(True)
        def maybe_hide_star(_e):
            if not favorites.is_fav(tool["id"]):
                star.setVisible(False)
        chip.enterEvent = show_star
        chip.leaveEvent = maybe_hide_star
        return chip

    # ---------------- 收藏区 ----------------
    # ---------------- 天气（右上角） ----------------
    def _weather_render(self, data: dict):
        h = self.hero
        h.w_icon.setText(data["icon"])
        h.w_temp.setText(f"{data['temp']}°")
        h.w_city.setText(f"{data['city']} · {data['desc']}")
        d0 = data["daily"][0] if data["daily"] else None
        d1 = data["daily"][1] if len(data["daily"]) > 1 else None
        detail = ""
        if d0:
            detail += f"{d0['min']}° / {d0['max']}°"
        if d1:
            detail += f"　{d1['label']} {d1['icon']}{d1['max']}°"
        h.w_detail.setText(detail or "点击查看详情")
        h.weather.setToolTip(f"湿度 {data.get('humidity', '-')}% · 风速 {data.get('wind', 0)} km/h"
                             f" · 更新于 {data.get('updated', '')}\n点击更换城市")

    def _weather_load(self):
        """渲染缓存并按需刷新（超过 30 分钟才真正联网）"""
        import json as _json
        if not Config.get_bool("weather/enabled", True):
            self.hero.weather.setVisible(False)
            return
        self.hero.weather.setVisible(True)
        city_cfg = Config.get("weather/city", None)
        if not city_cfg:
            return
        try:
            cache = _json.loads(str(Config.get("weather/cache", "") or "{}"))
        except ValueError:
            cache = {}
        if cache.get("data"):
            self._weather_render(cache["data"])
        import time as _t
        if _t.time() - float(cache.get("ts", 0)) < 1800:
            return
        _w0 = getattr(self, "_weather_worker", None)
        if _w0 is not None and _w0.isRunning():
            return   # 上一次请求仍在进行，避免线程被替换导致崩溃
        city = city_cfg.get("name", "未知")
        lat, lon = city_cfg.get("lat"), city_cfg.get("lon")

        def job():
            from app.core import weather as _w
            return _w.fetch(lat, lon, city)
        self._weather_worker = FnWorker(job)
        self._weather_worker.done.connect(self._weather_done)
        self._weather_worker.start()

    def _weather_done(self, result):
        import json as _json
        import time as _t
        if isinstance(result, Exception):
            self.hero.weather.setToolTip(f"天气获取失败：{result}\n点击重试")
            return
        Config.set("weather/cache", _json.dumps(
            {"data": result, "ts": _t.time()}, ensure_ascii=False))
        self._weather_render(result)

    def _weather_dialog(self):
        from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLineEdit,
                                       QListWidget, QListWidgetItem, QCheckBox,
                                       QDialogButtonBox, QLabel)
        from app.core import weather as _w
        dlg = QDialog(self.window())
        dlg.setWindowTitle("设置天气城市")
        dlg.resize(460, 420)
        lay = QVBoxLayout(dlg)
        note = QLabel("天气数据来自开放接口 Open-Meteo（免费、无账号），仅在搜索/刷新时联网。")
        note.setObjectName("HintLabel")
        note.setWordWrap(True)
        lay.addWidget(note)
        row = QHBoxLayout()
        inp = QLineEdit()
        inp.setPlaceholderText("输入城市名，如：北京 / 上海 / 杭州")
        row.addWidget(inp, 1)
        search_btn = primary_btn("搜索", "search")
        row.addWidget(search_btn)
        lay.addLayout(row)
        result_list = QListWidget()
        lay.addWidget(result_list, 1)
        cfg = Config.get("weather/city", None)
        auto_chk = QCheckBox("自动定位当前城市（通过 IP，会向定位服务暴露网络出口）")
        auto_chk.setChecked(bool(cfg))
        lay.addWidget(auto_chk)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText("保存")
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        chosen = {}

        def do_search():
            try:
                res = _w.geocode(inp.text())
            except _w.WeatherError as e:
                self.win_ref.toast(str(e), "warn")
                return
            result_list.clear()
            for r in res:
                label = f"{r['name']}　{r['admin']} {r['country']}".strip()
                it = QListWidgetItem(label)
                it.setData(Qt.UserRole, r)
                result_list.addItem(it)
            if res:
                result_list.setCurrentRow(0)

        def do_locate():
            try:
                r = _w.locate_ip()
            except _w.WeatherError as e:
                self.win_ref.toast(str(e), "warn")
                return
            inp.setText(r["name"])
            do_search()
            auto_chk.setChecked(True)

        def on_sel():
            it = result_list.currentItem()
            if it:
                chosen.update(it.data(Qt.UserRole))

        search_btn.clicked.connect(do_search)
        inp.returnPressed.connect(do_search)
        auto_chk.toggled.connect(lambda on: do_locate() if on and not chosen else None)
        result_list.itemSelectionChanged.connect(on_sel)
        if cfg:
            inp.setText(cfg.get("name", ""))
            do_search()
        else:
            QTimer.singleShot(200, do_locate)   # 未配置过城市：打开即自动定位
        if dlg.exec() == QDialog.Accepted and chosen:
            self._weather_save(chosen)

    def _weather_save(self, chosen: dict):
        """保存天气城市（对话框确认后调用）"""
        Config.set("weather/city", {"name": chosen["name"],
                                    "lat": chosen["lat"], "lon": chosen["lon"]})
        Config.set("weather/cache", "")
        self._weather_load()
        self.win_ref.toast(f"天气城市已设为 {chosen['name']}", "success")

    def refresh_favorites(self):
        valid = {p["id"] for p in visible_pages(self.win_ref._pages)}
        ids = favorites.clean(valid)
        while self._fav_flow.count():
            item = self._fav_flow.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        meta = {p["id"]: p for p in self.win_ref._pages}
        for tid in ids:
            base = tid.split("@")[0]
            m = meta.get(base)
            if not m:
                continue
            self._fav_flow.addWidget(self._fav_chip(tid, m))
        self._fav_empty.setVisible(not ids)

    def _fav_chip(self, tool_id: str, meta: dict) -> QFrame:
        chip = QFrame()
        chip.setObjectName("FavChip")
        chip.setFixedHeight(56)
        chip.setMinimumWidth(122)
        chip.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        chip.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(chip)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(8)
        holder = QLabel()
        holder.setObjectName("SceneChipIcon")
        holder.setFixedSize(28, 28)
        holder.setAlignment(Qt.AlignCenter)
        tint = ThemeManager.instance().pal["accent"]
        holder.setStyleSheet(f"background:{tint}22;border-radius:8px;")
        icon_name = meta["icon"]
        ic = icons.qr_icon(tint, 18) if icon_name == "qrcode" else \
            icons.text_icon(icon_name, tint, 17) if len(icon_name) <= 3 else \
            icons.icon(icon_name, tint, 18)
        holder.setPixmap(ic.pixmap(20, 20))
        lay.addWidget(holder)
        title = QLabel(meta["title"])
        title.setObjectName("SceneChipTitle")
        lay.addWidget(title, 1)
        remove_btn = QPushButton("×")
        remove_btn.setObjectName("FavRemove")
        remove_btn.setFixedSize(22, 22)
        remove_btn.setCursor(Qt.PointingHandCursor)
        remove_btn.setToolTip("移出收藏")
        remove_btn.setVisible(False)   # hover 时显示
        lay.addWidget(remove_btn)

        def open_tool(_=None):
            self.win_ref.navigate(tool_id)
        chip.mousePressEvent = open_tool

        def do_remove(_=None):
            favorites.toggle(tool_id)
            self.win_ref.refresh_favorites_ui()
            self.win_ref.toast("已移出收藏", "info")
        remove_btn.clicked.connect(do_remove)

        def remove_by_menu(_=None):
            do_remove()
        chip.setContextMenuPolicy(Qt.CustomContextMenu)
        chip.customContextMenuRequested.connect(remove_by_menu)

        def show_remove(_e):
            remove_btn.setVisible(True)
        def hide_remove(_e):
            remove_btn.setVisible(False)
        chip.enterEvent = show_remove
        chip.leaveEvent = hide_remove
        chip.setToolTip("点击打开 · 点 × 或右键移出收藏")
        return chip

    # ---------------- 统计 / 最近使用 ----------------
    def _refresh_stats(self, *_):
        self.hero.set_stats(Config.get_int("stat/converted"), Config.get_int("stat/nav_used"))

    def refresh_footprints(self):
        """高频工具看板：按使用次数排序的 Top5 横条"""
        while self._foot_body.count():
            it = self._foot_body.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None); w.deleteLater()
            elif it.layout() is not None:
                while it.layout().count():
                    sub = it.layout().takeAt(0)
                    if sub.widget() is not None:
                        sub.widget().setParent(None); sub.widget().deleteLater()
        titles = {}
        if hasattr(self, "win_ref") and hasattr(self.win_ref, "_pages"):
            titles = {p["id"]: p["title"] for p in self.win_ref._pages}
        skip = {"home", "set", "about", "history", "welcome"}
        usage = {(k, titles.get(k, k)): v
                 for k, v in Config.tools_usage().items()
                 if k not in skip and k.split("@")[0] not in HIDDEN_PAGES}
        top = sorted(usage.items(), key=lambda kv: -kv[1])[:5]
        if not top:
            hint = QLabel("使用工具后，这里会统计你的高频工具")
            hint.setObjectName("HintLabel")
            self._foot_body.addWidget(hint)
            self._foot_summary.setText("")
            return
        total = sum(v for _t, v in top)
        self._foot_summary.setText(f"Top{len(top)} · 累计 {total} 次")
        pal = ThemeManager.instance().pal
        maxc = top[0][1]
        acc = pal["accent"]
        for (pid, tname), cnt in top:
            row = QHBoxLayout()
            row.setSpacing(10)
            name = QPushButton(tname)
            name.setObjectName("Ghost")
            name.setCursor(Qt.PointingHandCursor)
            name.setToolTip(f"点击打开「{tname}」（已使用 {cnt} 次）")
            name.setFixedWidth(130)
            name.setStyleSheet("QPushButton{text-align:left;padding:0 4px;}")
            name.clicked.connect(lambda _=False, p=pid: self.navigate(p))
            row.addWidget(name)
            bar = QLabel()
            bar.setFixedHeight(10)
            bw = max(8, int(300 * cnt / maxc))
            bar.setFixedWidth(bw)
            bar.setStyleSheet(f"background:{acc};border-radius:5px;")
            row.addWidget(bar)
            cnt_lab = QLabel(f"{cnt} 次")
            cnt_lab.setObjectName("HintLabel")
            row.addWidget(cnt_lab)
            row.addStretch(1)
            wrap = QWidget()
            wrap.setLayout(row)
            self._foot_body.addWidget(wrap)

    def refresh_recents(self):
        ids = Config.recents()
        win = self.win_ref
        titles = {p["id"]: p["title"] for p in win._pages} if hasattr(win, "_pages") else {}
        for b in self._recent_buttons:
            b.setParent(None)
            b.deleteLater()
        self._recent_buttons = []
        if not ids:
            empty = QLabel("暂无记录 —— 从上方场景入口开始吧")
            empty.setObjectName("HintLabel")
            self.recents_row.addWidget(empty)
            self._recent_buttons.append(empty)
            return
        for pid in ids[:5]:
            base = pid.split("@")[0]
            b = QPushButton(titles.get(base, pid))
            b.setObjectName("Ghost")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, p=pid: self.navigate(p))
            self.recents_row.addWidget(b)
            self._recent_buttons.append(b)
        self.recents_row.addStretch(1)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._center_content()

    def _center_content(self):
        """窗口宽于内容列上限时定宽居中，窄于时铺满"""
        if not hasattr(self, "_content") or not hasattr(self, "_scroll"):
            return
        w = max(460, min(self._content_max, max(self.width(), 460)))
        self._content.setFixedWidth(w)
