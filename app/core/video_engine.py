# -*- coding: utf-8 -*-
"""PyAV 视频引擎：探测 / 帧级定位解码 / 缩略图 / 帧级导出（重编码+拼接+音频合成）
两遍式导出：先视频轨（帧级重编码拼接），再独立构建音轨写入——结构简单、对齐精确。
全部流式处理，导出先写临时文件成功后原子重命名。"""
import math
import os
from fractions import Fraction

import av
import numpy as np
from PIL import Image

from app.core.video_edl import AUDIO_EXTS, VIDEO_EXTS

AUDIO_RATE = 44100


class VideoError(Exception):
    """面向用户的视频处理错误"""


def is_video(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in VIDEO_EXTS


def is_audio(path: str) -> bool:
    return os.path.splitext(path)[1].lower() in AUDIO_EXTS


def probe(path: str) -> dict:
    """读取头信息（分辨率/帧率/总帧数/时长/编码/音轨），不做全量扫描"""
    try:
        c = av.open(path)
    except av.error.InvalidDataError as e:
        raise VideoError(f"文件损坏或编码不支持：{os.path.basename(path)}（{e}）")
    except FileNotFoundError:
        raise VideoError(f"文件不存在：{path}")
    except Exception as e:
        raise VideoError(f"无法打开：{os.path.basename(path)}（{e}）")
    try:
        vs = c.streams.video[0] if c.streams.video else None
        if vs is None:
            raise VideoError(f"没有视频轨道：{os.path.basename(path)}")
        fps = float(vs.average_rate) if vs.average_rate else 30.0
        dur = float(c.duration) / 1e6 if c.duration else 0.0
        frames = vs.frames or int(dur * fps) or 0
        vfr = False
        try:
            guessed = float(vs.guessed_rate) if vs.guessed_rate else fps
            if abs(guessed - fps) > 0.01:
                vfr = True
        except Exception:
            pass
        return {"path": path, "width": vs.width, "height": vs.height,
                "fps": round(fps, 3), "frames": frames, "duration": round(dur, 3),
                "codec": (vs.codec_context.name or "?").upper(),
                "has_audio": bool(c.streams.audio), "vfr": vfr,
                "pix_fmt": vs.pix_fmt or "yuv420p"}
    finally:
        c.close()


# ================================================================ 帧级解码

class FrameReader:
    """按帧号随机/顺序读取视频帧。r = FrameReader(path); img = r.frame_at(n)"""

    def __init__(self, path: str):
        self.path = path
        self._cont = av.open(path)
        self.vs = self._cont.streams.video[0]
        self.fps = float(self.vs.average_rate) or 30.0
        self.tb = self.vs.time_base
        self.width, self.height = self.vs.width, self.vs.height
        self.frames = self.vs.frames or 0
        self._last_pts = None

    def close(self):
        try:
            self._cont.close()
        except Exception:
            pass

    def frame_at(self, index: int):
        """返回第 index 帧（ndarray RGB）。就近 seek + 顺序解码。"""
        index = max(0, index)
        target_pts = int(index / self.fps / self.tb)
        if self._last_pts is None or target_pts < self._last_pts or \
                target_pts - self._last_pts > int(self.fps * 2 / self.tb):
            self._cont.seek(target_pts, stream=self.vs)
        for frame in self._cont.decode(video=0):
            if frame.pts is None:
                continue
            self._last_pts = frame.pts
            fidx = round(float(frame.pts * self.tb) * self.fps)
            if fidx >= index:
                return frame.to_ndarray(format="rgb24")
        return None

    def iter_frames(self, start: int, end: int):
        """顺序产出 [start, end) 的帧（导出用）"""
        target_pts = int(start / self.fps / self.tb)
        self._cont.seek(target_pts, stream=self.vs)
        for frame in self._cont.decode(video=0):
            if frame.pts is None:
                continue
            fidx = round(float(frame.pts * self.tb) * self.fps)
            if fidx < start:
                continue
            if fidx >= end:
                break
            yield frame


def thumbnail(path: str, index: int, width: int = 160):
    """取某帧缩略图（ndarray RGB，宽缩放到 width）"""
    r = FrameReader(path)
    try:
        arr = r.frame_at(index)
        if arr is None:
            return None
        img = Image.fromarray(arr)
        h = max(1, int(img.height * width / img.width))
        return np.ascontiguousarray(np.array(img.resize((width, h))))
    except Exception:
        return None
    finally:
        r.close()


# ================================================================ 音频

def audio_info(path: str) -> dict:
    c = av.open(path)
    try:
        a = c.streams.audio[0] if c.streams.audio else None
        if a is None:
            raise VideoError(f"没有音频轨道：{os.path.basename(path)}")
        dur = float(c.duration) / 1e6 if c.duration else 0.0
        return {"rate": a.codec_context.sample_rate or 44100,
                "channels": max(1, len(a.layout.channels)) if a.layout else 2,
                "duration": dur, "codec": (a.codec_context.name or "?").upper()}
    finally:
        c.close()


def iter_audio_samples(path: str, start_sec: float = 0.0):
    """顺序产出音频采样块（np.ndarray int16 单声道 44100Hz），从 start_sec 精确开始。
    多声道自动混为单声道。"""
    c = av.open(path)
    try:
        a = c.streams.audio[0] if c.streams.audio else None
        if a is None:
            return
        resampler = av.AudioResampler(format="s16", layout="mono", rate=AUDIO_RATE)
        c.seek(int(start_sec * 1e6))   # 容器级微秒 seek（粗定位）
        started = False
        for packet in c.demux(a):
            for frame in packet.decode():
                res = resampler.resample(frame)
                for f in res:
                    arr = f.to_ndarray().flatten().astype(np.int16)
                    if not started:
                        pts_t = float(frame.pts * frame.time_base) if frame.pts is not None \
                            else start_sec
                        if pts_t < start_sec - 0.002:
                            continue
                        drop = int(round(max(0.0, pts_t - start_sec) * AUDIO_RATE))
                        if drop >= arr.size:
                            continue
                        arr = arr[drop:]
                        started = True
                    if arr.size:
                        yield arr
    finally:
        c.close()


# ================================================================ 导出

QUALITY_PRESETS = {"high": {"crf": 18}, "medium": {"crf": 23}, "low": {"crf": 28}}

FORMAT_MATRIX = {
    "MP4": {"ext": ".mp4", "codecs": ["h264", "hevc"]},
    "MKV": {"ext": ".mkv", "codecs": ["h264", "hevc"]},
    "MOV": {"ext": ".mov", "codecs": ["h264"]},
    "WebM": {"ext": ".webm", "codecs": ["libvpx-vp9"]},
}


def check_disk_space(path: str, need_mb: int = 500) -> tuple[bool, str]:
    import shutil
    d = os.path.dirname(os.path.abspath(path)) or "."
    _t, _u, free = shutil.disk_usage(d)
    free_mb = free // (1024 * 1024)
    return free_mb >= need_mb, f"目标盘剩余 {free_mb:,} MB"


class ExportWorker:
    """两遍式帧级导出：①视频轨逐帧重编码拼接 ②独立构建音轨写入 AAC。
    流式处理、可取消、先写临时文件成功后原子重命名。
    progress(done_frames, total_frames, eta_seconds)"""

    def __init__(self, project, out_path: str):
        self.p = project
        self.out_path = out_path
        self.cancelled = False

    def cancel(self):
        self.cancelled = True

    # ---------------- 音轨构建 ----------------
    def _build_audio_track(self, fps: float, total_frames: int) -> np.ndarray | None:
        """构建成品音轨（float32 mono AUDIO_RATE），返回 None 表示无音频。
        成品以视频轨为准：外挂音频超长截断、按起始偏移对齐；混合模式叠加原音轨。"""
        p = self.p
        total = int(round(total_frames / fps * AUDIO_RATE))
        if total <= 0:
            return None
        ext_enabled = p.audio_mode in ("replace", "mix") and p.audio_path and \
            os.path.exists(p.audio_path)
        if not ext_enabled:
            return None
        out = np.zeros(total, dtype=np.float32)
        # 外挂音轨（按起始偏移对齐，铺满/截断）
        pos = int(round(p.audio_offset_ms / 1000.0 * AUDIO_RATE))
        if pos < total:
            for chunk in iter_audio_samples(p.audio_path, p.audio_offset_ms / 1000.0):
                take = min(total - pos, chunk.size)
                if take <= 0:
                    break
                out[pos:pos + take] += chunk[:take].astype(np.float32) / 32768.0
                pos += take
                if pos >= total:
                    break
        # 混合模式：叠加各片段的原音轨（按片段帧区间换算采样位置）
        if p.audio_mode == "mix":
            cursor_frames = 0
            for clip in p.clips:
                m = p.medias[clip["media"]]
                n_clip = clip["end"] - clip["start"]
                if m.get("has_audio"):
                    start_sec = clip["start"] / (m.get("fps", fps) or fps)
                    pos = int(round(cursor_frames / fps * AUDIO_RATE))
                    got_end = pos
                    for chunk in iter_audio_samples(m["path"], start_sec):
                        take = min(total - got_end, chunk.size)
                        if take <= 0:
                            break
                        out[got_end:got_end + take] += chunk[:take].astype(np.float32) / 32768.0
                        got_end += take
                        if got_end >= total:
                            break
                cursor_frames += n_clip
        np.clip(out, -1.0, 1.0, out=out)
        return out

    # ---------------- 主流程 ----------------
    def run(self, progress=None):
        p = self.p
        if not p.clips:
            raise VideoError("没有可导出的片段，请先生成片段")
        missing = p.missing_medias()
        if missing:
            raise VideoError(f"素材文件失联：{missing[0]}，请重新指向文件")
        w, h = p.base_size()
        scale = getattr(p, "export_scale", None) or 0
        if scale:
            if w >= h:
                nh = min(h, scale)
                nw = round(w * nh / h)
            else:
                nw = min(w, scale)
                nh = round(h * nw / w)
            w, h = nw - nw % 2, nh - nh % 2
        fps = p.base_fps()
        speed = getattr(p, "export_speed", 1.0) or 1.0
        total_frames = p.total_frames()
        fmt = FORMAT_MATRIX.get(p.export_format, FORMAT_MATRIX["MP4"])
        codec = p.export_codec if p.export_codec in fmt["codecs"] else fmt["codecs"][0]
        crf = QUALITY_PRESETS.get(p.export_quality, QUALITY_PRESETS["high"])["crf"]

        need_mb = max(200, int(p.total_duration() * 6))
        ok, msg = check_disk_space(self.out_path, need_mb)
        if not ok:
            raise VideoError(f"磁盘空间不足：{msg}，预计需要 {need_mb} MB 以上")

        tmp = self.out_path + ".exporting.mp4"
        readers: dict[str, FrameReader] = {}
        try:
            out = av.open(tmp, "w")
            vs = out.add_stream(codec, rate=Fraction(fps).limit_denominator(1000000))
            vs.width, vs.height = w, h
            vs.pix_fmt = "yuv420p"
            vs.options = {"crf": str(crf)}

            # ---------- 音轨预构建（float32 mono，独立解码，快） ----------
            audio = self._build_audio_track(fps, total_frames)
            if audio is not None and speed != 1.0:
                audio = audio[::max(1, int(round(speed)))]
            astream = None
            if audio is not None:
                astream = out.add_stream("aac", rate=AUDIO_RATE)
                astream.layout = "mono"

            # ---------- 交错复用：视频逐帧编码，音频按帧精确喂入 ----------
            import time as _t
            t0 = _t.time()
            done = 0
            audio_pos = 0   # 已写入的音频采样数
            audio_step = AUDIO_RATE / fps   # 每视频帧对应的音频采样数
            out_frames = 0  # 已输出的视频帧数（倍速 pts 编号用）
            readers: dict[str, FrameReader] = {}
            for clip in p.clips:
                if self.cancelled:
                    break
                m = p.medias[clip["media"]]
                path = m["path"]
                if path not in readers:
                    readers[path] = FrameReader(path)
                r = readers[path]
                for frame in r.iter_frames(clip["start"], clip["end"]):
                    if self.cancelled:
                        break
                    # 倍速：按整数间隔抽稀帧（简单可靠）
                    if speed > 1.0 and done % max(1, int(round(speed))) != 0:
                        done += 1
                        continue
                    frame.pts = out_frames   # 输出序号 pts（与源 pts 无关）
                    frame.time_base = Fraction(1, int(fps))
                    for pkt in vs.encode(frame.reformat(width=w, height=h)):
                        out.mux(pkt)
                    out_frames += 1
                    done += 1
                    # 按帧精确喂音频（目标采样数由帧号换算，无累积误差）
                    if astream is not None:
                        target = int(round(done * audio_step))
                        need = target - audio_pos
                        if need > 0:
                            piece = audio[audio_pos:audio_pos + need]
                            if piece.size < need:
                                piece = np.pad(piece, (0, need - piece.size))
                            pcm = (np.clip(piece, -1.0, 1.0) * 32767).astype(np.int16)
                            af = av.AudioFrame.from_ndarray(pcm.reshape(1, -1),
                                                            format="s16", layout="mono")
                            af.sample_rate = AUDIO_RATE
                            af.pts = audio_pos
                            af.time_base = Fraction(1, AUDIO_RATE)
                            for aframe in astream.encode(af):
                                out.mux(aframe)
                            audio_pos += need
                    if progress and (done % 10 == 0 or done == total_frames):
                        elapsed = _t.time() - t0
                        eta = (elapsed / done * (total_frames - done)) if done else 0
                        progress(done, total_frames, eta)
            if self.cancelled:
                raise VideoError("导出已取消")
            # 视频冲刷
            for pkt in vs.encode():
                out.mux(pkt)
            # 音频剩余部分冲刷
            if astream is not None:
                while audio_pos < audio.size:
                    piece = audio[audio_pos:audio_pos + 1024]
                    pcm = (np.clip(piece, -1.0, 1.0) * 32767).astype(np.int16)
                    af = av.AudioFrame.from_ndarray(pcm.reshape(1, -1),
                                                    format="s16", layout="mono")
                    af.sample_rate = AUDIO_RATE
                    af.pts = audio_pos
                    af.time_base = Fraction(1, AUDIO_RATE)
                    for aframe in astream.encode(af):
                        out.mux(aframe)
                    audio_pos += 1024
                for aframe in astream.encode(None):
                    out.mux(aframe)
            out.close()

            if self.cancelled:
                if os.path.exists(tmp):
                    os.remove(tmp)
                raise VideoError("导出已取消")
            os.replace(tmp, self.out_path)
            if progress:
                progress(total_frames, total_frames, 0)
        finally:
            for r in readers.values():
                r.close()
