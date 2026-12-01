# -*- coding: utf-8 -*-
"""青蛙跳格 · 正午渡塘：QTE 卡点跳格游戏（复刻自 mrzhlf/frog-jump，PySide6 原生重制）

玩法循环（与原作一致）：
  光标在进度条上快速扫动 → 按【空格】（或点击画布任意处）卡点 →
  卡进绿区 = 起跳一格；卡进金色正中 = 完美（连击）；卡偏 = 落水重来。
  每 10 格一座堤岸：渡塘庆祝 + 换时辰/季节/天气 + 难度提升。
  特殊荷叶：漂移荷叶（绿区左右缓移）、沉降荷叶（限时起跳）。

原作为 Vue3 + Three.js 3D；本实现为 QPainter 2D 侧面横版，全部手感参数
（扫动速度/绿区宽度/金核比例/漂移/沉降/塘结构/结算称号）与原作 CFG 一致，
另加：难度三档（立即生效）、生涯统计（累计跳格/总局数/最长连击）。
"""
import math
import random
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QLinearGradient,
                           QPainter, QPainterPath, QPen, QPixmap, QRadialGradient)
from PySide6.QtWidgets import (QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton,
                               QSizePolicy, QVBoxLayout, QWidget)

from app.core.config import Config
from app.ui.widgets import PageTemplate, ghost_btn

# ============================================================
# CFG — 全部数值调参（与原作一致；难度档只缩放 SWEEP/ZONE 初始值）
# ============================================================
CFG = {
    "SWEEP0": 1.05, "SWEEP_MIN": 0.55, "SWEEP_DECAY": 0.016, "SWEEP_POND": 0.02,
    "ZONE_W0": 0.30, "ZONE_W_MIN": 0.11, "ZONE_W_DECAY": 0.005,
    "CORE_RATIO": 0.36, "BANK_ZONE_W": 0.42, "BANK_SWEEP": 1.18,
    "DRIFT_FROM": 8, "DRIFT_CHANCE": 0.30,
    "DRIFT_AMP0": 0.05, "DRIFT_AMP1": 0.11, "DRIFT_SPEED0": 0.8, "DRIFT_SPEED1": 1.5,
    "SINK_FROM": 14, "SINK_CHANCE": 0.22, "SINK_TIME": 3.4,
    "POND_SIZE": 10,
    "JUMP_T": 0.55,
    "CAM_LERP": 4.5,
    "TIERS": [
        {"min": 50, "icon": "👑", "title": "传奇蛙皇", "sub": "荷塘传说，一跳封神！"},
        {"min": 30, "icon": "🥇", "title": "跳格大师", "sub": "光标就是你的节拍器。"},
        {"min": 20, "icon": "🥈", "title": "荷塘健将", "sub": "这片荷塘已经拦不住你了。"},
        {"min": 12, "icon": "🥉", "title": "小有身手", "sub": "小伙伴都在问你练了多久。"},
        {"min": 6, "icon": "🌱", "title": "初出茅庐", "sub": "节奏已经摸到一点了，继续！"},
        {"min": 0, "icon": "💧", "title": "落水新手", "sub": "看准绿区再出手，别急着按。"},
    ],
}

DIFFS = {
    "轻松": {"sweep": 1.32, "zone": 0.38, "min_w": 0.15},
    "标准": {"sweep": 1.05, "zone": 0.30, "min_w": 0.11},
    "硬核": {"sweep": 0.82, "zone": 0.25, "min_w": 0.09},
}

PHASES = [
    {"key": "noon", "name": "正午", "skyTop": "#3d9be9", "skyBot": "#bfe8ff",
     "water": "#1a7a68", "waterLite": "#46b19a", "star": 0.0, "sun": "#fff6cf"},
    {"key": "dusk", "name": "夕阳", "skyTop": "#8a5a9e", "skyBot": "#ffb36b",
     "water": "#3d5f6e", "waterLite": "#c97e57", "star": 0.22, "sun": "#ff8f5e"},
    {"key": "night", "name": "夜晚", "skyTop": "#0a1230", "skyBot": "#1d3a52",
     "water": "#0d2b33", "waterLite": "#265a63", "star": 1.0, "sun": "#e8ecff"},
    {"key": "dawn", "name": "清晨", "skyTop": "#7ec8e3", "skyBot": "#ffe9c9",
     "water": "#16695c", "waterLite": "#3fa08b", "star": 0.0, "sun": "#fff0bd"},
]

SEASONS = {
    "summer": {"name": "夏", "pads": ["#3e9e4f", "#46a856", "#3a996b"],
               "flower": "#ff8fb3", "flake": None, "hill": "#2f6b46"},
    "autumn": {"name": "秋", "pads": ["#8fa04a", "#9a9a44", "#7d9a55"],
               "flower": None, "flake": "#d98f4e", "hill": "#6b5a2f"},
    "winter": {"name": "冬", "pads": ["#7fa887", "#8ab091", "#74998a"],
               "flower": None, "flake": "#ffffff", "hill": "#3d5560"},
    "spring": {"name": "春", "pads": ["#4fae72", "#57b97b", "#48a86a"],
               "flower": "#ffb7cf", "flake": "#ffb7cf", "hill": "#33664a"},
}

SCENARIOS = [
    {"time": 0, "season": "summer", "weather": "clear", "toast": "☀️ 盛夏正午，蚊虫正欢"},
    {"time": 1, "season": "autumn", "weather": "clear", "toast": "🍂 夕阳西沉，把荷塘染成金色"},
    {"time": 2, "season": "winter", "weather": "snow", "toast": "❄️ 雪夜的荷塘，安静得能听见落雪"},
    {"time": 3, "season": "spring", "weather": "rain", "toast": "🌧 暮春清晨，细雨落进荷塘"},
    {"time": 0, "season": "spring", "weather": "clear", "toast": "🌸 春日正午，荷尖初绽"},
    {"time": 1, "season": "summer", "weather": "rain", "toast": "⛈ 夏日雷雨，看好脚下！"},
    {"time": 2, "season": "autumn", "weather": "clear", "toast": "🍁 秋夜萤火，落叶飘飘"},
    {"time": 3, "season": "winter", "weather": "snow", "toast": "🌨 冬日清晨，踏雪跳塘"},
]


def _tri(t):
    m = t % 2.0
    return m if m < 1 else 2 - m


def _clamp(v, a, b):
    return a if v < a else (b if v > b else v)


def _lerp(a, b, t):
    return a + (b - a) * t


def _damp(a, b, k, dt):
    return _lerp(a, b, 1 - math.exp(-k * dt))


def _mix_color(c1: QColor, c2: QColor, t: float) -> QColor:
    return QColor(round(_lerp(c1.red(), c2.red(), t)),
                  round(_lerp(c1.green(), c2.green(), t)),
                  round(_lerp(c1.blue(), c2.blue(), t)))


class _Slot:
    """站点：荷叶或堤岸"""
    __slots__ = ("idx", "x", "z", "base_z", "r", "top_y", "bank", "moving",
                 "amp_z", "spd", "ph", "sinking", "sink_k", "flower")

    def __init__(self, idx, x, z, r, bank):
        self.idx, self.x, self.z, self.base_z, self.r = idx, x, z, z, r
        self.bank = bank
        self.top_y = 0.56 if bank else 0.09
        self.moving = False
        self.amp_z = 0.0
        self.spd = random.uniform(1.0, 1.6)
        self.ph = random.uniform(0, math.pi * 2)
        self.sinking = False
        self.sink_k = 0.0
        self.flower = random.random() < 0.4


class FrogJumpCanvas(QWidget):
    """游戏舞台：世界渲染 + 引擎状态机 + HUD/QTE 全部自绘"""

    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.setMinimumHeight(430)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("点击画布任意处 或 按【空格】卡点起跳")
        self._sfx = page.sfx

        self.diff_name = Config.get("frog/diff", "标准")
        if self.diff_name not in DIFFS:
            self.diff_name = "标准"
        self._rng = random.Random()
        self.daily = False

        # ---- 对局状态 ----
        self.screen = "start"       # start | play | over
        self.score = 0
        self.best = int(Config.get("frog/best", 0) or 0)
        self.combo = 0
        self.max_combo = 0
        self.perfects = 0
        self.jumps = 0
        self.pond_idx = 1
        self.pad_in_pond = 0
        self.scene_name = "夏 · 正午 ☀️"
        self.paused = False
        self.tutorial = not bool(Config.get("frog/tutorial_seen", False))
        self.games = int(Config.get("frog/games", 0) or 0)
        self.total_score = int(Config.get("frog/total_score", 0) or 0)
        self.lifetime_combo = int(Config.get("frog/lifetime_combo", 0) or 0)

        # QTE
        self.q_active = True
        self.q_marker = 0.0
        self.q_zone_c = 0.5
        self.q_zone_w = 0.3
        self.q_moving = False
        self.q_result = ""
        self.q_result_text = ""
        self.q_sink_left = -1.0

        # 引擎内部
        self.slots: list[_Slot | None] = []
        self.spawned = 0
        self.cur = 0
        self.landed = 0
        self.state = "aim"
        self.time = 0.0
        self.cam_x = 0.0
        self.stand_off = 0.0
        self.sink_deadline = -1.0
        self.fail_t = -1.0
        self.shake = 0.0
        self.fly = None
        self.fail = None
        self._idle_croak = random.uniform(2, 5)
        self._croak_t = 0.0
        self._pending_perfect = False
        self._thunder_t = 99.0
        self._flash = 0.0
        self.weather = "clear"
        self.phase_idx = 0
        self.season_key = "summer"
        self._cur_sky_top = QColor(PHASES[0]["skyTop"])
        self._cur_sky_bot = QColor(PHASES[0]["skyBot"])
        self._cur_water = QColor(PHASES[0]["water"])
        self._cur_lite = QColor(PHASES[0]["waterLite"])

        self.popups = []
        self.toasts = []
        self._ripple = []
        self._splash = []
        self._confetti = []
        self._stars = [(random.random(), random.random() * 0.55,
                        random.uniform(1.2, 2.4)) for _ in range(90)]
        self._fireflies = [(random.random(), random.uniform(0.45, 0.62),
                            random.uniform(0, 6.28)) for _ in range(26)]
        self._deco = []

        self._reset_world()

        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ---------------- 生命周期 ----------------
    def start_game(self):
        self._rng = random.Random()
        self.daily = False
        self._reset_world()
        self.screen = "play"
        self.paused = False
        if self.tutorial and self.landed >= 1:
            self.tutorial = False
        self.page.on_screen()
        self.setFocus()

    def to_home(self):
        self._reset_world()
        self.screen = "start"
        self.page.on_screen()

    def start_daily(self):
        """每日挑战：以日期为种子的固定关卡，成绩记入当日最佳与连续天数"""
        today = time.strftime("%Y%m%d")
        self._rng = random.Random(int(today) * 7919)
        self.daily = True
        self._reset_world()
        self.screen = "play"
        self.paused = False
        self.page.on_screen()
        self.setFocus()

    def _daily_streak(self):
        import datetime as _dt
        day = _dt.date.today()
        streak = 0
        for _i in range(400):
            key = f"frog/daily/{day.strftime('%Y%m%d')}"
            if Config.get(key, 0):
                streak += 1
            elif _i > 0:
                break
            day -= _dt.timedelta(days=1)
        return streak

    def set_difficulty(self, name, announce=True):
        self.diff_name = name if name in DIFFS else "标准"
        Config.set("frog/diff", self.diff_name)
        if self.screen == "start":
            self._reset_world()          # 开始页立即用新难度
        if announce:
            self.page.toast(f"难度已切换：{self.diff_name}"
                            + ("（本局继续，下一局生效）" if self.screen == "play" else ""),
                            "info")

    def _diff(self):
        return DIFFS[self.diff_name]

    def _reset_world(self):
        self.slots = []
        self.spawned = 0
        self.cur = 0
        self.landed = 0
        self.state = "aim"
        self.cam_x = 0.0
        self.stand_off = 0.0
        self.sink_deadline = -1.0
        self.fail_t = -1.0
        self.shake = 0.0
        self.fly = None
        self.fail = None
        self._pending_perfect = False
        self.score = 0
        self.combo = 0
        self.max_combo = 0
        self.perfects = 0
        self.jumps = 0
        self.pond_idx = 1
        self.pad_in_pond = 0
        self.paused = False
        self.weather = "clear"
        self._thunder_t = 99.0
        self._flash = 0.0
        self.q_result = ""
        self.q_result_text = ""
        self._apply_scene(1, False)
        self._spawn_slot()
        while self.spawned < 4:
            self._spawn_slot()
        self.cam_x = self.slots[0].x
        self._new_qte()

    # ---------------- 站点生成 ----------------
    def _spawn_slot(self):
        rng = self._rng
        idx = self.spawned
        self.spawned += 1
        is_bank = idx % CFG["POND_SIZE"] == 0
        prev = self.slots[idx - 1] if idx > 0 else None
        if prev is None:
            x, z, r = 0.0, 0.0, 2.3
        elif is_bank:
            x, z, r = prev.x + rng.uniform(2.5, 3.0), 0.0, 2.3
        else:
            ramp = _clamp(idx / 30, 0, 1)
            gap = rng.uniform(1.7, _lerp(2.6, 3.4, ramp))
            x = prev.x + gap
            z = rng.uniform(-0.55, 0.55)
            r = _clamp(1.22 - idx * 0.012, 0.85, 1.22) * rng.uniform(0.94, 1.06)
        slot = _Slot(idx, x, z, r, is_bank)
        if not is_bank:
            if idx >= CFG["DRIFT_FROM"] and rng.random() < CFG["DRIFT_CHANCE"]:
                slot.moving = True
                slot.amp_z = _lerp(0.6, 1.2, _clamp(idx / 40, 0, 1))
            elif idx >= CFG["SINK_FROM"] and rng.random() < CFG["SINK_CHANCE"]:
                slot.sinking = True
            if rng.random() < 0.55:
                for _d in range(2 if rng.random() < 0.3 else 1):
                    self._deco.append([
                        x + rng.uniform(-7, 13),
                        z + (1 if rng.random() < 0.5 else -1) * rng.uniform(6, 15),
                        rng.uniform(0.8, 1.5)])
        self.slots.append(slot)

    def _ensure_slots(self):
        while self.spawned < self.cur + 4:
            self._spawn_slot()
        if self.cur > 6 and len(self._deco) > 46:
            del self._deco[:20]

    def _slot_y(self, s: _Slot):
        if s.bank:
            return s.top_y
        y = 0.02 + math.sin(self.time * 1.2 + s.idx * 1.7) * 0.028
        if s.sink_k > 0:
            y -= 0.6 * s.sink_k * s.sink_k
        return y + 0.09

    # ---------------- QTE ----------------
    def _new_qte(self):
        nxt = self.slots[self.cur + 1] if self.cur + 1 < len(self.slots) else None
        n = self.landed
        pond = n // CFG["POND_SIZE"]
        d = self._diff()
        self.qte = {
            "elapsed": self._rng.uniform(0, 4),
            "T": max(CFG["SWEEP_MIN"],
                     d["sweep"] - n * CFG["SWEEP_DECAY"] - pond * CFG["SWEEP_POND"]),
            "zc": self._rng.uniform(0.24, 0.76),
            "zw": 0.3,
            "amp": 0.0, "wspeed": 0.0, "ph": random.uniform(0, math.pi * 2),
        }
        if nxt is not None and nxt.bank:
            self.qte["T"] *= CFG["BANK_SWEEP"]
        self.qte["zw"] = (CFG["BANK_ZONE_W"] if (nxt is not None and nxt.bank)
                          else max(d["min_w"], d["zone"] - n * CFG["ZONE_W_DECAY"]))
        self.qte["zc"] = _clamp(self.qte["zc"],
                                self.qte["zw"] / 2 + 0.03, 1 - self.qte["zw"] / 2 - 0.03)
        if nxt is not None and nxt.moving:
            self.qte["amp"] = _clamp(CFG["DRIFT_AMP0"] + n * 0.0012, 0, CFG["DRIFT_AMP1"])
            self.qte["wspeed"] = self._rng.uniform(CFG["DRIFT_SPEED0"], CFG["DRIFT_SPEED1"])
        self.q_active = True
        self.q_zone_c = self.qte["zc"]
        self.q_zone_w = self.qte["zw"]
        self.q_moving = bool(nxt is not None and nxt.moving)
        self.q_result = ""
        self.q_result_text = ""
        self.q_sink_left = -1.0

    def _zone_c(self):
        q = self.qte
        c = q["zc"]
        if q["amp"] > 0:
            c += math.sin(q["elapsed"] * q["wspeed"] + q["ph"]) * q["amp"]
        return _clamp(c, q["zw"] / 2 + 0.02, 1 - q["zw"] / 2 - 0.02)

    # ---------------- 输入 ----------------
    def keyPressEvent(self, e):
        """画布直接接管按键（焦点在画布时）；页面级 QShortcut 兜底"""
        key = e.key()
        if key in (Qt.Key_Space, Qt.Key_Return, Qt.Key_Enter):
            if not e.isAutoRepeat():
                self.page._space()
            return
        if key == Qt.Key_P:
            self.page._toggle_pause()
            return
        if key == Qt.Key_M:
            self.page._toggle_mute()
            return
        if key == Qt.Key_R and not e.isAutoRepeat():
            if self.screen in ("play", "over"):
                self.page._restart()
            return
        super().keyPressEvent(e)

    def mousePressEvent(self, e):
        """画布任意处点击 = 卡点（对齐原作 pointerdown 行为）"""
        if self.screen == "play":
            self.press()
        super().mousePressEvent(e)

    def press(self):
        if self.screen != "play" or self.paused or self.state != "aim":
            return
        m = _tri(self.qte["elapsed"] / self.qte["T"])
        c = self._zone_c()
        zw = self.qte["zw"]
        dist = abs(m - c)
        self.q_marker = m
        self.q_zone_c = c
        self.q_active = False
        if dist <= zw / 2:
            perfect = dist <= zw * CFG["CORE_RATIO"] / 2
            self._pending_perfect = perfect
            self.jumps += 1
            if perfect:
                self.combo += 1
                self.perfects += 1
                self.max_combo = max(self.max_combo, self.combo)
                self.lifetime_combo = max(self.lifetime_combo, self.combo)
                self.q_result = "perfect"
                self.q_result_text = "完美！"
                self._sfx.play("perfect", self.combo)
            else:
                self.combo = 0
                self.q_result = "good"
                self.q_result_text = "稳！"
                self._sfx.play("land")
            self._do_jump(m, c, zw)
        else:
            self.combo = 0
            self.jumps += 1
            self.q_result = "miss"
            self.q_result_text = "落水…"
            self._do_fail(m, c)

    def _do_jump(self, m, c, zw):
        self.state = "fly"
        s_from = self.slots[self.cur]
        nxt = self.slots[self.cur + 1]
        rel = _clamp((m - c) / (zw / 2), -1, 1)
        off_x = 0.0 if nxt.bank else rel * nxt.r * 0.42
        self.fly = {
            "t": 0.0, "T": CFG["JUMP_T"],
            "fx": s_from.x + self.stand_off, "fy": self._slot_y(s_from), "fz": s_from.z,
            "tx": nxt.x + off_x, "ty": nxt.top_y if nxt.bank else 0.1, "tz": nxt.z,
            "peak": 0.85 + min(nxt.x - s_from.x, 3.4) * 0.16,
            "perfect": self._pending_perfect,
        }
        if self.tutorial and self.landed == 0:
            pass

    def _arrive(self):
        slot = self.slots[self.cur + 1]
        self.cur += 1
        self.landed += 1
        self.score = self.landed
        self.pad_in_pond = self.landed % CFG["POND_SIZE"]
        self.stand_off = self.fly["tx"] - slot.x
        txt = "上岸！" if slot.bank else ("完美 +1" if self._pending_perfect else "+1")
        self._popup(txt, "p-perfect" if self._pending_perfect else "p-good",
                    self.fly["tx"], self.fly["ty"] + 1.1)
        self._ripple.append([slot.x, slot.z, slot.r * 2.2, 0.0])
        if slot.bank:
            n = self.landed // CFG["POND_SIZE"]
            self._toast(f"🏕 渡过第 {n} 片荷塘！")
            self._sfx.play("milestone")
            for _i in range(26):
                self._confetti.append([slot.x, slot.z,
                                       random.uniform(-3, 3), random.uniform(-5, -1),
                                       random.choice(["#ff8fb3", "#ffd166", "#7be0ad",
                                                      "#8ec9ff"]), 0.0])
            self._apply_scene(n + 1, True)
        elif slot.sinking:
            self.sink_deadline = self.time + CFG["SINK_TIME"]
            self._toast("⏳ 荷叶正在下沉，快！")
        if self.tutorial and self.landed >= 1:
            self.tutorial = False
            Config.set("frog/tutorial_seen", True)
        self._ensure_slots()
        self._new_qte()
        self.state = "aim"

    def _do_fail(self, m, c):
        self.state = "fail"
        self.combo = 0
        self._sfx.play("splash")
        s_from = self.slots[self.cur]
        nxt = self.slots[self.cur + 1] if self.cur + 1 < len(self.slots) else None
        early = m < c
        gap_x = ((nxt.x if nxt else s_from.x + 2.2) - s_from.x)
        lx = (s_from.x + gap_x * random.uniform(0.3, 0.5) if early
              else (nxt.x if nxt else s_from.x + 2.5) + random.uniform(0.9, 1.5))
        self.fail = {
            "t": 0.0, "phase": "fly",
            "fx": s_from.x + self.stand_off, "fy": self._slot_y(s_from), "fz": s_from.z,
            "tx": lx, "tz": s_from.z + ((nxt.z - s_from.z) * 0.5 if nxt else 0.0),
            "sink_y": 0.0,
        }
        self.fail_t = 1.5
        self.q_result = "miss"
        self.q_result_text = "落水…"
        self.shake = 0.8

    def _game_over(self):
        tier = CFG["TIERS"][-1]
        for t in CFG["TIERS"]:
            if self.score >= t["min"]:
                tier = t
                break
        is_best = self.score > self.best
        if is_best:
            self.best = self.score
            Config.set("frog/best", self.best)
        self.games += 1
        self.total_score += self.score
        Config.set("frog/games", self.games)
        Config.set("frog/total_score", self.total_score)
        Config.set("frog/lifetime_combo", self.lifetime_combo)
        self.over = {"icon": tier["icon"], "title": tier["title"], "sub": tier["sub"],
                     "score": self.score, "is_best": is_best,
                     "max_combo": self.max_combo, "perfects": self.perfects,
                     "jumps": self.jumps, "ponds": self.score // CFG["POND_SIZE"]}
        if self.daily:
            key = f"frog/daily/{time.strftime('%Y%m%d')}"
            prev = int(Config.get(key, 0) or 0)
            Config.set(key, max(prev, self.score))     # 每日最佳落盘
            self.over["daily_best"] = max(prev, self.score)
            self.over["daily_new"] = self.score > prev
            self.over["streak"] = self._daily_streak()
        self._sfx.play("gameover")
        self.screen = "over"
        self.page.on_screen()

    # ---------------- 场景剧本 ----------------
    def _apply_scene(self, pond_num, announce):
        sc = SCENARIOS[(pond_num - 1) % len(SCENARIOS)]
        ph = PHASES[sc["time"]]
        self.phase_idx = sc["time"]
        self.season_key = sc["season"]
        self.weather = sc["weather"]
        self._thunder_t = random.uniform(6, 12)
        self.pond_idx = pond_num
        self.scene_name = (SEASONS[sc["season"]]["name"] + " · " + ph["name"] + " " +
                           ("🌧" if sc["weather"] == "rain" else
                            "❄️" if sc["weather"] == "snow" else
                            "🌙" if ph["key"] == "night" else "☀️"))
        if announce:
            self._toast(sc["toast"])

    def _popup(self, text, cls, wx, wy):
        sx = _clamp(0.30 + (wx - self.cam_x) / 12.0, 0.05, 0.95)
        sy = _clamp(0.62 - wy / 9.0, 0.12, 0.8)
        self.popups.append([text, cls, sx, sy, 0.0])

    def _toast(self, text):
        self.toasts.append([text, 0.0])

    # ---------------- 主循环 ----------------
    def _tick(self):
        dt = 1 / 60.0
        if not self.paused:
            self._update(dt)
        self.update()

    def _update(self, dt):
        self.time += dt
        if self.shake > 0:
            self.shake = max(0.0, self.shake - dt * 2.0)   # 落水震屏衰减（原作移植时漏掉，导致持续晃动）
        ph = PHASES[self.phase_idx]
        k = min(1.0, 1.6 * dt)
        self._cur_sky_top = _mix_color(self._cur_sky_top, QColor(ph["skyTop"]), k)
        self._cur_sky_bot = _mix_color(self._cur_sky_bot, QColor(ph["skyBot"]), k)
        self._cur_water = _mix_color(self._cur_water, QColor(ph["water"]), k)
        self._cur_lite = _mix_color(self._cur_lite, QColor(ph["waterLite"]), k)

        if self.weather == "rain" and self.screen == "play" and not self.paused:
            self._thunder_t -= dt
            if self._thunder_t <= 0:
                self._thunder_t = random.uniform(9, 17)
                self._sfx.play("thunder")
                self._flash = 0.14
        if self._flash > 0:
            self._flash = max(0.0, self._flash - dt)

        for s in self.slots:
            if s is None or s.bank:
                continue
            if s.sink_k > 0 and random.random() < dt * 4:
                self._ripple.append([s.x + random.uniform(-0.3, 0.3),
                                     s.z + random.uniform(-0.3, 0.3), 1.1, 0.0])
        stand = self.slots[self.cur] if self.cur < len(self.slots) else None
        if (stand is not None and not stand.bank and stand.sinking
                and self.sink_deadline > 0 and self.state == "aim"):
            stand.sink_k = _clamp(1 - (self.sink_deadline - self.time) / CFG["SINK_TIME"], 0, 1)

        if self.state == "aim":
            q = self.qte
            q["elapsed"] += dt
            self.q_marker = _tri(q["elapsed"] / q["T"])
            self.q_zone_c = self._zone_c()
            self.q_sink_left = (_clamp((self.sink_deadline - self.time) / CFG["SINK_TIME"], 0, 1)
                                if self.sink_deadline > 0 else -1.0)
            if self.sink_deadline > 0 and self.time >= self.sink_deadline:
                self.sink_deadline = -1.0
                self.q_result = "miss"
                self.q_result_text = "沉没了…"
                self.state = "fail"
                self.combo = 0
                self._sfx.play("splash")
                self.fail = {"t": 0.0, "phase": "sink",
                             "fx": stand.x + self.stand_off, "fy": self._slot_y(stand),
                             "fz": stand.z, "tx": stand.x, "tz": stand.z,
                             "sink_y": 0.0}
                self.fail_t = 1.5
                self.shake = 0.8
            self._idle_croak -= dt
            if self._idle_croak <= 0:
                self._idle_croak = random.uniform(5, 10)
                self._sfx.play("croak", random.randint(0, 2))
                self._croak_t = 0.5                       # 鼓喉演出
            self._croak_t = max(0.0, self._croak_t - dt)
            if self.weather == "rain" and random.random() < dt * 7:
                self._ripple.append([self.cam_x + random.uniform(-5, 9),
                                     random.uniform(-0.4, 0.4),
                                     random.uniform(0.4, 0.9), 0.0])
        elif self.state == "fly":
            self.fly["t"] += dt
            if self.fly["t"] >= self.fly["T"]:
                self.sink_deadline = -1.0
                self._arrive()
        elif self.state == "fail":
            self.fail["t"] += dt
            if self.fail["phase"] == "fly" and self.fail["t"] >= 0.5:
                self.fail["phase"] = "sink"
                self._ripple.append([self.fail["tx"], self.fail["tz"], 3.0, 0.0])
                self._splash.append([self.fail["tx"], self.fail["tz"], 0.0])

        for r in self._ripple:
            r[3] += dt
        self._ripple = [r for r in self._ripple if r[3] < 1.1]
        for s in self._splash:
            s[2] += dt
        self._splash = [s for s in self._splash if s[2] < 0.55]
        for c in self._confetti:
            c[2] += c[3] * dt * 0.3
            c[3] += 9.8 * dt
            c[5] += dt
        self._confetti = [c for c in self._confetti if c[5] < 1.6]
        for p in self.popups:
            p[4] += dt
        self.popups = [p for p in self.popups if p[4] < 1.15]
        for t in self.toasts:
            t[1] += dt
        self.toasts = [t for t in self.toasts if t[1] < 2.8]

        self.cam_x = _damp(self.cam_x, self._frog_draw_x(), CFG["CAM_LERP"], dt)

        if self.fail_t > 0:
            self.fail_t -= dt
            if self.fail_t <= 0:
                self.fail_t = -1
                self._game_over()

    def _frog_draw_x(self):
        if self.state == "fly" and self.fly:
            f = self.fly
            kk = _clamp(f["t"] / f["T"], 0, 1)
            return _lerp(f["fx"], f["tx"], kk)
        if self.state == "fail" and self.fail:
            f = self.fail
            if f["phase"] == "fly":
                kk = _clamp(f["t"] / 0.5, 0, 1)
                return _lerp(f["fx"], f["tx"], kk)
            return f["tx"]
        stand = self.slots[self.cur] if self.cur < len(self.slots) else None
        return (stand.x + self.stand_off) if stand else self.cam_x

    def _frog_draw_state(self):
        if self.state == "fly" and self.fly:
            f = self.fly
            kk = _clamp(f["t"] / f["T"], 0, 1)
            x = _lerp(f["fx"], f["tx"], kk)
            y = _lerp(f["fy"], f["ty"], kk) + f["peak"] * math.sin(math.pi * kk)
            return x, y, _lerp(f["fz"], f["tz"], kk), "fly", kk
        if self.state == "fail" and self.fail:
            f = self.fail
            if f["phase"] == "fly":
                kk = _clamp(f["t"] / 0.5, 0, 1)
                x = _lerp(f["fx"], f["tx"], kk)
                y = _lerp(f["fy"], 0.02, kk) + 0.9 * math.sin(math.pi * kk)
                return x, y, f["fz"], "fly", kk
            return f["tx"], -f["sink_y"], f["tz"], "dead", 1.0
        stand = self.slots[self.cur] if self.cur < len(self.slots) else None
        if stand is None:
            return self.cam_x, 0.1, 0.0, "idle", 0.0
        return (stand.x + self.stand_off, self._slot_y(stand), stand.z,
                "charge" if self.state == "aim" else "idle", 0.0)

    # ============================================================
    #                        渲 染
    # ============================================================
    def _cached_layer(self, key, w, h, render):
        """分层缓存：key 未变直接复用位图（天空/树线/水面底/暗角等慢变层）"""
        cached = getattr(self, "_layer_cache", None)
        if cached is None:
            cached = self._layer_cache = {}
        hit = cached.get(key)
        if hit is not None and hit.width() == w and hit.height() == h:
            return hit
        pm = QPixmap(w, h)
        pm.fill(Qt.transparent)
        pr = QPainter(pm)
        pr.setRenderHint(QPainter.Antialiasing, True)
        render(pr)
        pr.end()
        cached[key] = pm
        if len(cached) > 12:               # 防膨胀：换主题/换塘时旧键自动淘汰
            for k in list(cached.keys())[:-12]:
                cached.pop(k, None)
        return pm

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        W, H = self.width(), self.height()
        if W < 40 or H < 40:
            return

        water_y = H * 0.70
        px_x = max(64.0, W / 11.5)
        shake_x = random.uniform(-1, 1) * 0.02 * self.shake * px_x
        shake_y = random.uniform(-1, 1) * 6 * self.shake
        cam_off = self.cam_x * px_x + shake_x

        def sx_of(wx):
            return W * 0.30 + (wx - self.cam_x) * px_x + shake_x

        def sy_of(wy, wz):
            return water_y + wz * 22 - wy * 96 + shake_y

        ph = PHASES[self.phase_idx]
        season = SEASONS[self.season_key]

        # ---- 天空 + 星星（缓存层：仅时辰/尺寸变化时重绘）----
        sky_key = ("sky", W, H, self.phase_idx, self.season_key,
                   round(self._cur_sky_top.red() / 24),
                   round(self._cur_sky_bot.red() / 24))
        sky_pm = self._cached_layer(sky_key, W, int(water_y) + 6,
                                    lambda pr: self._render_sky(pr, W, water_y))
        p.drawPixmap(0, 0, sky_pm)
        star_a = PHASES[self.phase_idx]["star"]
        if star_a > 0.01:
            stars_pm = self._cached_layer(("stars", W, self.phase_idx),
                                          W, int(water_y) + 6,
                                          lambda pr: self._render_stars(pr, W, water_y))
            p.setOpacity(star_a * (0.72 + 0.28 * math.sin(self.time * 2)))
            p.drawPixmap(0, 0, stars_pm)
            p.setOpacity(1.0)

        # ---- 日月（动态：随塘内进度沿弧线起落）----
        prog = (self.landed % CFG["POND_SIZE"]) / CFG["POND_SIZE"]
        sun_col = QColor(ph["sun"])
        arc_t = 0.15 + prog * 0.7
        arc_x = W * (0.12 + arc_t * 0.76)
        arc_y = water_y * 0.62 - math.sin(math.pi * arc_t) * water_y * 0.52
        glow = QRadialGradient(arc_x, arc_y, 66)
        gc = QColor(sun_col)
        gc.setAlpha(110)
        glow.setColorAt(0.0, gc)
        glow.setColorAt(1.0, QColor(255, 255, 255, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(glow))
        p.drawEllipse(QPointF(arc_x, arc_y), 66, 66)
        p.setBrush(sun_col)
        r_sun = 30 if ph["key"] != "night" else 24
        p.drawEllipse(QPointF(arc_x, arc_y), r_sun, r_sun)
        if ph["key"] == "night":
            p.setBrush(self._cur_sky_top)
            p.drawEllipse(QPointF(arc_x - 10, arc_y - 6), r_sun - 4, r_sun - 4)

        # ---- 远景树线剪影（缓存条带，随镜头平移循环 blit）----
        hill_c = _mix_color(QColor(season["hill"]), self._cur_sky_bot, 0.35)
        tl_key = ("tree", W, self.season_key, round(hill_c.red() / 16))
        tl_pm = self._cached_layer(tl_key, W + 520, 90,
                                   lambda pr: self._render_treeline(pr, W + 520, hill_c))
        shift = int(self.cam_x * 14) % 520
        p.drawPixmap(int(-shift) - 10, int(water_y) - 78, tl_pm)

        # ---- 水面：缓存底图 blit；下面画动态层（涌浪/日光/波纹/闪点）----
        water_key = ("water", W, H, self.phase_idx,
                     round(self._cur_water.red() / 24),
                     round(self._cur_lite.red() / 24))
        water_pm = self._cached_layer(water_key, W, H - int(water_y),
                                      lambda pr: self._render_water(pr, W, H, water_y))
        p.drawPixmap(0, int(water_y), water_pm)
        # 水天线高光
        p.setPen(QPen(_mix_color(self._cur_lite, QColor("#ffffff"), 0.55), 2))
        p.drawLine(QPointF(0, water_y), QPointF(W, water_y))
        # 大涌浪软带（3 条宽椭圆带，慢速漂移，营造水体积感）
        lite_soft = _mix_color(self._cur_lite, self._cur_water, 0.55)
        for i in range(3):
            by = water_y + 14 + (H - water_y - 34) * (0.22 + 0.33 * i)
            bc = QColor(lite_soft)
            bc.setAlpha(30 - i * 7)
            span = W * (0.75 + 0.25 * i)
            spd = 10 + i * 7
            off = ((self.time * spd - cam_off * (0.10 + 0.07 * i)) % (span * 2))
            p.setPen(Qt.NoPen)
            p.setBrush(bc)
            for k in (-1, 0, 1):
                p.drawEllipse(QPointF(off + k * span - span / 2, by),
                              span * 0.55, 8 - i * 1.8)
        # 日光水路（两段式碎光，随机闪烁）
        p.setPen(Qt.NoPen)
        for i in range(16):
            t = i / 15.0
            gy = water_y + 7 + (H - water_y - 16) * t
            gspread = 18 + t * 130
            gxc = arc_x + math.sin(self.time * 1.1 + i * 1.7) * (7 + t * 20)
            tw = 0.55 + 0.45 * math.sin(self.time * 6 + i * 2.6)
            gc2 = QColor(sun_col)
            gc2.setAlpha(int((95 * (1 - t) + 24) * tw))
            p.setBrush(gc2)
            p.drawEllipse(QPointF(gxc, gy),
                          gspread * 0.5 * (0.55 + 0.45 * tw), 2.4)
        # 双层视差波纹虚线（每层合并成一条 QPainterPath，2 次 drawPath）
        for layer, (n_d, ln0, alpha, spd, y0_frac) in enumerate((
                (16, 30, 60, 0.16, 0.30), (11, 52, 84, 0.42, 0.62))):
            wave_path = QPainterPath()
            for i in range(n_d):
                f = i / max(1, n_d - 1)
                ly = water_y + 8 + (H - water_y - 20) * (y0_frac + f * (1 - y0_frac))
                span = ln0 + f * 26
                off = ((-cam_off * spd + self.time * 14 * (layer + 1)) % (span * 2))
                y_wave = ly + math.sin(self.time * 1.4 + i * 1.9 + layer) * 2.2
                wave_path.moveTo(-span + off, y_wave)
                wave_path.lineTo(-span + off + span, y_wave)
                wave_path.moveTo(-span + off + span * 1.4, y_wave + 9)
                wave_path.lineTo(-span + off + span * 2.2, y_wave + 9)
            lc = QColor(self._cur_lite)
            lc.setAlpha(int(alpha * 0.8))
            p.setPen(QPen(lc, 2))
            p.drawPath(wave_path)
        # 随机亮闪点
        p.setPen(Qt.NoPen)
        for i in range(12):
            tw2 = math.sin(self.time * 5 + i * 3.1)
            if tw2 <= 0.86:
                continue
            sxp = ((i * 211 + self.time * 22) % W)
            syp = water_y + 12 + ((i * 127) % int(H - water_y - 24))
            spc = QColor(255, 255, 255, int(150 * (tw2 - 0.86) / 0.14))
            p.setBrush(spc)
            p.drawEllipse(QPointF(sxp, syp), 1.8, 1.8)

        # ---- 天气粒子 ----
        flake = season["flake"]
        if self.weather == "rain":
            p.setPen(QPen(QColor(200, 220, 255, 130), 2))
            for i in range(60):
                rx = ((i * 137 + self.time * 900 * (0.7 + (i % 5) * 0.12)) % (W + 80)) - 40
                ry = ((i * 89 + self.time * 760) % (water_y + 30))
                p.drawLine(QPointF(rx, ry), QPointF(rx - 7, ry + 16))
        elif self.weather == "snow" or (flake and self.weather == "clear"):
            fc = QColor(flake or "#ffffff")
            fc.setAlpha(190)
            p.setPen(Qt.NoPen)
            p.setBrush(fc)
            for i in range(46):
                fx2 = ((i * 173 + math.sin(self.time * 0.8 + i) * 46
                        + self.time * 34 * (0.6 + (i % 4) * 0.16)) % (W + 60)) - 30
                fy2 = ((i * 97 + self.time * 60 * (0.5 + (i % 5) * 0.18)) % (water_y + 20))
                p.drawEllipse(QPointF(fx2, fy2), 2.4, 2.4)
        if ph["key"] in ("night", "dusk"):
            for i, (fx, fy, fph) in enumerate(self._fireflies):
                tw = 0.5 + 0.5 * math.sin(self.time * 2.6 + fph)
                fx2 = (fx * W + math.sin(self.time * 0.9 + fph) * 40
                       - cam_off * 0.06) % W
                fc = QColor(255, 240, 150, int(180 * tw))
                p.setPen(Qt.NoPen)
                p.setBrush(fc)
                p.drawEllipse(QPointF(fx2, fy * H), 2.6, 2.6)

        # ---- 涟漪 ----
        for rx, rz, rr, age in self._ripple:
            t = age / 1.1
            rxx = sx_of(rx)
            ryy = sy_of(0, rz)
            rr2 = (rr * px_x * 0.5) * (0.4 + t)
            rc = QColor(self._cur_lite)
            rc.setAlpha(int(150 * (1 - t)))
            p.setPen(QPen(rc, 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(QPointF(rxx, ryy), rr2, rr2 * 0.34)

        # ---- 远景荷叶（按透明度分桶批量绘制：46 次调用 → 3 次 drawPath）----
        deco_buckets = {}
        for dx, dz, dr in self._deco:
            dxx = sx_of(dx)
            if dxx < -80 or dxx > W + 80:
                continue
            dyy = sy_of(0.0, dz)
            rr = dr * px_x * 0.8
            far = 1.0 - min(0.42, abs(dz) / 15.0)
            bucket = int(far * 2)              # 0/1/2 三档
            el = QRectF(dxx - rr, dyy - rr * 0.32, rr * 2, rr * 0.64)
            deco_buckets.setdefault(bucket, []).append(el)
        for bucket, rects in deco_buckets.items():
            path = QPainterPath()
            for el in rects:
                path.addEllipse(el)
            cc = QColor(season["pads"][0])
            cc.setAlpha(int(255 * (0.58 + 0.42 * bucket / 2)))
            p.setPen(Qt.NoPen)
            p.setBrush(cc)
            p.drawPath(path)

        # ---- 前景芦苇（左右下角，季节色）----
        reed_c = _mix_color(QColor(season["pads"][0]), QColor("#1d3a24"), 0.45)
        p.setPen(QPen(reed_c, 2.4))
        for base_x, lean, n in ((W * 0.02, 1, 5), (W * 0.97, -1, 4)):
            for i in range(n):
                bx = base_x + i * 9 * lean
                hh = 46 + (i * 13) % 30
                sway = math.sin(self.time * 1.3 + i * 2.1) * 6
                p.drawLine(QPointF(bx, H), QPointF(bx + lean * 8 + sway, H - hh))

        # ---- 荷叶与堤岸 ----
        draw_slots = [s for s in self.slots if s is not None
                      and -3 < s.x - self.cam_x < 14]
        draw_slots.sort(key=lambda s: -s.z)
        for s in draw_slots:
            sxx = sx_of(s.x)
            syy = sy_of(self._slot_y(s), s.z)
            if s.bank:
                self._paint_bank(p, sxx, syy, s)
            else:
                self._paint_pad(p, sxx, syy, s, season)

        # ---- 沉降警示圈 ----
        if self.q_sink_left >= 0 and self.state == "aim":
            stand = self.slots[self.cur]
            if stand is not None:
                sxx, syy = sx_of(stand.x), sy_of(0, stand.z)
                warn = QColor(255, 90, 90, int(120 * (1 - self.q_sink_left) + 40))
                p.setPen(QPen(warn, 3))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QPointF(sxx, syy), stand.r * px_x * 1.15,
                              stand.r * px_x * 0.4)

        # ---- 水花 ----
        for fx, fz, age in self._splash:
            t = age / 0.55
            fxx, fyy = sx_of(fx), sy_of(0, fz)
            wc = QColor(235, 250, 250, int(220 * (1 - t)))
            p.setPen(Qt.NoPen)
            p.setBrush(wc)
            for k in range(7):
                ang = math.pi * (k / 6.0) + 0.4
                dd = 26 * math.sin(math.pi * t) * (0.6 + 0.08 * k)
                p.drawEllipse(QPointF(fxx - dd * math.cos(ang),
                                      fyy - dd * math.sin(ang) * 1.6), 3.4, 3.4)

        # ---- 彩带 ----
        for cx, cz, vx, vy, col, age in self._confetti:
            cxx = sx_of(cx + vx * age * 0.3)
            cyy = sy_of(0.9 + vy * age + 4.9 * age * age, cz)
            cc = QColor(col)
            cc.setAlpha(int(255 * (1 - age / 1.6)))
            p.setPen(Qt.NoPen)
            p.setBrush(cc)
            p.save()
            p.translate(cxx, cyy)
            p.rotate(age * 300)
            p.drawRect(-4, -2, 8, 4)
            p.restore()

        # ---- 青蛙 ----
        fx, fy, fz, pose, kk = self._frog_draw_state()
        self._paint_frog(p, sx_of(fx), sy_of(fy, fz), px_x, pose, kk)

        # ---- 伪阴影 ----
        if pose != "dead":
            sh_y = sy_of(0.045, fz)
            shx = sx_of(fx)
            sc = _clamp(0.34 - fy * 0.09, 0.08, 0.34)
            sc_c = QColor(6, 40, 24, int(255 * sc))
            p.setPen(Qt.NoPen)
            p.setBrush(sc_c)
            p.drawEllipse(QPointF(shx, sh_y), px_x * 0.42 * (1 + fy * 0.1),
                          px_x * 0.42 * 0.34 * (1 + fy * 0.1))

        # ---- 雷雨白闪 ----
        if self._flash > 0:
            p.fillRect(0, 0, W, H, QColor(255, 255, 255, int(150 * self._flash / 0.14)))

        # ---- 暗角（缓存层）----
        vig_key = ("vig", W, H)
        vig_pm = self._cached_layer(vig_key, W, H, self._render_vignette)
        p.drawPixmap(0, 0, vig_pm)

        if self.screen == "play":
            self._paint_hud(p, W, H)
        p.end()

    # ---------------- 缓存层渲染器 ----------------
    def _render_sky(self, pr, W, water_y):
        """天空渐变底图"""
        sky = QLinearGradient(0, 0, 0, water_y)
        sky.setColorAt(0.0, self._cur_sky_top)
        sky.setColorAt(1.0, self._cur_sky_bot)
        pr.fillRect(0, 0, W, int(water_y) + 6, QBrush(sky))

    def _render_stars(self, pr, W, water_y):
        """星空底图（透明层，blit 时整体调透明度做闪烁）"""
        pr.setPen(Qt.NoPen)
        for sx, sy, sr in self._stars:
            pr.setBrush(QColor(255, 255, 235, 210))
            pr.drawEllipse(QPointF(sx * W, sy * water_y), sr, sr)

    def _render_treeline(self, pr, TW, hill_c):
        """树线剪影条带（宽 W+520，滚动时循环 blit）"""
        from PySide6.QtGui import QPainterPath
        path = QPainterPath()
        base = 88
        path.moveTo(-10, base)
        steps = max(28, TW // 20)
        for i in range(steps + 1):
            x = -10 + (TW + 20) * i / steps
            hh = (16 + 11 * math.sin(x * 0.012)
                  + 8 * math.sin(x * 0.031 + 1.7)
                  + 5 * math.sin(x * 0.07 + 0.6))
            path.lineTo(x, base - max(8, hh))
        path.lineTo(TW + 10, base)
        path.lineTo(TW + 10, base + 6)
        path.lineTo(-10, base + 6)
        path.closeSubpath()
        pr.setPen(Qt.NoPen)
        pr.setBrush(hill_c)
        pr.drawPath(path)

    def _render_water(self, pr, W, H, water_y):
        """水面三层渐变底图（渐变坐标用 pixmap 本地坐标）"""
        h_local = H - int(water_y)
        water = QLinearGradient(0, 0, 0, h_local)
        water.setColorAt(0.0, _mix_color(self._cur_lite, self._cur_water, 0.30))
        water.setColorAt(0.5, self._cur_water)
        water.setColorAt(1.0, _mix_color(self._cur_water, QColor("#05201c"), 0.55))
        pr.fillRect(0, 0, W, h_local, QBrush(water))

    def _render_vignette(self, pr):
        W, H = self.width(), self.height()
        vig = QRadialGradient(W / 2, H / 2, max(W, H) * 0.72)
        vig.setColorAt(0.55, QColor(0, 0, 0, 0))
        vig.setColorAt(1.0, QColor(0, 10, 5, 90))
        pr.setPen(Qt.NoPen)
        pr.setBrush(QBrush(vig))
        pr.drawRect(0, 0, W, H)

    def _paint_pad(self, p, sxx, syy, s, season):
        rx = s.r * 0.62 * max(52.0, self.width() / 11.5)
        ry = rx * 0.34
        cols = season["pads"]
        c1 = QColor(cols[s.idx % len(cols)])
        edge = _mix_color(c1, QColor("#0d2b22"), 0.5)
        p.setPen(Qt.NoPen)
        # 水面阴影
        sc = QColor(0, 22, 16, 100)
        p.setBrush(sc)
        p.drawEllipse(QPointF(sxx + 3, syy + ry * 0.9), rx * 0.96, ry * 0.78)
        # 叶盘（径向渐变：中心亮 → 边缘深）
        pg = QRadialGradient(sxx - rx * 0.2, syy - ry * 0.4, rx * 1.4)
        pg.setColorAt(0.0, _mix_color(c1, QColor("#ffffff"), 0.26))
        pg.setColorAt(0.62, c1)
        pg.setColorAt(1.0, _mix_color(c1, QColor("#0d2b22"), 0.42))
        p.setBrush(QBrush(pg))
        p.drawEllipse(QPointF(sxx, syy), rx, ry)
        # 叶缘描边
        p.setPen(QPen(edge, 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(sxx, syy), rx, ry)
        # 叶脉缺口
        p.setPen(Qt.NoPen)
        p.setBrush(edge)
        p.drawPie(QRectF(sxx - rx, syy - ry, rx * 2, ry * 2),
                  int(-16 * 16), int(28 * 16))
        # 叶脉线
        p.setPen(QPen(_mix_color(c1, QColor("#0d2b22"), 0.35), 1.1))
        for ang in (-46, -12, 22, 58):
            import math as _m
            ex = sxx + rx * 0.82 * math.cos(math.radians(ang))
            eyy = syy + ry * 0.82 * math.sin(math.radians(ang))
            p.drawLine(QPointF(sxx, syy), QPointF(ex, eyy))
        # 荷花
        if s.flower and season["flower"]:
            fl = QColor(season["flower"])
            p.setBrush(fl)
            p.drawEllipse(QPointF(sxx + rx * 0.32, syy - ry * 1.05), rx * 0.13, ry * 0.5)
            p.setBrush(_mix_color(fl, QColor("#ffffff"), 0.45))
            p.drawEllipse(QPointF(sxx + rx * 0.32, syy - ry * 1.22), rx * 0.085, ry * 0.3)

    def _paint_bank(self, p, sxx, syy, s):
        rx = s.r * max(52.0, self.width() / 11.5)
        p.setPen(Qt.NoPen)
        # 土坡（渐变）
        bg = QLinearGradient(sxx, syy - 8, sxx, syy + 30)
        bg.setColorAt(0.0, QColor("#d3bb8c"))
        bg.setColorAt(1.0, QColor("#a98f60"))
        p.setBrush(QBrush(bg))
        p.drawEllipse(QPointF(sxx, syy + 8), rx, rx * 0.3)
        # 木纹路面
        p.setBrush(QColor("#c2a771"))
        p.drawEllipse(QPointF(sxx, syy + 2), rx * 0.72, rx * 0.17)
        p.setPen(QPen(QColor("#a08550"), 1.4))
        for i in (-2, 0, 2):
            p.drawLine(QPointF(sxx + i * rx * 0.16, syy - 4),
                       QPointF(sxx + i * rx * 0.16, syy + 8))
        # 草沿
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#5d8a4a"))
        p.drawEllipse(QPointF(sxx, syy - 6), rx * 0.99, rx * 0.19)
        # 小旗
        p.setPen(QPen(QColor("#8a6a3a"), 3))
        p.drawLine(QPointF(sxx + rx * 0.4, syy - 10), QPointF(sxx + rx * 0.4, syy - 46))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#E5484D"))
        p.drawPolygon([QPointF(sxx + rx * 0.4, syy - 46),
                       QPointF(sxx + rx * 0.4 + 26, syy - 38),
                       QPointF(sxx + rx * 0.4, syy - 30)])

    def _paint_frog(self, p, cx, cy, px_x, pose, kk):
        """侧面青蛙（美术重制）：头身联合轮廓 + 深色描边 + 大眼眼神光 +
        微笑嘴线 + 前后脚趾 + 鸣叫鼓喉；姿态：idle/charge/fly/dead"""
        base_r = max(20.0, px_x * 0.34)
        breathe = 1.0 + (0.04 * math.sin(self.time * 3.2) if pose == "idle" else 0.0)
        squash, stretch = 1.0, 1.0
        if pose == "charge":
            squash = 0.88
        elif pose == "fly":
            stretch = 1.0 + 0.24 * math.sin(math.pi * kk)
            squash = 1.0 - 0.16 * math.sin(math.pi * kk)
        dead = pose == "dead"
        body_top = QColor("#6cc964") if not dead else QColor("#8fbe9d")
        body_mid = QColor("#4fae5c") if not dead else QColor("#6ba583")
        body_bot = QColor("#2e7d3c") if not dead else QColor("#4a7a5e")
        belly_c = QColor("#f2eecb") if not dead else QColor("#cfd8c2")
        dark = QColor("#2e7d3c") if not dead else QColor("#4a7a5e")
        outline = QColor("#245c31") if not dead else QColor("#39604a")
        ink = QColor("#22262d")

        cy = cy - base_r * 0.5 * (1 if pose != "dead" else -1)
        rx = base_r * 1.08 * stretch
        ry = base_r * 0.86 * breathe * squash
        p.setPen(Qt.NoPen)

        # 后腿（画在身体后面）：大腿 + 蹼足三趾
        thigh_y = cy + ry * 0.34
        p.setBrush(dark)
        p.drawEllipse(QPointF(cx - rx * 0.58, thigh_y), rx * 0.34, ry * 0.3)
        foot_x, foot_y = cx - rx * 0.66, cy + ry * 0.86
        for ti in (-1, 0, 1):
            p.setBrush(outline)
            p.drawEllipse(QPointF(foot_x + ti * rx * 0.1, foot_y), rx * 0.1, ry * 0.08)
        p.setBrush(dark)
        p.drawEllipse(QPointF(foot_x, foot_y - ry * 0.06), rx * 0.17, ry * 0.1)

        # 头 + 身（联合轮廓，消除接缝）
        head = QPainterPath()
        head.addEllipse(QPointF(cx + rx * 0.46, cy - ry * 0.24), ry * 0.98, ry * 0.95)
        body = QPainterPath()
        body.addEllipse(QPointF(cx, cy), rx, ry)
        sil = body.united(head)
        body_grad = QLinearGradient(cx, cy - ry, cx, cy + ry)
        body_grad.setColorAt(0.0, body_top)
        body_grad.setColorAt(0.55, body_mid)
        body_grad.setColorAt(1.0, body_bot)
        p.setPen(QPen(outline, 2.2))
        p.setBrush(QBrush(body_grad))
        p.drawPath(sil)

        # 肚皮（奶油色，裁进身体轮廓内）
        belly_path = QPainterPath()
        belly_path.addEllipse(QPointF(cx + rx * 0.2, cy + ry * 0.42),
                              rx * 0.74, ry * 0.6)
        p.setPen(Qt.NoPen)
        p.setBrush(belly_c)
        p.drawPath(belly_path.intersected(sil))

        # 前腿（身体前面）：小臂 + 三趾
        p.setBrush(dark)
        p.drawEllipse(QPointF(cx + rx * 0.44, cy + ry * 0.46), rx * 0.13, ry * 0.22)
        hand_x, hand_y = cx + rx * 0.48, cy + ry * 0.88
        p.setBrush(outline)
        for ti in (-1, 0, 1):
            p.drawEllipse(QPointF(hand_x + ti * rx * 0.09, hand_y + ti * ry * 0.03),
                          rx * 0.085, ry * 0.065)

        # 鼓喉（鸣叫时喉囊起伏）
        if self._croak_t > 0:
            th = math.sin(math.pi * self._croak_t / 0.5)
            p.setBrush(QColor("#e6f3c0"))
            p.drawEllipse(QPointF(cx + rx * 0.34, cy + ry * 0.38),
                          rx * (0.2 + 0.14 * th), ry * (0.14 + 0.16 * th))
        # 嘴线（微笑 / 死亡波浪）
        pen_m = QPen(ink, 2.0)
        pen_m.setCapStyle(Qt.RoundCap)
        p.setPen(pen_m)
        p.setBrush(Qt.NoBrush)
        if dead:
            mouth = QPainterPath()
            mouth.moveTo(cx + rx * 0.26, cy + ry * 0.26)
            mouth.quadTo(cx + rx * 0.48, cy + ry * 0.08, cx + rx * 0.7, cy + ry * 0.24)
            p.drawPath(mouth)
        else:
            mouth = QPainterPath()
            mouth.moveTo(cx + rx * 0.2, cy + ry * 0.1)
            mouth.quadTo(cx + rx * 0.48, cy + ry * 0.34, cx + rx * 0.72, cy + ry * 0.06)
            p.drawPath(mouth)
        # 鼻孔
        p.setBrush(ink)
        p.drawEllipse(QPointF(cx + rx * 0.7, cy - ry * 0.3), 2.2, 2.2)
        # 大眼（头顶前方）：白眼球 + 琥珀虹膜 + 瞳孔 + 眼神光
        ex, ey = cx + rx * 0.56, cy - ry * 0.78
        er = ry * 0.44
        p.setBrush(QColor("#ffffff"))
        p.setPen(QPen(outline, 2.0))
        p.drawEllipse(QPointF(ex, ey), er, er)
        p.setPen(Qt.NoPen)
        blink = math.sin(self.time * 1.7) > 0.965
        if dead:
            pen_x = QPen(ink, 2.4)
            pen_x.setCapStyle(Qt.RoundCap)
            p.setPen(pen_x)
            p.drawLine(QPointF(ex - er * 0.55, ey - er * 0.55),
                       QPointF(ex + er * 0.55, ey + er * 0.55))
            p.drawLine(QPointF(ex + er * 0.55, ey - er * 0.55),
                       QPointF(ex - er * 0.55, ey + er * 0.55))
            p.setPen(Qt.NoPen)
        elif blink:
            p.setBrush(body_mid)
            p.drawEllipse(QPointF(ex, ey), er + 1, er + 1)
            p.setBrush(ink)
            p.drawEllipse(QPointF(ex, ey + er * 0.35), er * 0.9, er * 0.28)
        else:
            p.setBrush(QColor("#e8b83a"))
            p.drawEllipse(QPointF(ex + er * 0.08, ey + er * 0.05), er * 0.62, er * 0.62)
            p.setBrush(ink)
            p.drawEllipse(QPointF(ex + er * 0.14, ey + er * 0.1), er * 0.34, er * 0.34)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QPointF(ex - er * 0.1, ey - er * 0.28), er * 0.22, er * 0.22)
        # 腮红
        p.setBrush(QColor(255, 159, 176, 200))
        p.drawEllipse(QPointF(cx + rx * 0.26, cy + ry * 0.12), rx * 0.13, ry * 0.09)
    # ---- HUD ----
    def _paint_hud(self, p, W, H):
        p.setRenderHint(QPainter.Antialiasing, True)
        glass = QColor(10, 24, 16, 165)
        border = QColor(255, 255, 255, 52)

        def panel(rect):
            p.setPen(QPen(border, 1))
            p.setBrush(glass)
            p.drawRoundedRect(rect, 14, 14)

        # 分数
        f_num = QFont()
        f_num.setPixelSize(44)
        f_num.setBold(True)
        p.setFont(f_num)
        fm = QFontMetrics(f_num)
        num_txt = str(self.score)
        num_w = fm.horizontalAdvance(num_txt)
        panel(QRectF(W / 2 - num_w / 2 - 40, 14, num_w + 80, 62))
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(W / 2 - num_w / 2 - 40, 14, num_w + 80, 62),
                   Qt.AlignCenter, num_txt)
        f_lab = QFont()
        f_lab.setPixelSize(15)
        p.setFont(f_lab)
        p.setPen(QColor(255, 255, 255, 150))
        p.drawText(QRectF(W / 2 + num_w / 2 - 4, 14 + 24, 34, 26), Qt.AlignLeft, "格")

        # 连击徽章
        if self.combo >= 2:
            f_c = QFont()
            f_c.setPixelSize(19)
            f_c.setBold(True)
            p.setFont(f_c)
            txt = f"🔥 完美连击 ×{self.combo}"
            fm3 = QFontMetrics(f_c)
            tw = fm3.horizontalAdvance(txt)
            pop = 1.0 + 0.18 * max(0.0, 1.0 - (self.time % 1) * 4)
            badge = QRectF(W / 2 - tw / 2 - 18, 84, tw + 36, 34 * pop)
            gg = QLinearGradient(badge.topLeft(), badge.bottomLeft())
            gg.setColorAt(0.0, QColor(120, 52, 8, 210))
            gg.setColorAt(1.0, QColor(80, 30, 4, 210))
            p.setPen(QPen(QColor(255, 150, 70, 220), 1.4))
            p.setBrush(QBrush(gg))
            p.drawRoundedRect(badge, 17, 17)
            p.setPen(QColor("#ffcf8a"))
            p.drawText(badge, Qt.AlignCenter, txt)

        # 荷塘进度点
        panel(QRectF(14, 14, 216, 62))
        f_p = QFont()
        f_p.setPixelSize(14)
        f_p.setBold(True)
        p.setFont(f_p)
        p.setPen(QColor(255, 255, 255, 225))
        p.drawText(QRectF(28, 18, 190, 22), Qt.AlignLeft, f"第{self.pond_idx}塘")
        for i in range(CFG["POND_SIZE"]):
            dxx = 32 + i * 19
            dyy = 54
            if i < self.pad_in_pond:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor("#7be0ad"))
            elif i == self.pad_in_pond:
                p.setPen(QPen(QColor("#7be0ad"), 2))
                p.setBrush(Qt.NoBrush)
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(255, 255, 255, 42))
            p.drawEllipse(QPointF(dxx, dyy), 5.5, 5.5)

        # 风景角标
        f_s = QFont()
        f_s.setPixelSize(13)
        p.setFont(f_s)
        fm4 = QFontMetrics(f_s)
        sn_w = fm4.horizontalAdvance(self.scene_name) + 34
        panel(QRectF(14, 84, sn_w, 32))
        p.setPen(QColor(255, 255, 255, 195))
        p.drawText(QRectF(14, 84, sn_w, 32), Qt.AlignCenter, self.scene_name)

        # ---- QTE 面板 ----
        bw = min(680.0, W * 0.62)
        bh = 30.0
        bx = W / 2 - bw / 2
        by = H - 96
        if not self.q_active:
            p.setOpacity(0.62)
        p.setPen(QPen(QColor(255, 255, 255, 46), 1))
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRoundedRect(QRectF(bx - 18, by - 14, bw + 36, bh + 44), 18, 18)
        bar_rect = QRectF(bx, by, bw, bh)
        bar_bg = QColor(0, 0, 0, 118)
        if self.q_result == "perfect":
            bar_bg = QColor(40, 90, 60, 155)
        elif self.q_result == "miss":
            bar_bg = QColor(90, 20, 20, 155)
        p.setBrush(bar_bg)
        p.drawRoundedRect(bar_rect, 16, 16)
        # 刻度
        p.setPen(QPen(QColor(255, 255, 255, 26), 1))
        for i in range(1, 10):
            txx = bx + bw * i / 10
            p.drawLine(QPointF(txx, by + 4), QPointF(txx, by + bh - 4))
        if self.q_active:
            zl = (self.q_zone_c - self.q_zone_w / 2) * bw
            zwid = self.q_zone_w * bw
            zrect = QRectF(bx + zl, by, zwid, bh)
            zg = QLinearGradient(zrect.topLeft(), zrect.bottomLeft())
            zg.setColorAt(0.0, QColor(123, 224, 173, 128))
            zg.setColorAt(1.0, QColor(123, 224, 173, 72))
            p.setBrush(QBrush(zg))
            p.setPen(QPen(QColor(123, 224, 173, 210), 1))
            p.drawRect(zrect)
            cw = self.q_zone_w * CFG["CORE_RATIO"] * bw
            p.setPen(Qt.NoPen)
            cg = QLinearGradient(bx + self.q_zone_c * bw - cw / 2, by,
                                 bx + self.q_zone_c * bw - cw / 2, by + bh)
            cg.setColorAt(0.0, QColor(255, 215, 106, 240))
            cg.setColorAt(1.0, QColor(255, 184, 77, 195))
            p.setBrush(QBrush(cg))
            p.drawRect(QRectF(bx + self.q_zone_c * bw - cw / 2, by, cw, bh))
            mx = bx + self.q_marker * bw
            p.setPen(Qt.NoPen)
            mg = QRadialGradient(mx, by + bh / 2, 24)
            mg.setColorAt(0.0, QColor(255, 255, 255, 210))
            mg.setColorAt(1.0, QColor(255, 255, 255, 0))
            p.setBrush(QBrush(mg))
            p.drawEllipse(QPointF(mx, by + bh / 2), 24, 24)
            p.setBrush(QColor("#ffffff"))
            p.drawRoundedRect(QRectF(mx - 3, by - 4, 6, bh + 8), 3, 3)
        p.setOpacity(1.0)

        # 沉降倒计时
        if self.q_sink_left >= 0 and self.state == "aim":
            sw = bw * 0.78
            sxp = W / 2 - sw / 2
            syp = by - 52
            f_w = QFont()
            f_w.setPixelSize(14)
            f_w.setBold(True)
            p.setFont(f_w)
            p.setPen(QColor("#ff9a9a"))
            p.drawText(QRectF(sxp, syp - 22, sw, 20), Qt.AlignCenter, "⏳ 荷叶正在下沉！")
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 115))
            p.drawRoundedRect(QRectF(sxp, syp, sw, 7), 4, 4)
            p.setBrush(QColor("#ff5a5a"))
            p.drawRoundedRect(QRectF(sxp, syp, sw * max(0.0, self.q_sink_left), 7), 4, 4)

        # 命中结果
        if self.q_result and not self.q_active:
            f_r = QFont()
            f_r.setPixelSize(22)
            f_r.setBold(True)
            p.setFont(f_r)
            col = {"perfect": "#ffd166", "good": "#7be0ad", "miss": "#ff5a5a"}.get(
                self.q_result, "#ffffff")
            p.setPen(QColor(col))
            p.drawText(QRectF(bx, by - 46, bw, 34), Qt.AlignCenter, self.q_result_text)
        # 提示
        f_h = QFont()
        f_h.setPixelSize(13)
        p.setFont(f_h)
        p.setPen(QColor(255, 255, 255, 140))
        hint = "按 空格 或 点击画面 卡进绿区起跳" if self.q_active else (
            "呱哇——" if self.q_result == "miss" else "　")
        p.drawText(QRectF(bx, by + bh + 4, bw, 22), Qt.AlignCenter, hint)

        # 新手引导
        if self.tutorial and self.q_active:
            f_t = QFont()
            f_t.setPixelSize(16)
            f_t.setBold(True)
            p.setFont(f_t)
            p.setPen(QColor("#ffd166"))
            p.drawText(QRectF(0, H * 0.26, W, 30), Qt.AlignCenter, "【 空格 】")
            f_t2 = QFont()
            f_t2.setPixelSize(15)
            p.setFont(f_t2)
            p.setPen(QColor(255, 255, 255, 235))
            p.drawText(QRectF(0, H * 0.26 + 34, W, 26), Qt.AlignCenter,
                       "光标扫到绿区时按下空格")
            f_t3 = QFont()
            f_t3.setPixelSize(12.5)
            p.setFont(f_t3)
            p.setPen(QColor(255, 255, 255, 165))
            p.drawText(QRectF(0, H * 0.26 + 62, W, 22), Qt.AlignCenter,
                       "卡得越正中，落点越漂亮 · 金色正中是「完美」· 卡偏了会落水重来")

        # 浮动文字
        for txt, cls, sx, sy, age in self.popups:
            t = age / 1.15
            fy = sy * H - 60 * t
            fc = {"p-perfect": QColor("#ffd166"), "p-good": QColor("#7be0ad"),
                  "p-bug": QColor("#c9f29e")}.get(cls, QColor("#ffffff"))
            fc.setAlpha(int(235 * (1 - t)))
            f_p2 = QFont()
            f_p2.setPixelSize(int(19 + 3 * (1 - t)))
            f_p2.setBold(True)
            p.setFont(f_p2)
            p.setPen(fc)
            p.drawText(QRectF(sx * W - 120, fy, 240, 30), Qt.AlignCenter, txt)

        # 吐司
        f_t4 = QFont()
        f_t4.setPixelSize(14)
        f_t4.setBold(True)
        p.setFont(f_t4)
        yy = H - 168
        for txt, age in reversed(self.toasts[-3:]):
            if age < 0:
                continue
            a = 1.0 - max(0.0, (age - 2.0) / 0.8)
            fm5 = QFontMetrics(f_t4)
            tw2 = fm5.horizontalAdvance(txt) + 40
            p.setPen(QPen(QColor(255, 255, 255, int(60 * a)), 1))
            p.setBrush(QColor(10, 26, 18, int(210 * a)))
            p.drawRoundedRect(QRectF(W / 2 - tw2 / 2, yy, tw2, 34), 17, 17)
            p.setPen(QColor(255, 255, 255, int(235 * a)))
            p.drawText(QRectF(W / 2 - tw2 / 2, yy, tw2, 34), Qt.AlignCenter, txt)
            yy -= 42


_KBD = ("QFrame#Kbd{background:rgba(255,255,255,26);border-radius:6px;"
        "padding:2px 8px;color:#ffd166;font-weight:700;}")


class FrogJumpPage(PageTemplate):
    """页面壳：画布 + 开始/暂停/结算覆盖面板 + 快捷键 + 顶部控制行"""

    def __init__(self):
        super().__init__("青蛙跳格", "QTE 卡点跳格：光标扫到绿区按空格，渡过一片片荷塘（复刻 frog-jump）",
                         max_width=1400)
        from app.core.frog_sfx import FrogSfx
        self.sfx = FrogSfx()
        self.sfx.muted = bool(Config.get("frog/muted", False))

        wrap = QFrame()
        wrap.setObjectName("Card")
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(0)

        # 顶部小行
        top = QHBoxLayout()
        top.setContentsMargins(14, 8, 14, 8)
        tt = QLabel("🐸 青蛙跳格 · 正午渡塘")
        tt.setStyleSheet("font-size:15px;font-weight:800;")
        top.addWidget(tt)
        top.addStretch(1)
        top.addWidget(QLabel("难度"))
        self.diff_combo = QComboBox()
        self.diff_combo.addItems(list(DIFFS.keys()))
        self.diff_combo.setCurrentText(self.canvas_diff_default())
        self.diff_combo.setToolTip("影响光标速度与绿区宽度；开始页立即生效，游戏中下一局生效")
        self.diff_combo.setFocusPolicy(Qt.ClickFocus)      # 防止抢走空格焦点
        self.diff_combo.currentTextChanged.connect(self._on_diff)
        top.addWidget(self.diff_combo)
        self.btn_mute = ghost_btn("🔊 音效", None)
        self.btn_mute.setFixedWidth(92)
        self.btn_mute.setFocusPolicy(Qt.ClickFocus)
        self.btn_mute.clicked.connect(self._toggle_mute)
        top.addWidget(self.btn_mute)
        self.btn_pause = ghost_btn("⏸ 暂停", None)
        self.btn_pause.setFixedWidth(92)
        self.btn_pause.setFocusPolicy(Qt.ClickFocus)
        self.btn_pause.clicked.connect(self._toggle_pause)
        top.addWidget(self.btn_pause)
        self.btn_home = ghost_btn("🏠 回首页", None)
        self.btn_home.setFixedWidth(104)
        self.btn_home.setFocusPolicy(Qt.ClickFocus)
        self.btn_home.clicked.connect(self._go_home)
        top.addWidget(self.btn_home)
        wl.addLayout(top)

        self.canvas = FrogJumpCanvas(self)
        wl.addWidget(self.canvas, 1)
        self.body.addWidget(wrap, 1)

        # ---- 覆盖面板 ----
        self.panel_start = self._make_start_panel()
        self.panel_pause = self._make_pause_panel()
        self.panel_over = self._make_over_panel()
        for panel in (self.panel_start, self.panel_pause, self.panel_over):
            panel.setParent(self.canvas)
            panel.raise_()
            panel.setGeometry(0, 0, self.canvas.width(), self.canvas.height())
        self.canvas.resizeEvent = self._canvas_resized
        self._sync_panels()
        self._sync_mute_label()

        # ---- 快捷键（页面上下文）----
        from PySide6.QtGui import QShortcut, QKeySequence
        for seq, fn in (("Space", self._space), ("Return", self._space),
                        ("P", self._toggle_pause), ("M", self._toggle_mute),
                        ("R", self._restart)):
            sc = QShortcut(QKeySequence(seq), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(fn)

    def showEvent(self, e):
        super().showEvent(e)
        # 导航进入时把焦点交给画布：保证空格/P/M/R 立即生效
        QTimer.singleShot(0, self.canvas.setFocus)

    def canvas_diff_default(self):
        d = Config.get("frog/diff", "标准")
        return d if d in DIFFS else "标准"

    def _canvas_resized(self, ev):
        QWidget.resizeEvent(self.canvas, ev)
        for panel in (self.panel_start, self.panel_pause, self.panel_over):
            panel.setGeometry(0, 0, self.canvas.width(), self.canvas.height())

    # ---------------- 面板 ----------------
    _CARD_QSS = ("QFrame#GameCard{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,"
                 "stop:0 rgba(16,38,26,242),stop:1 rgba(8,20,14,242));"
                 "border:1px solid rgba(123,224,173,70);border-radius:20px;}")
    _GOLD_BTN = ("QPushButton{background:qlineargradient(x1:0,y1:0,x2:0,y2:1,"
                 "stop:0 #37b36a,stop:1 #2e9e5c);color:#fff;border:none;"
                 "border-radius:12px;padding:12px;font-size:15px;font-weight:700;}"
                 "QPushButton:hover{background:#3fc475;}"
                 "QPushButton:pressed{background:#278a50;}")
    _GHOST_BTN = ("QPushButton{background:rgba(255,255,255,30);color:#dcebe2;"
                  "border:none;border-radius:10px;padding:9px;font-size:12.5px;}"
                  "QPushButton:hover{background:rgba(255,255,255,48);}")

    def _panel_shell(self, width):
        w = QWidget(self.canvas)
        w.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        outer = QVBoxLayout(w)
        outer.addStretch(3)
        mid = QHBoxLayout()               # 水平居中（旧版垂直布局里卡片贴左）
        mid.addStretch(1)
        card = QFrame()
        card.setObjectName("GameCard")
        card.setFixedWidth(width)
        card.setStyleSheet(self._CARD_QSS)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(30, 26, 30, 24)
        cl.setSpacing(8)
        mid.addWidget(card)
        mid.addStretch(1)
        outer.addLayout(mid)
        outer.addStretch(3)
        outer.setContentsMargins(0, 0, 0, 0)
        return w, card, cl

    def _make_start_panel(self):
        w, card, cl = self._panel_shell(440)
        frog = QLabel("🐸")
        frog.setAlignment(Qt.AlignCenter)
        frog.setStyleSheet("font-size:46px;background:transparent;")
        cl.addWidget(frog)
        t = QLabel("青蛙跳格")
        t.setAlignment(Qt.AlignCenter)
        t.setStyleSheet("font-size:27px;font-weight:800;color:#eaf4ec;"
                        "letter-spacing:2px;background:transparent;")
        cl.addWidget(t)
        sub = QLabel("正午的荷塘拦住了去路\n踩着荷叶跳过去 · 小心别落水")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("color:#9fb8aa;font-size:13px;background:transparent;")
        cl.addWidget(sub)
        self.start_best = QLabel("")
        self.start_best.setAlignment(Qt.AlignCenter)
        self.start_best.setStyleSheet("color:#ffd166;font-size:14px;font-weight:600;"
                                      "background:transparent;")
        cl.addWidget(self.start_best)
        go = QPushButton("开 始 挑 战")
        go.setStyleSheet(self._GOLD_BTN)
        go.setFocusPolicy(Qt.ClickFocus)
        go.clicked.connect(self._space)
        cl.addWidget(go)
        daily = QPushButton("📅 每日挑战（今日同题，来比比谁跳得远）")
        daily.setStyleSheet(self._GHOST_BTN)
        daily.setFocusPolicy(Qt.ClickFocus)
        daily.clicked.connect(self._start_daily)
        cl.addWidget(daily)
        self.start_daily = QLabel("")
        self.start_daily.setAlignment(Qt.AlignCenter)
        self.start_daily.setWordWrap(True)
        self.start_daily.setStyleSheet("color:#ffd166;font-size:12px;background:transparent;")
        cl.addWidget(self.start_daily)
        self.tier_hint = QLabel("")
        self.tier_hint.setAlignment(Qt.AlignCenter)
        self.tier_hint.setWordWrap(True)
        self.tier_hint.setStyleSheet("color:#9fb8aa;font-size:12px;background:transparent;")
        cl.addWidget(self.tier_hint)
        line = QFrame()
        line.setStyleSheet("background:rgba(123,224,173,60);max-height:1px;border:none;")
        cl.addWidget(line)
        for icon, line_txt in (("🎯", "光标来回飞驰，按 空格 卡进绿区（点画面也行）"),
                               ("⭐", "卡进金色正中 = 完美连击"),
                               ("💧", "手一抖落水 → 重头再来"),
                               ("⏳", "小心漂移与沉降荷叶 · P 暂停 · M 音效")):
            row = QLabel(f"{icon}  {line_txt}")
            row.setWordWrap(True)
            row.setStyleSheet("color:#cfe0d5;font-size:12.5px;background:transparent;")
            cl.addWidget(row)
        tiny = QLabel("四季晨昏 · 晴雨飞雪 · 每渡一片荷塘都是新的风景")
        tiny.setWordWrap(True)
        tiny.setAlignment(Qt.AlignCenter)
        tiny.setStyleSheet("color:#6e8a7c;font-size:11px;background:transparent;")
        cl.addWidget(tiny)
        return w

    def _make_pause_panel(self):
        w, card, cl = self._panel_shell(380)
        t = QLabel("⏸ 歇一会儿")
        t.setAlignment(Qt.AlignCenter)
        t.setStyleSheet("font-size:21px;font-weight:800;color:#eaf4ec;background:transparent;")
        cl.addWidget(t)
        sub = QLabel("光标停了，荷叶还在漂。")
        sub.setAlignment(Qt.AlignCenter)
        sub.setStyleSheet("color:#9fb8aa;font-size:12.5px;background:transparent;")
        cl.addWidget(sub)
        cont = QPushButton("继 续 （P）")
        cont.setStyleSheet(self._GOLD_BTN)
        cont.setFocusPolicy(Qt.ClickFocus)
        cont.clicked.connect(self._toggle_pause)
        cl.addWidget(cont)
        row = QHBoxLayout()
        row.setSpacing(6)
        for txt, fn in (("🔊/🔇 音效", self._toggle_mute), ("🔄 重来", self._restart),
                        ("🏠 回首页", self._go_home)):
            b = QPushButton(txt)
            b.setStyleSheet(self._GHOST_BTN)
            b.setFocusPolicy(Qt.ClickFocus)
            b.clicked.connect(fn)
            row.addWidget(b)
        cl.addLayout(row)
        return w

    def _make_over_panel(self):
        w, card, cl = self._panel_shell(420)
        self.over_new = QLabel("✨ 新纪录！")
        self.over_new.setAlignment(Qt.AlignCenter)
        self.over_new.setStyleSheet("color:#ffd166;font-size:15px;font-weight:800;"
                                    "background:transparent;")
        cl.addWidget(self.over_new)
        self.over_icon = QLabel("💧")
        self.over_icon.setAlignment(Qt.AlignCenter)
        self.over_icon.setStyleSheet("font-size:40px;background:transparent;")
        cl.addWidget(self.over_icon)
        self.over_title = QLabel("")
        self.over_title.setAlignment(Qt.AlignCenter)
        self.over_title.setStyleSheet("font-size:23px;font-weight:800;color:#eaf4ec;"
                                      "background:transparent;")
        cl.addWidget(self.over_title)
        self.over_sub = QLabel("")
        self.over_sub.setAlignment(Qt.AlignCenter)
        self.over_sub.setStyleSheet("color:#9fb8aa;font-size:12.5px;background:transparent;")
        cl.addWidget(self.over_sub)
        self.over_score = QLabel("")
        self.over_score.setAlignment(Qt.AlignCenter)
        self.over_score.setStyleSheet("color:#ffffff;font-size:36px;font-weight:800;"
                                      "background:transparent;")
        cl.addWidget(self.over_score)
        self.over_best = QLabel("")
        self.over_best.setAlignment(Qt.AlignCenter)
        self.over_best.setStyleSheet("color:#ffd166;font-size:12.5px;background:transparent;")
        cl.addWidget(self.over_best)
        self.over_daily = QLabel("")
        self.over_daily.setAlignment(Qt.AlignCenter)
        self.over_daily.setWordWrap(True)
        self.over_daily.setStyleSheet("color:#7be0ad;font-size:12.5px;background:transparent;")
        cl.addWidget(self.over_daily)
        self.over_stats = QLabel("")
        self.over_stats.setAlignment(Qt.AlignCenter)
        self.over_stats.setWordWrap(True)
        self.over_stats.setStyleSheet("color:#9fb8aa;font-size:12px;background:transparent;")
        cl.addWidget(self.over_stats)
        again = QPushButton("再 来 一 次 （空格）")
        again.setStyleSheet(self._GOLD_BTN)
        again.setFocusPolicy(Qt.ClickFocus)
        again.clicked.connect(self._restart)
        cl.addWidget(again)
        home = QPushButton("🏠 回到首页")
        home.setStyleSheet(self._GHOST_BTN)
        home.setFocusPolicy(Qt.ClickFocus)
        home.clicked.connect(self._go_home)
        cl.addWidget(home)
        return w

    # ---------------- 状态同步 ----------------
    def on_screen(self):
        self._sync_panels()

    def _sync_panels(self):
        c = self.canvas
        self.panel_start.setVisible(c.screen == "start")
        self.panel_pause.setVisible(c.screen == "play" and c.paused)
        self.panel_over.setVisible(c.screen == "over")
        self.btn_pause.setText("▶ 继续" if (c.screen == "play" and c.paused) else "⏸ 暂停")
        if c.screen == "start":
            best = c.best
            self.start_best.setText(
                f"🏆 最佳战绩 {best} 格" if best > 0 else "🌱 还没有战绩，第一跳就在今天")
            import datetime as _dt
            today_key = f"frog/daily/{_dt.date.today().strftime('%Y%m%d')}"
            today_best = int(Config.get(today_key, 0) or 0)
            streak = c._daily_streak()
            if today_best:
                self.start_daily.setText(
                    f"📅 每日挑战：今日已跳 {today_best} 格 · 连续 {streak} 天")
            else:
                self.start_daily.setText(
                    f"📅 今日挑战还未开始" + (f" · 已连续 {streak} 天" if streak else ""))
            b = c.best
            if b >= 50:
                self.tier_hint.setText("👑 传奇蛙皇，还能更远吗？")
            elif b >= 30:
                self.tier_hint.setText("距离「跳格大师」只差几格")
            elif b >= 20:
                self.tier_hint.setText("冲击 30 格解锁「跳格大师」")
            elif b >= 12:
                self.tier_hint.setText("冲击 20 格解锁「荷塘健将」")
            elif b >= 6:
                self.tier_hint.setText("冲击 12 格解锁「小有身手」")
            else:
                self.tier_hint.setText("先跳过 6 格，证明你是青蛙不是蝌蚪")
        if c.screen == "over" and getattr(c, "over", None):
            o = c.over
            self.over_daily.setVisible(c.daily)
            if c.daily:
                tag = "🎉 今日新纪录！" if o.get("daily_new") else f"今日最佳 {o.get('daily_best', 0)} 格"
                self.over_daily.setText(f"📅 每日挑战 · {tag} · 连续 {o.get('streak', 0)} 天")
            self.over_new.setVisible(o["is_best"])
            self.over_icon.setText(o["icon"])
            self.over_title.setText(o["title"])
            self.over_sub.setText(o["sub"])
            self.over_score.setText(f"{o['score']} 格")
            self.over_best.setText(f"🏆 历史最佳 {c.best} 格 · 渡过 {o['ponds']} 片荷塘")
            self.over_stats.setText(
                f"最高连击 {o['max_combo']} · 完美 {o['perfects']} · 按空格 {o['jumps']} 次\n"
                f"生涯累计 {c.total_score} 格 · {c.games} 局 · 最长连击 {c.lifetime_combo}")

    # ---------------- 动作 ----------------
    def _space(self):
        c = self.canvas
        if c.screen == "start":
            c.start_game()
        elif c.screen == "over":
            c.start_game()
        else:
            c.press()
        self._sync_panels()
        c.setFocus()

    def _start_daily(self):
        self.canvas.start_daily()
        self._sync_panels()
        self.canvas.setFocus()

    def _restart(self):
        self.canvas.start_game()
        self._sync_panels()
        self.canvas.setFocus()

    def _go_home(self):
        self.canvas.to_home()
        self._sync_panels()

    def _toggle_pause(self):
        c = self.canvas
        if c.screen != "play":
            return
        c.paused = not c.paused
        self._sync_panels()

    def _toggle_mute(self):
        self.sfx.muted = not self.sfx.muted
        Config.set("frog/muted", self.sfx.muted)
        self._sync_mute_label()

    def _sync_mute_label(self):
        self.btn_mute.setText("🔇 音效关" if self.sfx.muted else "🔊 音效开")

    def _on_diff(self, name):
        self.canvas.set_difficulty(name)
