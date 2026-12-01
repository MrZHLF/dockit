# -*- coding: utf-8 -*-
"""视频工具箱：提取音频 / 压缩视频 / 转 GIF / 截帧（PyAV + Pillow，全离线免费）"""
import os

from PySide6.QtWidgets import (QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QSpinBox,
                               QTabWidget, QVBoxLayout, QWidget)

from app.core import converters
from app.core.video_tools import probe_quick as _vprobe
from app.core.video_tools import (COMPRESS_PRESETS, extract_audio, extract_frames,
                                  compress_video, video_to_gif)
from app.ui.pages.convert_base import ConvertPageBase
from app.ui.widgets import PageTemplate, note_card

VIDEO_SUFFIXES = [".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".ts", ".flv"]
VIDEO_TITLE = "视频文件"


class VideoInfoMixin:
    """在选项区顶部显示已添加视频的时长/分辨率/音轨信息（帮用户填开始秒等参数）"""

    def _init_video_info(self, lay):
        from PySide6.QtWidgets import QLabel
        self.vinfo = QLabel("")
        self.vinfo.setObjectName("HintLabel")
        self.vinfo.setStyleSheet("color:#0EA5E9;")
        self.vinfo.setWordWrap(True)
        lay.addWidget(self.vinfo)
        self.drop.changed.connect(self._update_vinfo)

    def _update_vinfo(self):
        paths = self.drop.paths
        if not paths:
            self.vinfo.setText("")
            return
        try:
            info = _vprobe(paths[0])
            mm, ss = divmod(int(info["duration"] + 0.5), 60)
            au = "含音轨" if info.get("has_audio") else "无音轨"
            extra = f" 等 {len(paths)} 个文件" if len(paths) > 1 else ""
            self.vinfo.setText(
                f"📹 {os.path.basename(paths[0])}{extra}：时长 {mm:02d}:{ss:02d} · "
                f"{info['size'][0]}×{info['size'][1]} · {au}")
        except Exception as e:
            self.vinfo.setText(f"无法读取视频信息：{e}")


class ExtractAudioPage(ConvertPageBase, VideoInfoMixin):
    page_id = "extract_audio"
    suffixes = VIDEO_SUFFIXES
    file_title = VIDEO_TITLE
    single = False

    def __init__(self):
        super().__init__("提取音频", "把视频中的音轨提取为 M4A/MP3/WAV/FLAC 音频文件")
        self.run_btn.setText("开始提取")

    def add_options(self, lay):
        self._init_video_info(lay)
        row = QHBoxLayout()
        row.addWidget(QLabel("音频格式"))
        self.fmt = QComboBox()
        self.fmt.addItems(["M4A（推荐）", "MP3", "WAV（无损）", "FLAC（无损）"])
        row.addWidget(self.fmt, 1)
        lay.addLayout(row)
        note_card(lay, ["仅保留声音、去掉画面，体积会大幅缩小；MP3/WAV 由本机 FFmpeg 提供。"])

    def make_runner(self):
        fmt = self.fmt.currentText().split("（")[0]
        def run(job):
            return extract_audio(job["src"], job["out_dir"], fmt, job.get("conflict", "rename"))
        return run


class CompressVideoPage(ConvertPageBase, VideoInfoMixin):
    page_id = "compress_video"
    suffixes = VIDEO_SUFFIXES
    file_title = VIDEO_TITLE
    single = False

    def __init__(self):
        super().__init__("视频压缩", "重编码压缩手机视频/录屏，大幅减小体积，方便发送与存档")
        self.run_btn.setText("开始压缩")

    def add_options(self, lay):
        self._init_video_info(lay)
        row = QHBoxLayout()
        row.addWidget(QLabel("压缩强度"))
        self.level = QComboBox()
        self.level.addItems(list(COMPRESS_PRESETS.keys()))
        self.level.setCurrentIndex(1)
        row.addWidget(self.level, 1)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("分辨率"))
        self.scale = QComboBox()
        self.scale.addItems(["原始", "1080p", "720p", "480p"])
        self.scale.setCurrentIndex(0)
        row2.addWidget(self.scale, 1)
        lay.addLayout(row)
        lay.addLayout(row2)
        note_card(lay, ["压缩原理是重新编码（H.264），清晰度肉眼几乎无差别；"
                        "选低分辨率可进一步缩小体积。"])

    def make_runner(self):
        level = self.level.currentText()
        scale = self.scale.currentText()
        def run(job):
            return compress_video(job["src"], job["out_dir"], level, scale,
                                  job.get("conflict", "rename"))
        return run


class GifPage(ConvertPageBase, VideoInfoMixin):
    page_id = "video_gif"
    suffixes = VIDEO_SUFFIXES
    file_title = VIDEO_TITLE
    single = True
    hint_text = "添加一个视频，选取片段转成 GIF 动图（表情包、文档配图）"

    def __init__(self):
        super().__init__("视频转 GIF", "选取视频片段转成 GIF 动图（表情包 / 文档配图）")
        self.run_btn.setText("开始转换")

    def add_options(self, lay):
        self._init_video_info(lay)
        row = QHBoxLayout()
        row.addWidget(QLabel("开始（秒）"))
        self.start = QDoubleSpinBox()
        self.start.setRange(0, 36000)
        self.start.setDecimals(1)
        row.addWidget(self.start, 1)
        row.addWidget(QLabel("时长（秒）"))
        self.dur = QDoubleSpinBox()
        self.dur.setRange(0.5, 120)
        self.dur.setDecimals(1)
        self.dur.setValue(5.0)
        row.addWidget(self.dur, 1)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("帧率"))
        self.fps = QSpinBox()
        self.fps.setRange(2, 24)
        self.fps.setValue(12)
        row2.addWidget(self.fps, 1)
        row2.addWidget(QLabel("宽度"))
        self.gif_w = QComboBox()
        self.gif_w.addItems(["240", "360（推荐）", "480", "640"])
        self.gif_w.setCurrentIndex(1)
        row2.addWidget(self.gif_w, 1)
        lay.addLayout(row2)
        note_card(lay, ["帧率越高/时长越长，GIF 越大；表情包建议 8~12 帧、360 宽。"])

    def make_runner(self):
        start = float(self.start.value())
        dur = float(self.dur.value())
        fps = int(self.fps.value())
        width = int(self.gif_w.currentText().split("（")[0])
        def run(job):
            return video_to_gif(job["src"], job["out_dir"], start, dur, fps, width,
                                job.get("conflict", "rename"))
        return run


class FramesPage(ConvertPageBase, VideoInfoMixin):
    page_id = "video_frames"
    suffixes = VIDEO_SUFFIXES
    file_title = VIDEO_TITLE
    single = True
    hint_text = "添加一个视频，按间隔连续截图或截取指定秒的画面"

    def __init__(self):
        super().__init__("视频截帧", "按间隔连续截图（做图集/封面挑选），或截取指定秒的画面")
        self.run_btn.setText("开始截帧")

    def add_options(self, lay):
        self._init_video_info(lay)
        row = QHBoxLayout()
        row.addWidget(QLabel("模式"))
        self.mode = QComboBox()
        self.mode.addItems(["按间隔连续截取", "仅截取指定秒"])
        self.mode.currentIndexChanged.connect(self._sync)
        row.addWidget(self.mode, 1)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        self.every_label = QLabel("间隔（秒）")
        row2.addWidget(self.every_label)
        self.every = QDoubleSpinBox()
        self.every.setRange(0.1, 600)
        self.every.setDecimals(1)
        self.every.setValue(5.0)
        row2.addWidget(self.every, 1)
        self.at_label = QLabel("指定（秒）")
        self.at_label.setVisible(False)
        row2.addWidget(self.at_label)
        self.at = QDoubleSpinBox()
        self.at.setRange(0, 36000)
        self.at.setDecimals(1)
        self.at.setVisible(False)
        row2.addWidget(self.at, 1)
        lay.addLayout(row2)
        row3 = QHBoxLayout()
        row3.addWidget(QLabel("图片格式"))
        self.fmt = QComboBox()
        self.fmt.addItems(["PNG（无损）", "JPG（体积小）"])
        row3.addWidget(self.fmt, 1)
        lay.addLayout(row3)
        note_card(lay, ["连续截取会生成一个以视频名命名的文件夹存放全部截图（上限 600 张）。"])

    def _sync(self, i):
        interval = (i == 0)
        self.every_label.setVisible(interval)
        self.every.setVisible(interval)
        self.at_label.setVisible(not interval)
        self.at.setVisible(not interval)

    def make_runner(self):
        mode = "interval" if self.mode.currentIndex() == 0 else "single"
        fmt = "png" if self.fmt.currentIndex() == 0 else "jpg"
        def run(job):
            return extract_frames(job["src"], job["out_dir"], mode,
                                  at_sec=float(self.at.value()),
                                  every_sec=float(self.every.value()),
                                  fmt=fmt)
        return run


class VideoToolsPage(PageTemplate):
    """视频工具箱容器：4 个子功能标签页"""

    def __init__(self):
        super().__init__("视频工具箱", "提取音频、压缩、转 GIF、截帧——剪辑之外的高频视频小操作",
                         max_width=1400, no_scroll=True)
        tabs = QTabWidget()
        self.body.addWidget(tabs, 1)
        pages = [ExtractAudioPage(), CompressVideoPage(), GifPage(), FramesPage()]
        for name, page in zip(("提取音频", "视频压缩", "转 GIF", "截帧"), pages):
            page.set_compact()
            tabs.addTab(page, name)
