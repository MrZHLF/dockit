# -*- coding: utf-8 -*-
"""视频剪辑：帧级精确剪辑页面。

架构要点（v1.8.2 修复“点击任何按钮都没有反应”）：
- 预览帧与时间轴缩略图全部在后台解码线程完成（_DecodeWorker），UI 线程只做贴图与交互；
- 预览请求“最新胜出”：快速拖动/播放时只解最新一帧，不排队；
- 缩略图由 300ms 定时器按可视范围增量派发，异步返回后 timeline.update()；
- 导出线程独立运行，进度信号回 UI，支持取消与磁盘空间预检。
"""
import copy
import math
import os
import re
import time

import numpy as np
from PySide6.QtCore import QElapsedTimer, QRect, QThread, QTimer, Qt, Signal
from PySide6.QtGui import (QColor, QImage, QKeySequence, QPainter, QPixmap, QPen,
                           QShortcut)
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFrame, QHBoxLayout,
                               QLabel, QLineEdit, QListWidget, QListWidgetItem,
                               QProgressBar, QPushButton, QSlider,
                               QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from app.core.config import Config, data_dir
from app.core.video_edl import Project
from app.core.video_engine import (FrameReader, VideoError, audio_info, check_disk_space,
                                   probe)
from app.ui.flowlayout import FlowLayout
from app.ui.theme import ThemeManager
from app.ui.widgets import Card, PageTemplate, ghost_btn, primary_btn

SEP2 = "｜"
MONO = 'font-family:Consolas,monospace;font-size:12.5px;'
EXPORT_DIR_KEY = "ve/export_dir"


def _tc(frames: int, fps: float) -> str:
    """帧号 → 时间码 HH:MM:SS.ff"""
    fps_i = max(1, round(fps or 30))
    total_sec = int(frames // fps_i)
    ff = int(frames % fps_i)
    h, rem = divmod(total_sec, 3600)
    m, s = divmod(rem, 60)
    return f"{h:02d}:{m:02d}:{s:02d}.{ff:02d}"


def _safe_stem(name: str) -> str:
    s = re.sub(r'[\\/:*?"<>|]+', "_", (name or "").strip()) or "成片"
    return s[:60]


class _MediaChip(QFrame):
    """素材条 chip：点击切换当前素材"""

    def __init__(self, title: str, index: int, on_click, parent=None):
        super().__init__(parent)
        self.setObjectName("SceneChip")
        self.index = index
        self._on_click = on_click
        self.setFixedHeight(34)
        self.setCursor(Qt.PointingHandCursor)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 4, 12, 4)
        name = QLabel(title)
        name.setObjectName("SceneChipTitle")
        lay.addWidget(name)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            e.accept()
            self._on_click(self.index)
        else:
            e.ignore()


class _DecodeWorker(QThread):
    """视频解码线程：预览帧（只解最新请求）+ 缩略图队列，永不阻塞 UI。"""
    preview_ready = Signal(int, QImage)   # 帧号, 图像
    thumb_ready = Signal(int, QImage)     # 帧号, 图像

    def __init__(self, path: str, parent=None):
        super().__init__(parent)
        self.path = path
        self.reader = FrameReader(path)
        self._preview_want = -1
        self._preview_done = -1
        self._thumb_queue: list = []
        self._stop = False

    def request_preview(self, frame: int):
        self._preview_want = int(frame)

    def request_thumbs(self, indices: list):
        self._thumb_queue = list(dict.fromkeys(int(i) for i in indices))

    def stop(self):
        self._stop = True

    def _to_image(self, arr) -> QImage | None:
        try:
            arr = np.ascontiguousarray(arr)
            h, w = arr.shape[:2]
            return QImage(arr.data, w, h, w * 3, QImage.Format_RGB888).copy()
        except Exception:
            return None

    def run(self):
        while not self._stop:
            want = self._preview_want
            if want >= 0 and want != self._preview_done:
                self._preview_want = -1
                try:
                    arr = self.reader.frame_at(want)
                    img = self._to_image(arr) if arr is not None else None
                    if img is not None:
                        self.preview_ready.emit(want, img)
                except Exception:
                    pass
                self._preview_done = want
                continue
            if self._thumb_queue:
                f = self._thumb_queue.pop(0)
                try:
                    arr = self.reader.frame_at(f)
                    img = self._to_image(arr) if arr is not None else None
                    if img is not None:
                        self.thumb_ready.emit(f, img)
                except Exception:
                    pass
                continue
            self.msleep(12)
        self.reader.close()


class TimelineWidget(QWidget):
    """时间轴：胶片条（按整秒密度取样、无缝铺满）+ 时间刻度尺 + 选区压暗/手柄 + 书签 + 播放头
    与专业剪辑软件一致的取样方式：一格 = 固定时长（0.125s~600s 整档吸附），缩放只改变格宽。"""

    CELL_W = 76        # 目标格宽（px）
    RULER_H = 26       # 底部刻度尺高
    SEC_STEPS = (0.125, 0.25, 0.5, 1, 2, 3, 5, 10, 15, 30, 60, 120, 300, 600)
    RULER_STEPS = (0.5, 1, 2, 3, 5, 10, 15, 30, 60, 120, 300, 600)

    def __init__(self, page):
        super().__init__(page)
        self.page = page
        self.setMinimumHeight(110)
        self.setMouseTracking(True)

    def _span(self):
        p = self.page
        frames = p.current_media_frames()
        view = max(1, p.view_frames)
        center = p.frame
        start = max(0, min(center - view // 2, max(0, frames - view)))
        return start, min(frames, start + view)

    def _x_of(self, frame: int) -> int:
        s, e = self._span()
        span = max(1, e - s)
        return int((frame - s) / span * self.width())

    def _frame_of(self, x: int) -> int:
        s, e = self._span()
        span = max(1, e - s)
        return int(s + x / max(1, self.width()) * span)

    # ---------- 胶片条：一格 = 固定时长，铺满可视区 ----------
    def _cell_params(self):
        """返回 (每格帧数, 格起始帧列表)。取样密度按整秒档位吸附"""
        p = self.page
        frames = p.current_media_frames()
        if frames <= 0:
            return 1, []
        s, e = self._span()
        w = max(160, self.width())
        raw = (e - s) / max(1.0, w / self.CELL_W)      # 76px 一格需要的帧数
        fps = p.current_fps() or 30.0
        k = max(raw / fps, 0.01)                       # 每格秒数
        step_sec = min(self.SEC_STEPS, key=lambda v: abs(math.log(k / v)))
        fpc = max(1, int(fps * step_sec + 0.5))
        first, last = s // fpc, max(0, e - 1) // fpc
        return fpc, [i * fpc for i in range(first, last + 1)]

    def _thumb_target_frames(self) -> list:
        return self._cell_params()[1]

    def _ruler_step(self, fps: float, s: int, e: int) -> float:
        span_sec = max(1e-6, (e - s) / fps)
        px_sec = self.width() / span_sec
        for v in self.RULER_STEPS:
            if v * px_sec >= 64:
                return v
        return self.RULER_STEPS[-1]

    @staticmethod
    def _fmt_ruler(t: float, step: float) -> str:
        if t >= 3600:
            return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{int(t % 60):02d}"
        if step >= 1:
            return f"{int(t // 60):02d}:{int(t % 60):02d}"
        return f"{int(t // 60):02d}:{int(t % 60):02d}.{int(round(t % 1 * 10)) % 10}"

    def paintEvent(self, ev):
        p = QPainter(self)
        pal = ThemeManager.instance().pal
        p.fillRect(self.rect(), QColor(pal["card"]))
        frames = self.page.current_media_frames()
        if frames <= 0:
            p.setPen(QColor(pal["text_dim"]))
            p.drawText(self.rect(), Qt.AlignCenter, "导入视频后显示时间轴")
            p.end()
            return
        s, e = self._span()
        w, h = self.width(), self.height()
        strip_h = h - self.RULER_H
        fps = self.page.current_fps() or 30.0

        # ① 胶片条（无缝铺满，格间 1px 缝，居中裁切）
        fpc, cells = self._cell_params()
        for cf in cells:
            x0 = self._x_of(cf)
            nxt = cf + fpc
            x1 = self._x_of(nxt) if nxt < frames else w
            cw = max(1, x1 - x0 - 1)
            if x1 < 0 or x0 > w:
                continue
            img = self.page.get_thumbnail(cf)
            if img:
                scaled = img.scaled(max(2, cw + 1), strip_h,
                                    Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation)
                p.save()
                p.setClipRect(QRect(x0, 0, cw, strip_h))
                p.drawPixmap(x0 + (cw - scaled.width()) // 2,
                             (strip_h - scaled.height()) // 2, scaled)
                p.restore()
            else:
                p.fillRect(x0, 0, cw, strip_h, QColor(pal["chip_bg"]))

        # ② 打点后未选中区域压暗（聚焦选区）
        if self.page.mark_in is not None and self.page.mark_out is not None:
            xi, xo = self._x_of(self.page.mark_in), self._x_of(self.page.mark_out)
            if xi > 0:
                p.fillRect(0, 0, xi, strip_h, QColor(0, 0, 0, 80))
            if xo < w:
                p.fillRect(xo, 0, w - xo, strip_h, QColor(0, 0, 0, 80))

        # ③ 刻度尺（主刻度 + 标签，空间足够时画次刻度）
        ry = h - self.RULER_H
        p.setPen(QColor(pal["border"]))
        p.drawLine(0, ry, w, ry)
        step = self._ruler_step(fps, s, e)
        px_sec = w / max(1e-6, (e - s) / fps)
        f = p.font()
        f.setPixelSize(10)
        p.setFont(f)
        t = math.floor(s / fps / step) * step
        while True:
            x = self._x_of(int(round(t * fps)))
            if x > w + 8:
                break
            if x >= -30:
                p.setPen(QColor(pal["border_strong"]))
                p.drawLine(x, ry, x, ry + 7)
                p.setPen(QColor(pal["text_dim"]))
                p.drawText(x + 4, h - 8, self._fmt_ruler(t, step))
                if step * px_sec >= 96:
                    p.setPen(QColor(pal["border"]))
                    for j in range(1, 5):
                        xx = self._x_of(int(round((t + step * j / 5) * fps)))
                        p.drawLine(xx, ry, xx, ry + 4)
            t += step

        # ④ 书签（琥珀色旗标立于刻度尺）
        for bm in self.page.project.bookmarks:
            if s <= bm <= e:
                x = self._x_of(bm)
                p.setPen(QPen(QColor("#F59E0B"), 2))
                p.drawLine(x, ry, x, h)
                p.fillRect(x, ry, 9, 9, QColor("#F59E0B"))

        # ⑤ 入出点（竖线 + 顶部拖拽手柄）
        for val, color in ((self.page.mark_in, "#16A34A"),
                           (self.page.mark_out, "#E5484D")):
            if val is not None and s <= val <= e:
                x = self._x_of(val)
                p.setPen(QPen(QColor(color), 2))
                p.drawLine(x, 0, x, h)
                p.fillRect(x - 5, 0, 10, 13, QColor(color))

        # ⑥ 播放头
        x = self._x_of(self.page.frame)
        p.setPen(QPen(QColor(pal["accent"]), 2))
        p.drawLine(x, 0, x, h)
        p.fillRect(x - 6, 0, 12, 13, QColor(pal["accent"]))
        p.end()

    def mousePressEvent(self, e):
        x, y = e.position().x(), e.position().y()
        if y <= 13 and self.page.mark_in is not None:
            self.page.begin_handle("in")
            return
        if y <= 13 and self.page.mark_out is not None:
            self.page.begin_handle("out")
            return
        self.page.seek_frame(self._frame_of(int(x)))

    def mouseMoveEvent(self, e):
        if self.page.handle_drag:
            self.page.drag_handle_to(self._frame_of(int(e.position().x())))
        elif e.buttons() & Qt.LeftButton:
            self.page.seek_frame(self._frame_of(int(e.position().x())))

    def mouseReleaseEvent(self, e):
        self.page.end_handle()

    def wheelEvent(self, e):
        if self.page.current_media_frames() > 0:
            self.page.zoom_timeline(e.angleDelta().y())


class _ExportQThread(QThread):
    """导出线程：逐任务跑 ExportWorker，进度/完成信号回 UI。"""
    progress = Signal(int, int, int)
    finished_sig = Signal(bool, str)

    def __init__(self, project: Project, jobs: list, parent=None):
        super().__init__(parent)
        self._project = project
        self.jobs = jobs
        self._cancelled = False
        self.worker = None

    def cancel(self):
        self._cancelled = True
        if self.worker:
            self.worker.cancel()

    def run(self):
        from app.core.video_engine import ExportWorker
        ok_all, messages = True, []
        for out_path, clips in self.jobs:
            if self._cancelled:
                ok_all = False
                messages.append("已取消")
                break
            p = copy.deepcopy(self._project)
            p.clips = clips
            worker = ExportWorker(p, out_path)
            self.worker = worker

            def cb(done, total, eta, _w=worker):
                if self._cancelled:
                    _w.cancel()
                self.progress.emit(done, total, eta)
            try:
                worker.run(cb)
                messages.append(os.path.basename(out_path))
            except VideoError as e:
                ok_all = False
                messages.append(str(e))
                break
            except Exception as e:
                ok_all = False
                messages.append(f"导出失败：{e}")
                break
        self.finished_sig.emit(ok_all, "；".join(messages) if messages else "无输出")


class VideoEditorPage(PageTemplate):
    def __init__(self):
        super().__init__("视频剪辑", "帧级精确剪辑：多视频裁剪/排序/合并，外挂音频替换或混合，项目可保存",
                         max_width=None, no_scroll=True)
        self.project = Project()
        self.project_path = ""
        self.cur_media_idx = 0
        self.frame = 0
        self.mark_in = None
        self.mark_out = None
        self.handle_drag = None
        self.speed = 1.0
        self.view_frames = 14160
        self._thumbs: dict = {}
        self._thumb_pending: set = set()
        self._undo_stack: list = []
        self._redo_stack: list = []
        self._exporting = False
        self._export_thread = None
        self._decode_worker: _DecodeWorker | None = None
        self._stopping_workers: list = []   # 已停止线程持引用到退出，防 GC 崩溃
        self._dirty = False
        self._playback_active = False
        self._play_start_frame = 0
        self._play_elapsed: QElapsedTimer | None = None

        self._play_timer = QTimer(self)
        self._play_timer.timeout.connect(self._play_tick)
        self._thumb_timer = QTimer(self)
        self._thumb_timer.setInterval(300)
        self._thumb_timer.timeout.connect(self._dispatch_thumbs)

        self._build_ui()
        self.set_compact()   # 编辑器页：隐藏页头大标题，垂直空间全部让给预览画面
        self._bind_shortcuts()
        self.setAcceptDrops(True)   # 支持拖拽视频/音频文件直接导入
        self._autosave_timer = QTimer(self)
        self._autosave_timer.setInterval(30000)
        self._autosave_timer.timeout.connect(self._autosave)
        self._autosave_timer.start()
        self._check_autosave_banner()

    # ================================================== UI
    def _build_ui(self):
        # ---------- 项目 / 素材 / 撤销 工具行 ----------
        c0 = Card()
        l0 = c0.layout()
        l0.setContentsMargins(12, 8, 12, 8)
        l0.setSpacing(4)
        r0 = QHBoxLayout()
        r0.setSpacing(6)
        r0.addWidget(ghost_btn("打开项目", "open"))
        r0.addWidget(ghost_btn("保存项目", "save"))
        r0.addWidget(ghost_btn("另存为"))
        r0.addWidget(QLabel(SEP2))
        r0.addWidget(QLabel("项目"))
        self.project_name = QLineEdit("未保存项目")
        self.project_name.setFixedWidth(110)
        r0.addWidget(self.project_name)
        r0.addWidget(QLabel(SEP2))
        self.b_undo = ghost_btn("撤销")
        self.b_redo = ghost_btn("重做")
        r0.addWidget(self.b_undo)
        r0.addWidget(self.b_redo)
        r0.addWidget(QLabel(SEP2))
        r0.addWidget(ghost_btn("＋ 导入视频", "add"))
        r0.addWidget(ghost_btn("＋ 导入音频", "add"))
        r0.addStretch(1)
        l0.addLayout(r0)

        # 恢复横幅（自动保存的项目）
        self.recovery_banner = QLabel("")
        self.recovery_banner.setVisible(False)
        self.recovery_banner.setStyleSheet("color:#F59E0B;font-weight:600;")
        l0.addWidget(self.recovery_banner)
        self.recovery_row = QWidget()
        rr = QHBoxLayout(self.recovery_row)
        rr.setContentsMargins(0, 0, 0, 0)
        rr.setSpacing(6)
        self.recovery_path = QLabel("")
        self.recovery_path.setObjectName("HintLabel")
        rr.addWidget(self.recovery_path, 1)
        b_rec = ghost_btn("恢复打开")
        b_rec.clicked.connect(self._recover_autosave)
        rr.addWidget(b_rec)
        b_dis = ghost_btn("丢弃")
        b_dis.clicked.connect(self._discard_autosave)
        rr.addWidget(b_dis)
        self.recovery_row.setVisible(False)
        l0.addWidget(self.recovery_row)

        # 失联横幅（素材文件被移动/删除）
        self.missing_banner = QLabel("")
        self.missing_banner.setVisible(False)
        self.missing_banner.setStyleSheet("color:#E5484D;font-weight:600;")
        l0.addWidget(self.missing_banner)
        self.missing_row = QWidget()
        mr = QHBoxLayout(self.missing_row)
        mr.setContentsMargins(0, 0, 0, 0)
        mr.setSpacing(6)
        self.missing_path = QLabel("")
        self.missing_path.setObjectName("HintLabel")
        mr.addWidget(self.missing_path, 1)
        b_rel = ghost_btn("重新指向文件", "open")
        b_rel.clicked.connect(self._relink_missing)
        mr.addWidget(b_rel)
        b_ign = ghost_btn("忽略")
        b_ign.clicked.connect(self._dismiss_missing)
        mr.addWidget(b_ign)
        self.missing_row.setVisible(False)
        l0.addWidget(self.missing_row)
        self.body.addWidget(c0)

        # ---------- 主体双栏 ----------
        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        left = QVBoxLayout()
        left.setSpacing(8)

        prev_card = Card()
        pl = prev_card.layout()
        pl.setContentsMargins(10, 10, 10, 8)
        pl.setSpacing(4)
        self.preview = QLabel("导入视频开始剪辑")
        self.preview.setMinimumHeight(400)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet(
            "background:#0B1220;color:#7A8699;border-radius:10px;font-size:14px;")
        pl.addWidget(self.preview, 1)
        info_row = QHBoxLayout()
        self.frame_info_label = QLabel("帧 0 / 0")
        self.frame_info_label.setObjectName("Mono")
        info_row.addWidget(self.frame_info_label)
        info_row.addStretch(1)
        self.mute_label = QLabel("预览无声 · 导出成品含完整音轨")
        self.mute_label.setObjectName("HintLabel")
        info_row.addWidget(self.mute_label)
        pl.addLayout(info_row)
        left.addWidget(prev_card, 1)

        ctrl = Card()
        cl = ctrl.layout()
        cl.setContentsMargins(12, 8, 12, 8)
        cl.setSpacing(4)
        crow = QHBoxLayout()
        crow.setSpacing(4)

        def nb(text, tip):
            b = ghost_btn(text)
            b.setFixedSize(40, 30)
            b.setToolTip(tip)
            crow.addWidget(b)
            return b
        nb("⏮", "跳到开头").clicked.connect(lambda: self.seek_frame(0))
        nb("◀◀", "后退 10 帧 (Shift+←)").clicked.connect(lambda: self.step_frame(-10))
        nb("◀", "后退 1 帧 (←)").clicked.connect(lambda: self.step_frame(-1))
        self.b_play = primary_btn("▶ 播放", "play")
        self.b_play.setFixedSize(92, 30)
        crow.addWidget(self.b_play)
        nb("▶", "前进 1 帧 (→)").clicked.connect(lambda: self.step_frame(1))
        nb("▶▶", "前进 10 帧 (Shift+→)").clicked.connect(lambda: self.step_frame(10))
        nb("⏭", "跳到末尾").clicked.connect(
            lambda: self.seek_frame(self.current_media_frames() - 1))
        crow.addWidget(QLabel("速度"))
        self.speed_combo = QComboBox()
        self.speed_combo.addItems(["0.5x", "1x", "2x", "4x"])
        self.speed_combo.setCurrentText("1x")
        self.speed_combo.setFixedWidth(60)
        crow.addWidget(self.speed_combo)
        crow.addWidget(QLabel("跳转"))
        self.goto_edit = QLineEdit()
        self.goto_edit.setPlaceholderText("帧号 / 时间码")
        self.goto_edit.setFixedWidth(110)
        self.goto_edit.setStyleSheet(MONO)
        crow.addWidget(self.goto_edit)
        crow.addStretch(1)
        cl.addLayout(crow)
        left.addWidget(ctrl)

        tl_card = Card()
        tll = tl_card.layout()
        tll.setContentsMargins(12, 8, 12, 10)
        tll.setSpacing(4)
        tz = QHBoxLayout()
        tz.setSpacing(4)
        tz.addWidget(QLabel("缩放"))
        self.zoom_slider = QSlider(Qt.Horizontal)
        self.zoom_slider.setRange(1, 100)
        self.zoom_slider.setValue(30)
        self.zoom_slider.setFixedWidth(120)
        tz.addWidget(self.zoom_slider)
        tz.addWidget(QLabel(SEP2))
        self.b_in = primary_btn("入点 I", "check")
        tz.addWidget(self.b_in)
        self.b_out = primary_btn("出点 O", "check")
        tz.addWidget(self.b_out)
        self.b_mkclip = primary_btn("＋ 生成片段", "add")
        tz.addWidget(self.b_mkclip)
        tz.addWidget(ghost_btn("清除标记", "clear"))
        tz.addWidget(QLabel(SEP2))
        tz.addWidget(ghost_btn("书签 M", "add"))
        tz.addWidget(ghost_btn("删书签", "remove"))
        tz.addStretch(1)
        tll.addLayout(tz)
        self.timeline = TimelineWidget(self)
        self.timeline.setFixedHeight(116)
        self.timeline.setToolTip(
            "滚轮缩放 · 点击定位 · 顶部拖拽调手柄 · ←→ 逐帧 · Shift+←→ 十帧 · ↑↓ 一秒 · I/O 打点 · M 书签")
        tll.addWidget(self.timeline)
        left.addWidget(tl_card)
        cols.addLayout(left, 1)

        # ---------- 右栏：素材信息 + 选项卡（片段/素材/书签），固定宽度把空间让给画面 ----------
        right_w = QWidget()
        right_w.setFixedWidth(260)
        right = QVBoxLayout(right_w)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(8)

        c3 = Card()
        l3 = c3.layout()
        l3.setContentsMargins(12, 10, 12, 10)
        l3.setSpacing(4)
        t3 = QLabel("当前素材")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        self.media_info = QLabel("未选择")
        self.media_info.setObjectName("HintLabel")
        self.media_info.setWordWrap(True)
        l3.addWidget(self.media_info)
        right.addWidget(c3)

        tab_card = Card()
        tl_tab = tab_card.layout()
        tl_tab.setContentsMargins(8, 8, 8, 8)
        tl_tab.setSpacing(0)
        self.side_tabs = QTabWidget()
        # 片段
        tab_clips = QWidget()
        vl = QVBoxLayout(tab_clips)
        vl.setContentsMargins(4, 6, 4, 4)
        vl.setSpacing(4)
        row4 = QHBoxLayout()
        row4.setSpacing(4)
        row4.addWidget(ghost_btn("上移", "up"))
        row4.addWidget(ghost_btn("下移", "down"))
        row4.addWidget(ghost_btn("删除", "remove"))
        row4.addStretch(1)
        vl.addLayout(row4)
        self.clip_list = QListWidget()
        self.clip_list.setDragDropMode(QListWidget.InternalMove)
        self.clip_list.setAlternatingRowColors(True)
        self.clip_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.clip_list.customContextMenuRequested.connect(self._clip_menu)
        self.clip_list.model().rowsMoved.connect(self._clips_reordered)
        self.clip_list.itemClicked.connect(self._clip_clicked)
        vl.addWidget(self.clip_list, 1)
        self.side_tabs.addTab(tab_clips, "片段")
        # 素材
        tab_media = QWidget()
        vm = QVBoxLayout(tab_media)
        vm.setContentsMargins(4, 6, 4, 4)
        vm.setSpacing(6)
        self.media_flow = FlowLayout(None, 6)
        vm.addLayout(self.media_flow)
        vm.addStretch(1)
        media_hint = QLabel("点击 chip 切换当前素材；导入入口在顶部工具栏")
        media_hint.setObjectName("HintLabel")
        media_hint.setWordWrap(True)
        vm.addWidget(media_hint)
        self.side_tabs.addTab(tab_media, "素材")
        # 书签
        tab_marks = QWidget()
        vb = QVBoxLayout(tab_marks)
        vb.setContentsMargins(4, 6, 4, 4)
        vb.setSpacing(4)
        self.bm_list = QListWidget()
        self.bm_list.setAlternatingRowColors(True)
        self.bm_list.itemClicked.connect(self._bm_clicked)
        vb.addWidget(self.bm_list, 1)
        self.side_tabs.addTab(tab_marks, "书签")
        tl_tab.addWidget(self.side_tabs, 1)
        right.addWidget(tab_card, 1)
        cols.addWidget(right_w)

        # ---------- 导出 ----------
        c6 = Card()
        l6 = c6.layout()
        l6.setContentsMargins(12, 8, 12, 8)
        l6.setSpacing(4)
        row6 = QHBoxLayout()
        row6.setSpacing(6)
        row6.addWidget(QLabel("导出"))
        row6.addWidget(QLabel("格式"))
        self.fmt_combo = QComboBox()
        self.fmt_combo.addItems(["MP4", "MKV", "MOV", "WebM"])
        row6.addWidget(self.fmt_combo)
        row6.addWidget(QLabel("编码"))
        self.codec_combo = QComboBox()
        row6.addWidget(self.codec_combo)
        row6.addWidget(QLabel("画质"))
        self.quality_combo = QComboBox()
        self.quality_combo.addItems(["高画质", "中画质", "低画质"])
        self.quality_combo.setToolTip("高画质文件更大、低画质文件更小，默认中等")
        self.quality_combo.setCurrentIndex(1)
        row6.addWidget(self.quality_combo)
        row6.addWidget(QLabel("模式"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["合并导出", "分段导出"])
        self.mode_combo.setToolTip("合并为一个文件 / 每个片段单独输出一个文件")
        row6.addWidget(self.mode_combo)
        row6.addWidget(QLabel("分辨率"))
        self.scale_combo = QComboBox()
        self.scale_combo.addItems(["原始", "1080p", "720p", "480p"])
        self.scale_combo.setToolTip("缩小分辨率可显著减小文件体积")
        row6.addWidget(self.scale_combo)
        row6.addWidget(QLabel("倍速"))
        self.speed_export_combo = QComboBox()
        self.speed_export_combo.addItems(["1x", "1.5x", "2x", "3x"])
        self.speed_export_combo.setToolTip("大于 1x 时视频加速播放，时长缩短")
        row6.addWidget(self.speed_export_combo)
        row6.addWidget(QLabel(SEP2))
        row6.addWidget(QLabel("音频"))
        self.audio_combo = QComboBox()
        self.audio_combo.addItems(["替换原声", "混合原声", "不用外挂"])
        self.audio_combo.setToolTip("外挂音频替换原声 / 与原声混合 / 不使用外挂音频")
        row6.addWidget(self.audio_combo, 1)
        row6.addWidget(QLabel("偏移"))
        self.offset_spin = QSpinBox()
        self.offset_spin.setRange(-600000, 600000)
        self.offset_spin.setSuffix(" ms")
        self.offset_spin.setFixedWidth(96)
        row6.addWidget(self.offset_spin)
        self.export_dir_btn = ghost_btn("导出到…", "folder")
        row6.addWidget(self.export_dir_btn)
        self.b_export = primary_btn("开始导出", "play")
        row6.addWidget(self.b_export)
        self.b_cancel_export = ghost_btn("取消导出", "close")
        self.b_cancel_export.setVisible(False)
        row6.addWidget(self.b_cancel_export)
        l6.addLayout(row6)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setVisible(False)
        l6.addWidget(self.progress)
        st_row = QHBoxLayout()
        self.export_status = QLabel("就绪 · 导出在后台进行，可继续剪辑；进行中请勿关闭软件")
        self.export_status.setObjectName("HintLabel")
        self.export_status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        st_row.addWidget(self.export_status, 1)
        self.open_export_btn = ghost_btn("打开导出文件夹", "open")
        self.open_export_btn.setVisible(False)
        st_row.addWidget(self.open_export_btn)
        l6.addLayout(st_row)
        self.body.addWidget(c6)

        # ---------- 信号绑定（全部走 clicked.connect，第二参数仅作图标名） ----------
        self.b_play.clicked.connect(self._toggle_play)
        self.speed_combo.activated.connect(lambda _i: self._set_speed())
        self.goto_edit.returnPressed.connect(self._goto_input)
        self.b_in.clicked.connect(lambda: self.set_mark("in"))
        self.b_out.clicked.connect(lambda: self.set_mark("out"))
        self.b_mkclip.clicked.connect(self._add_clip)
        self.b_undo.clicked.connect(self.do_undo)
        self.b_redo.clicked.connect(self.do_redo)
        self.fmt_combo.currentTextChanged.connect(self._sync_codecs)
        self.audio_combo.currentIndexChanged.connect(self._sync_audio_mode)
        self.offset_spin.valueChanged.connect(self._sync_audio_offset)
        self.export_dir_btn.clicked.connect(self._choose_export_dir)
        self.b_export.clicked.connect(self._start_export)
        self.b_cancel_export.clicked.connect(self._cancel_export)
        self.open_export_btn.clicked.connect(self._open_export_folder)

    def _open_export_folder(self):
        import subprocess
        for p in getattr(self, "_export_paths", []):
            if os.path.exists(p):
                subprocess.Popen(["explorer", "/select,", os.path.normpath(p)])
                return

        for btn, fn in ((self._find_btn(r0, "打开项目"), self._open_project),
                        (self._find_btn(r0, "保存项目"), self._save_project_now),
                        (self._find_btn(r0, "另存为"), lambda: self._save_project_now(True)),
                        (self._find_btn(r0, "＋ 导入视频"), self._import_media),
                        (self._find_btn(r0, "＋ 导入音频"), self._import_audio),
                        (self._find_btn(tz, "清除标记"), self._clear_marks),
                        (self._find_btn(tz, "书签 M"), self._add_bookmark),
                        (self._find_btn(tz, "删书签"), self._del_bookmark),
                        (self._find_btn(row4, "上移"), lambda: self._move_clip(-1)),
                        (self._find_btn(row4, "下移"), lambda: self._move_clip(1)),
                        (self._find_btn(row4, "删除"), self._del_clip)):
            if btn is not None:
                btn.clicked.connect(fn)
        self._sync_codecs(self.fmt_combo.currentText())
        self._sync_audio_ui()

    def _find_btn(self, lay, text):
        """按文字在布局中找按钮（UI 声明与信号绑定分离，防止传参混淆）"""
        for i in range(lay.count()):
            it = lay.itemAt(i)
            w = it.widget() if it else None
            if isinstance(w, QPushButton) and w.text() == text:
                return w
        return None

    # ================================================== 快捷键
    def _bind_shortcuts(self):
        pairs = [
            (Qt.Key_Left, lambda: self.step_frame(-1)),
            (Qt.Key_Right, lambda: self.step_frame(1)),
            (Qt.SHIFT | Qt.Key_Left, lambda: self.step_frame(-10)),
            (Qt.SHIFT | Qt.Key_Right, lambda: self.step_frame(10)),
            (Qt.Key_Up, lambda: self.step_frame(int(self.current_fps()))),
            (Qt.Key_Down, lambda: self.step_frame(-int(self.current_fps()))),
            (Qt.Key_I, lambda: self.set_mark("in")),
            (Qt.Key_O, lambda: self.set_mark("out")),
            (Qt.Key_M, self._add_bookmark),
            (Qt.Key_Space, self._toggle_play),
        ]
        for key, fn in pairs:
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.WidgetWithChildrenShortcut)
            sc.activated.connect(fn)

    # ================================================== 解码线程
    def _ensure_decode_worker(self):
        m = self.cur_media_info()
        if m is None:
            self._stop_decode_worker()
            self.preview.setText("导入视频开始剪辑")
            self.preview.setPixmap(QPixmap())
            return False
        path = m["path"]
        if self._decode_worker is not None and self._decode_worker.path == path:
            return True
        self._stop_decode_worker()
        self._stopping_workers = [w for w in self._stopping_workers if w.isRunning()]
        worker = _DecodeWorker(path)
        worker.preview_ready.connect(self._on_preview_ready)
        worker.thumb_ready.connect(self._on_thumb_ready)
        self._decode_worker = worker
        worker.start()
        return True

    def _stop_decode_worker(self):
        if self._decode_worker is not None:
            self._decode_worker.stop()
            self._stopping_workers.append(self._decode_worker)   # 防 GC 崩溃
            self._decode_worker = None

    def _on_preview_ready(self, idx: int, img: QImage):
        if idx != self.frame:
            return
        w = max(160, self.preview.width())
        h = max(90, self.preview.height())
        pm = QPixmap.fromImage(img).scaled(w, h, Qt.KeepAspectRatio,
                                           Qt.SmoothTransformation)
        self.preview.setPixmap(pm)
        self.frame_info_label.setText(
            f"帧 {idx:,} / {self.current_media_frames():,} · {_tc(idx, self.current_fps())}")
        self.timeline.update()

    def _on_thumb_ready(self, idx: int, img: QImage):
        self._thumbs[idx] = QPixmap.fromImage(img)
        self._thumb_pending.discard(idx)
        self.timeline.update()

    def _dispatch_thumbs(self):
        m = self.cur_media_info()
        if m is None or self._decode_worker is None:
            return
        targets = self.timeline._thumb_target_frames()
        pending = [f for f in targets
                   if f not in self._thumbs and f not in self._thumb_pending]
        if pending:
            self._thumb_pending.update(pending)
            self._decode_worker.request_thumbs(pending)

    # ================================================== 状态查询
    def cur_media_info(self):
        if 0 <= self.cur_media_idx < len(self.project.medias):
            return self.project.medias[self.cur_media_idx]
        return self.project.medias[0] if self.project.medias else None

    def current_media_frames(self) -> int:
        m = self.cur_media_info()
        return int(m.get("frames", 0)) if m else 0

    def current_fps(self) -> float:
        m = self.cur_media_info()
        return float(m.get("fps", 30.0)) if m else 30.0

    def get_thumbnail(self, frame: int):
        return self._thumbs.get(frame)

    # ================================================== 缩放
    def _set_zoom(self, v: int):
        self.view_frames = int(60 + 19940 * (100 - v) / 99)
        self._thumbs.clear()
        self._thumb_pending.clear()
        self.timeline.update()

    def zoom_timeline(self, delta: int):
        factor = 1.3 if delta > 0 else 1 / 1.3
        top = max(60, self.current_media_frames() or 99999)
        self.view_frames = int(max(60, min(top, self.view_frames / factor)))
        self.zoom_slider.blockSignals(True)
        self.zoom_slider.setValue(
            max(1, min(100, round(100 - (self.view_frames - 60) * 99 / 19940))))
        self.zoom_slider.blockSignals(False)
        self._thumbs.clear()
        self._thumb_pending.clear()
        self.timeline.update()

    # ================================================== 预览与播放
    def seek_frame(self, frame: int):
        if self.cur_media_info() is None:
            return
        self.frame = max(0, min(int(frame), max(0, self.current_media_frames() - 1)))
        if self._decode_worker is not None:
            self._decode_worker.request_preview(self.frame)
        self.frame_info_label.setText(
            f"帧 {self.frame:,} / {self.current_media_frames():,} · "
            f"{_tc(self.frame, self.current_fps())}")
        self.timeline.update()

    def step_frame(self, delta: int):
        self.seek_frame(self.frame + int(delta))

    def _toggle_play(self):
        if self._play_timer.isActive():
            self._play_timer.stop()
            self._playback_active = False
            self.b_play.setText("▶ 播放")
            return
        if self.cur_media_info() is None:
            self.toast("请先导入视频", "warn")
            return
        self._play_start_frame = self.frame
        self._play_elapsed = QElapsedTimer()
        self._play_elapsed.start()
        self._playback_active = True
        self._play_timer.setInterval(
            max(16, int(1000 / self.current_fps() / max(self.speed, 0.5) / 2)))
        self._play_timer.start()
        self.b_play.setText("⏸ 暂停")

    def _play_tick(self):
        if self._play_elapsed is None:
            self._play_timer.stop()
            return
        target = self._play_start_frame + int(
            self._play_elapsed.elapsed() / 1000 * self.current_fps() * self.speed)
        if target >= self.current_media_frames():
            self._play_timer.stop()
            self._playback_active = False
            self.b_play.setText("▶ 播放")
            self.seek_frame(self.current_media_frames() - 1)
            return
        self.frame = target
        if self._decode_worker is not None:
            self._decode_worker.request_preview(target)
        self.frame_info_label.setText(
            f"帧 {self.frame:,} / {self.current_media_frames():,} · "
            f"{_tc(self.frame, self.current_fps())}")
        self.timeline.update()

    def _set_speed(self):
        self.speed = float(self.speed_combo.currentText().rstrip("x")) or 1.0
        if self._play_timer.isActive():
            self._toggle_play()
            self._toggle_play()

    def _goto_input(self):
        text = (self.goto_edit.text() or "").strip()
        if not text:
            return
        try:
            if ":" in text:
                parts = [int(x) for x in text.split(":")]
                fps = self.current_fps()
                if len(parts) == 4:
                    self.seek_frame((parts[0] * 3600 + parts[1] * 60 + parts[2]) * fps + parts[3])
                elif len(parts) == 3:
                    self.seek_frame((parts[0] * 3600 + parts[1] * 60 + parts[2]) * fps)
                else:
                    raise ValueError
            else:
                self.seek_frame(int(float(text)))
        except (ValueError, ZeroDivisionError):
            self.toast("无法识别的跳转位置（支持帧号 / 时间码）", "warn")

    # ================================================== 打点与片段
    def set_mark(self, which: str):
        if self.cur_media_info() is None:
            self.toast("请先导入视频", "warn")
            return
        self.push_undo()
        if which == "in":
            self.mark_in = self.frame
            if self.mark_out is not None and self.mark_out <= self.frame:
                self.mark_out = None
        else:
            self.mark_out = self.frame
            if self.mark_in is not None and self.mark_in >= self.frame:
                self.mark_in = None
        self.timeline.update()
        self._autosave_now()
        self.toast(f"已标记{'入' if which == 'in' else '出'}点 帧 {self.frame}", "success")

    def _clear_marks(self):
        self.mark_in = self.mark_out = None
        self.timeline.update()

    def begin_handle(self, which: str):
        self.handle_drag = which

    def drag_handle_to(self, frame: int):
        if self.handle_drag == "in":
            top = (self.mark_out - 1) if self.mark_out is not None else \
                self.current_media_frames() - 1
            self.mark_in = max(0, min(int(frame), top))
        elif self.handle_drag == "out":
            lo = (self.mark_in + 1) if self.mark_in is not None else 1
            self.mark_out = max(lo, min(int(frame), self.current_media_frames() - 1))
        self.timeline.update()

    def end_handle(self):
        self.handle_drag = None
        self.timeline.update()

    def _add_clip(self):
        if self.mark_in is None or self.mark_out is None:
            self.toast("请先用 I / O 标记入出点（或点击时间轴拖拽）", "warn")
            return
        if self.mark_out <= self.mark_in:
            self.toast("出点必须大于入点", "warn")
            return
        self.push_undo()
        clip = self.project.add_clip(self.cur_media_idx, self.mark_in, self.mark_out)
        self._sync_clip_list()
        self.side_tabs.setCurrentIndex(0)
        self.mark_in = self.mark_out = None
        self.timeline.update()
        self._autosave_now()
        self.toast(f"片段已添加（{clip['end'] - clip['start']} 帧）", "success")

    def _sync_clip_list(self):
        self.clip_list.blockSignals(True)
        self.clip_list.clear()
        fps = self.project.base_fps()
        for i, c in enumerate(self.project.clips):
            m = self.project.medias[c["media"]]
            n = c["end"] - c["start"]
            item = QListWidgetItem(f"#{i + 1}  {os.path.basename(m['path'])}  "
                                   f"{c['start']:,}–{c['end']:,} 帧  {_tc(n, fps)}")
            item.setData(Qt.UserRole, i)
            self.clip_list.addItem(item)
        self.clip_list.blockSignals(False)

    def _cur_clip_index(self) -> int:
        row = self.clip_list.currentRow()
        if 0 <= row < self.clip_list.count():
            return int(self.clip_list.item(row).data(Qt.UserRole) or row)
        return -1

    def _del_clip(self):
        i = self._cur_clip_index()
        if i < 0:
            self.toast("请先在列表中选择片段", "warn")
            return
        self.push_undo()
        self.project.clips.pop(i)
        self._sync_clip_list()
        self._autosave_now()
        self.toast("片段已删除", "info")

    def _move_clip(self, delta: int):
        i = self._cur_clip_index()
        j = i + delta
        if i < 0 or not (0 <= j < len(self.project.clips)):
            self.toast("请先在列表中选择片段", "warn")
            return
        self.push_undo()
        clips = self.project.clips
        clips[i], clips[j] = clips[j], clips[i]
        self._sync_clip_list()
        self.clip_list.setCurrentRow(j)
        self._autosave_now()

    def _clips_reordered(self, *args):
        order = [int(self.clip_list.item(i).data(Qt.UserRole) or i)
                 for i in range(self.clip_list.count())]
        if sorted(order) != list(range(len(self.project.clips))):
            return
        self.push_undo()
        clips = self.project.clips
        self.project.clips = [clips[i] for i in order]
        self._sync_clip_list()
        self._autosave_now()

    def _clip_menu(self, pos):
        """片段列表右键菜单：跳转 / 上移 / 下移 / 删除"""
        from PySide6.QtWidgets import QMenu
        it = self.clip_list.itemAt(pos)
        if it is None:
            return
        self.clip_list.setCurrentItem(it)
        menu = QMenu(self)
        a_goto = menu.addAction("跳转到此段起始帧")
        a_up = menu.addAction("上移")
        a_down = menu.addAction("下移")
        menu.addSeparator()
        a_del = menu.addAction("删除此片段")
        act = menu.exec(self.clip_list.mapToGlobal(pos))
        if act is a_goto:
            self._clip_clicked(it)
        elif act is a_up:
            self._move_clip(-1)
        elif act is a_down:
            self._move_clip(1)
        elif act is a_del:
            self._del_clip()

    def _clip_clicked(self, item):
        row = self.clip_list.row(item)
        data = int(item.data(Qt.UserRole) or row)
        if not (0 <= data < len(self.project.clips)):
            return
        c = self.project.clips[data]
        if c["media"] != self.cur_media_idx:
            self.cur_media_idx = c["media"]
            self.mark_in = self.mark_out = None
            self._refresh_media_flow()
            self._refresh_media_info()
            self._thumbs.clear()
            self._thumb_pending.clear()
            if not self._ensure_decode_worker():
                return
        self.seek_frame(c["start"])

    # ================================================== 撤销 / 重做
    def _snapshot_state(self) -> dict:
        return copy.deepcopy({"clips": self.project.clips,
                              "audio_mode": self.project.audio_mode,
                              "audio_offset_ms": self.project.audio_offset_ms,
                              "audio_path": self.project.audio_path})

    def _restore_state(self, state: dict):
        self.project.clips = copy.deepcopy(state["clips"])
        self.project.audio_mode = state["audio_mode"]
        self.project.audio_offset_ms = state["audio_offset_ms"]
        self.project.audio_path = state["audio_path"]
        self._sync_clip_list()
        self._sync_audio_ui()
        self._autosave_now()

    def push_undo(self):
        self._undo_stack.append(self._snapshot_state())
        if len(self._undo_stack) > 60:
            self._undo_stack.pop(0)
        self._redo_stack.clear()

    def do_undo(self):
        if not self._undo_stack:
            self.toast("没有可撤销的操作", "info")
            return
        self._redo_stack.append(self._snapshot_state())
        self._restore_state(self._undo_stack.pop())
        self.toast("已撤销", "info")

    def do_redo(self):
        if not self._redo_stack:
            self.toast("没有可重做的操作", "info")
            return
        self._undo_stack.append(self._snapshot_state())
        self._restore_state(self._redo_stack.pop())
        self.toast("已重做", "info")

    # ================================================== 素材 / 音频导入
    def _add_video_paths(self, paths: list):
        """导入视频（按钮选择与拖拽共用入口）"""
        paths = [p for p in (paths or []) if p and os.path.exists(p)]
        if not paths:
            return
        last_idx = self.cur_media_idx
        for p in paths:
            try:
                info = probe(p)
            except VideoError as e:
                self.toast(str(e), "error")
                continue
            last_idx = self.project.add_media(info)
            if info.get("vfr"):
                self.toast("检测到可变帧率（VFR）素材，已按平均帧率统一处理", "warn")
        self.cur_media_idx = last_idx
        self.frame = 0
        self.mark_in = self.mark_out = None
        self._thumbs.clear()
        self._thumb_pending.clear()
        self._refresh_media_flow()
        self._refresh_media_info()
        self._ensure_decode_worker()
        self.seek_frame(0)
        self._thumb_timer.start()
        self.side_tabs.setCurrentIndex(1)
        self._autosave_now()

    def _set_audio_path(self, path: str):
        """设置外挂音频（按钮选择与拖拽共用入口）"""
        if not path or not os.path.exists(path):
            return
        try:
            info = audio_info(path)
        except VideoError as e:
            self.toast(str(e), "error")
            return
        self.push_undo()
        self.project.audio_path = path
        if self.project.audio_mode == "none":
            self.project.audio_mode = "replace"
        self._sync_audio_ui()
        self._autosave_now()
        self.toast(f"音频已导入（{info['codec']} {info['duration']:.1f}s）", "success")

    def _import_media(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self.window(), "导入视频", "",
            "视频 (*.mp4 *.mkv *.mov *.avi *.webm *.m4v *.ts *.flv)")
        self._add_video_paths([p for p in (paths or []) if p])

    def _import_audio(self):
        path, _ = QFileDialog.getOpenFileName(
            self.window(), "导入音频", "",
            "音频 (*.mp3 *.wav *.aac *.m4a *.flac *.ogg *.wma)")
        if path:
            self._set_audio_path(path)

    # ---------------- 拖拽导入 ----------------
    VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".ts", ".flv"}
    AUDIO_EXTS = {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg", ".wma"}

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            for url in e.mimeData().urls():
                ext = os.path.splitext(url.toLocalFile())[1].lower()
                if ext in self.VIDEO_EXTS or ext in self.AUDIO_EXTS:
                    e.acceptProposedAction()
                    return

    def dropEvent(self, e):
        vids, auds = [], []
        for url in e.mimeData().urls():
            p = url.toLocalFile()
            ext = os.path.splitext(p)[1].lower()
            if ext in self.VIDEO_EXTS:
                vids.append(p)
            elif ext in self.AUDIO_EXTS:
                auds.append(p)
        if vids:
            self._add_video_paths(vids)
        for p in auds[:1]:
            self._set_audio_path(p)

    def _refresh_media_info(self):
        m = self.cur_media_info()
        if not m:
            self.media_info.setText("未选择")
            return
        vfr = " · VFR 已统一" if m.get("vfr") else ""
        au = " · 含音轨" if m.get("has_audio") else " · 无音轨"
        self.media_info.setText(
            f"{m['width']}×{m['height']} · {m['fps']} fps · {m['frames']:,} 帧 · "
            f"{m['duration']:.1f}s · {m['codec']}{au}{vfr}")

    def _refresh_media_flow(self):
        while self.media_flow.count():
            item = self.media_flow.takeAt(0)
            if item and item.widget():
                item.widget().deleteLater()
        for i, m in enumerate(self.project.medias):
            chip = _MediaChip(os.path.basename(m["path"]), i, self._select_media)
            if i == self.cur_media_idx:
                chip.setProperty("fav", True)
            self.media_flow.addWidget(chip)
        self.media_flow.invalidate()
        parent_widget = self.media_flow.parentWidget()
        if parent_widget:
            parent_widget.update()

    def _select_media(self, idx: int):
        if not (0 <= idx < len(self.project.medias)):
            return
        self.cur_media_idx = idx
        self.frame = 0
        self.mark_in = self.mark_out = None
        self._thumbs.clear()
        self._thumb_pending.clear()
        self._refresh_media_flow()
        self._refresh_media_info()
        self._ensure_decode_worker()
        self.seek_frame(0)
        self._thumb_timer.start()

    # ================================================== 音频模式 UI 同步
    def _sync_audio_ui(self):
        idx = {"replace": 0, "mix": 1, "none": 2}.get(self.project.audio_mode, 0)
        self.audio_combo.blockSignals(True)
        self.audio_combo.setCurrentIndex(idx)
        self.audio_combo.blockSignals(False)
        self.offset_spin.blockSignals(True)
        self.offset_spin.setValue(int(self.project.audio_offset_ms))
        self.offset_spin.blockSignals(False)

    def _sync_audio_mode(self, idx: int):
        self.project.audio_mode = {0: "replace", 1: "mix", 2: "none"}.get(idx, "replace")
        self._autosave_now()

    def _sync_audio_offset(self, val: int):
        self.project.audio_offset_ms = int(val)
        self._autosave_now()

    # ================================================== 项目持久化
    def _autosave_path(self) -> str:
        return os.path.join(data_dir(), "ve_autosave.vedp")

    def _check_autosave_banner(self):
        path = self._autosave_path()
        if os.path.exists(path):
            mtime = time.strftime("%m-%d %H:%M", time.localtime(os.path.getmtime(path)))
            self.recovery_banner.setText(f"检测到自动保存的剪辑项目（{mtime}），上次可能未完成：")
            self.recovery_banner.setVisible(True)
            self.recovery_path.setText(path)
            self.recovery_row.setVisible(True)

    def _recover_autosave(self):
        path = self._autosave_path()
        if os.path.exists(path):
            self._load_project_from(path, from_autosave=True)
        self._hide_recovery()

    def _discard_autosave(self):
        path = self._autosave_path()
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError:
            pass
        self._hide_recovery()
        self.toast("已丢弃自动保存的项目", "info")

    def _hide_recovery(self):
        self.recovery_banner.setVisible(False)
        self.recovery_row.setVisible(False)

    def _dismiss_missing(self):
        self.missing_banner.setVisible(False)
        self.missing_row.setVisible(False)

    def _relink_missing(self):
        missing = self.project.missing_medias()
        if not missing:
            self._dismiss_missing()
            return
        path, _ = QFileDialog.getOpenFileName(
            self.window(), f"重新指向：{os.path.basename(missing[0])}", "",
            "视频 (*.mp4 *.mkv *.mov *.avi *.webm)")
        if not path:
            return
        for m in self.project.medias:
            if os.path.normpath(m["path"]) == os.path.normpath(missing[0]):
                m["path"] = path
        self._dismiss_missing()
        self.cur_media_idx = 0
        self._thumbs.clear()
        self._thumb_pending.clear()
        self._refresh_media_flow()
        self._refresh_media_info()
        self._ensure_decode_worker()
        self.seek_frame(0)
        self._thumb_timer.start()
        self.toast("素材已重新指向", "success")

    def _autosave(self):
        if not (self.project.medias and self._dirty):
            return
        try:
            self.project.name = self.project_name.text() or "未保存项目"
            self.project.save(self._autosave_path())
        except OSError:
            pass

    def _autosave_now(self):
        self._dirty = True
        self._autosave()

    def _save_project_now(self, save_as: bool = False):
        if not self.project.medias:
            self.toast("项目为空，请先导入视频", "warn")
            return
        path = self.project_path
        if save_as or not path:
            d = self._export_dir()
            path, _ = QFileDialog.getSaveFileName(self.window(), "保存剪辑项目",
                                                  os.path.join(d, "剪辑项目.vedp"),
                                                  "剪辑项目 (*.vedp)")
            if not path:
                return
        try:
            self.project.name = self.project_name.text() or "未保存项目"
            self.project.save(path)
        except OSError as e:
            self.toast(f"项目保存失败：{e}", "error")
            return
        self.project_path = path
        self._dirty = False
        try:
            if os.path.exists(self._autosave_path()):
                os.remove(self._autosave_path())
        except OSError:
            pass
        self._hide_recovery()
        self.toast(f"项目已保存：{os.path.basename(path)}", "success")

    def _open_project(self):
        path, _ = QFileDialog.getOpenFileName(self.window(), "打开剪辑项目", "",
                                              "剪辑项目 (*.vedp)")
        if path:
            self._load_project_from(path)

    def _load_project_from(self, path: str, from_autosave: bool = False):
        try:
            self.project = Project.load(path)
        except Exception as e:
            self.toast(f"项目加载失败：{e}", "error")
            return
        self.project_path = "" if from_autosave else path
        self.project_name.setText(self.project.name or "未保存项目")
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._dirty = not from_autosave
        self.cur_media_idx = 0
        self.frame = 0
        self.mark_in = self.mark_out = None
        self._thumbs.clear()
        self._thumb_pending.clear()
        self._refresh_media_flow()
        self._refresh_media_info()
        self._ensure_decode_worker()
        self._sync_clip_list()
        self._refresh_bookmarks()
        self._sync_audio_ui()
        self.fmt_combo.blockSignals(True)
        self.fmt_combo.setCurrentText(self.project.export_format
                                      if self.project.export_format in
                                      ("MP4", "MKV", "MOV", "WebM")
                                      else "MP4")
        self.fmt_combo.blockSignals(False)
        self._sync_codecs(self.fmt_combo.currentText())
        self.quality_combo.setCurrentIndex({"high": 0, "medium": 1, "low": 2}.get(
            self.project.export_quality, 0))
        self.mode_combo.setCurrentIndex(0 if self.project.export_mode == "merge" else 1)
        self.scale_combo.setCurrentIndex({0: 0, 1080: 1, 720: 2, 480: 3}.get(
            int(getattr(self.project, "export_scale", 0) or 0), 0))
        self.speed_export_combo.setCurrentIndex(
            {1.0: 0, 1.5: 1, 2.0: 2, 3.0: 3}.get(
                float(getattr(self.project, "export_speed", 1.0) or 1.0), 0))
        self.seek_frame(0)
        self._thumb_timer.start()
        missing = self.project.missing_medias()
        if missing:
            self.missing_banner.setText(
                f"⚠ 素材失联：{os.path.basename(missing[0])}（文件被移动或删除）")
            self.missing_banner.setVisible(True)
            self.missing_path.setText(missing[0])
            self.missing_row.setVisible(True)
        else:
            self._dismiss_missing()
        self.toast(f"项目已打开：{os.path.basename(path)}", "success")

    # ================================================== 书签
    def _add_bookmark(self):
        if self.cur_media_info() is None:
            return
        if self.frame not in self.project.bookmarks:
            self.project.bookmarks.append(self.frame)
            self.project.bookmarks.sort()
            self._refresh_bookmarks()
            self.side_tabs.setCurrentIndex(2)
            self.timeline.update()
            self.toast(f"书签已添加（帧 {self.frame}）", "success")

    def _del_bookmark(self):
        row = self.bm_list.currentRow()
        if 0 <= row < len(self.project.bookmarks):
            self.project.bookmarks.pop(row)
            self._refresh_bookmarks()
            self.timeline.update()

    def _refresh_bookmarks(self):
        self.bm_list.clear()
        fps = self.current_fps()
        for bm in self.project.bookmarks:
            self.bm_list.addItem(f"帧 {bm:,} · {_tc(bm, fps)}")

    def _bm_clicked(self, item):
        row = self.bm_list.row(item)
        if 0 <= row < len(self.project.bookmarks):
            self.seek_frame(self.project.bookmarks[row])

    # ================================================== 导出
    def _export_dir(self) -> str:
        d = str(Config.get(EXPORT_DIR_KEY, "") or "")
        return d if os.path.isdir(d) else os.path.expanduser("~/Documents")

    def _sync_codecs(self, fmt: str):
        self.codec_combo.clear()
        self.codec_combo.addItems({"MP4": ["h264", "hevc"], "MKV": ["h264", "hevc"],
                                   "MOV": ["h264"], "WebM": ["libvpx-vp9"]}.get(fmt, ["h264"]))

    def _choose_export_dir(self):
        d = QFileDialog.getExistingDirectory(self.window(), "选择导出目录",
                                             self._export_dir())
        if d:
            Config.set(EXPORT_DIR_KEY, d)
            self.toast(f"导出目录：{d}", "info")

    def _start_export(self):
        if self._exporting:
            return
        if not self.project.clips:
            self.toast("请先用 I / O 打点并生成片段", "warn")
            return
        self.project.export_format = self.fmt_combo.currentText()
        self.project.export_codec = self.codec_combo.currentText() or "h264"
        self.project.export_quality = ["high", "medium", "low"][self.quality_combo.currentIndex()]
        self.project.export_mode = "merge" if self.mode_combo.currentIndex() == 0 else "split"
        self.project.export_speed = [1.0, 1.5, 2.0, 3.0][self.speed_export_combo.currentIndex()]
        self.project.export_scale = [0, 1080, 720, 480][self.scale_combo.currentIndex()]
        ext = {"MP4": ".mp4", "MKV": ".mkv", "MOV": ".mov", "WebM": ".webm"}.get(
            self.project.export_format, ".mp4")
        stem = _safe_stem(self.project_name.text())
        out_dir = self._export_dir()
        if self.project.export_mode == "merge":
            out_path = os.path.join(out_dir, stem + ext)
            need_mb = max(200, int(self.project.total_duration() * 6))
            ok, msg = check_disk_space(out_path, need_mb)
            if not ok:
                self.toast(f"磁盘空间不足：{msg}，预计需要 {need_mb} MB 以上", "error")
                return
            jobs = [(out_path, copy.deepcopy(self.project.clips))]
        else:
            jobs = []
            for i, c in enumerate(self.project.clips, 1):
                p = os.path.join(out_dir, f"{stem}_片段{i:02d}{ext}")
                jobs.append((p, copy.deepcopy([c])))
        self._exporting = True
        self.b_export.setEnabled(False)
        self.b_cancel_export.setVisible(True)
        self.open_export_btn.setVisible(False)
        self.progress.setVisible(True)
        self.progress.setValue(0)
        self._export_paths = [out_path for out_path, _ in jobs]
        self.export_status.setText("准备导出…")
        self._export_thread = _ExportQThread(self.project, jobs)
        self._export_thread.progress.connect(self._on_export_progress)
        self._export_thread.finished_sig.connect(self._on_export_done)
        self._export_thread.start()

    def _on_export_progress(self, done: int, total: int, eta: float):
        pct = int(done / max(1, total) * 100)
        self.progress.setValue(pct)
        eta_s = f"{int(eta // 60)} 分 {int(eta % 60)} 秒" if eta > 0 else "即将完成"
        self.export_status.setText(f"导出中：{done:,}/{total:,} 帧（{pct}%）· 预计剩余 {eta_s}")

    def _on_export_done(self, ok: bool, message: str):
        self._exporting = False
        self.b_export.setEnabled(True)
        self.b_cancel_export.setVisible(False)
        self.progress.setVisible(ok)
        if ok:
            self.progress.setValue(100)
            self.export_status.setText("✓ 导出完成：" + message)
            self.open_export_btn.setVisible(True)
            from app.core import history as _hist
            for _p in getattr(self, "_export_paths", []):
                _hist.record("视频剪辑", "", _p)
            from app.ui.widgets import beep_done
            beep_done()
            if Config.get_bool("output/open_after", False):
                self._open_export_folder()
            self.toast("导出完成：" + message, "success")
        else:
            self.progress.setValue(0)
            self.export_status.setText("✗ " + message)
            self.toast(message, "error")

    def _cancel_export(self):
        if self._export_thread is not None:
            self._export_thread.cancel()
            self.export_status.setText("正在取消…")

    def is_exporting(self) -> bool:
        return self._exporting
