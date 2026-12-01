# -*- coding: utf-8 -*-
"""视频剪辑项目数据模型（EDL）：非破坏式，素材以路径引用，导出时才生成新文件。"""
import json
import os
import time

PROJECT_VERSION = 1
VIDEO_EXTS = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".ts", ".flv"}
AUDIO_EXTS = {".mp3", ".wav", ".aac", ".m4a", ".flac", ".ogg", ".wma"}


class Project:
    """剪辑项目：素材列表 + 片段列表 + 外挂音频 + 书签 + 导出设置"""

    def __init__(self):
        self.name = "未保存项目"
        self.medias: list[dict] = []      # {path, width, height, fps, frames, duration, codec, has_audio, keep_audio, vfr}
        self.clips: list[dict] = []       # {media(索引), start, end, label}  帧区间 [start, end)
        self.audio_path = ""
        self.audio_mode = "replace"       # replace / mix / none
        self.audio_offset_ms = 0
        self.audio_loop = False
        self.bookmarks: list[int] = []    # 帧号列表
        self.export_format = "MP4"
        self.export_codec = "h264"
        self.export_quality = "high"
        self.export_mode = "merge"        # merge / split
        self.export_speed = 1.0           # 1.0 = 原速
        self.export_scale = 0             # 0=原始；否则为分辨率高度上限（如 720）
        self.updated_at = time.time()

    # ---------------- 素材 ----------------
    def add_media(self, info: dict) -> int:
        # 同路径不重复导入
        for i, m in enumerate(self.medias):
            if os.path.normpath(m["path"]) == os.path.normpath(info["path"]):
                return i
        self.medias.append(info)
        return len(self.medias) - 1

    def media_by_path(self, path: str):
        for m in self.medias:
            if os.path.normpath(m["path"]) == os.path.normpath(path):
                return m
        return None

    def missing_medias(self) -> list[str]:
        return [m["path"] for m in self.medias if not os.path.exists(m["path"])]

    # ---------------- 片段 ----------------
    def add_clip(self, media_index: int, start: int, end: int) -> dict:
        m = self.medias[media_index]
        start = max(0, min(start, m["frames"] - 1))
        end = max(start + 1, min(end, m["frames"]))
        clip = {"media": media_index, "start": start, "end": end,
                "label": f"#{len(self.clips) + 1} {os.path.basename(m['path'])}"}
        self.clips.append(clip)
        return clip

    def total_frames(self) -> int:
        return sum(c["end"] - c["start"] for c in self.clips)

    def total_duration(self) -> float:
        fps = self.base_fps()
        return self.total_frames() / fps if fps else 0.0

    def base_fps(self) -> float:
        if self.clips:
            return self.medias[self.clips[0]["media"]].get("fps", 30.0)
        return self.medias[0].get("fps", 30.0) if self.medias else 30.0

    def base_size(self) -> tuple[int, int]:
        src = self.medias[self.clips[0]["media"]] if self.clips else \
              (self.medias[0] if self.medias else {"width": 1280, "height": 720})
        return src.get("width", 1280), src.get("height", 720)

    # ---------------- 持久化 ----------------
    def to_dict(self) -> dict:
        return {"version": PROJECT_VERSION, "name": self.name,
                "medias": self.medias, "clips": self.clips,
                "audio": {"path": self.audio_path, "mode": self.audio_mode,
                          "offset_ms": self.audio_offset_ms, "loop": self.audio_loop},
                "bookmarks": self.bookmarks,
                "export": {"format": self.export_format, "codec": self.export_codec,
                           "quality": self.export_quality, "mode": self.export_mode,
                           "scale": self.export_scale},
                "updated_at": time.time()}

    def save(self, path: str):
        self.updated_at = time.time()
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, ensure_ascii=False, indent=1)
        os.replace(tmp, path)

    @classmethod
    def load(cls, path: str) -> "Project":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        p = cls()
        p.name = data.get("name", os.path.basename(path))
        p.medias = data.get("medias", [])
        p.clips = data.get("clips", [])
        a = data.get("audio", {})
        p.audio_path = a.get("path", "")
        p.audio_mode = a.get("mode", "replace")
        p.audio_offset_ms = a.get("offset_ms", 0)
        p.audio_loop = a.get("loop", False)
        p.bookmarks = data.get("bookmarks", [])
        e = data.get("export", {})
        p.export_format = e.get("format", "MP4")
        p.export_codec = e.get("codec", "h264")
        p.export_quality = e.get("quality", "high")
        p.export_mode = e.get("mode", "merge")
        p.export_speed = float(e.get("speed", 1.0) or 1.0)
        p.export_scale = int(e.get("scale", 0) or 0)
        p.updated_at = data.get("updated_at", time.time())
        return p
