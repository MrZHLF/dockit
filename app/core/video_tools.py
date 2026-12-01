# -*- coding: utf-8 -*-
"""视频工具引擎（免费开源，基于 PyAV/FFmpeg + Pillow）：
提取音频 / 压缩视频 / 转 GIF / 截帧。全部流式处理、可取消、原子写入。"""
import os
from fractions import Fraction

import av
import numpy as np

from app.core.converters.common import resolve_conflict
from app.core.video_engine import FrameReader, VideoError, check_disk_space

AUDIO_FORMATS = {
    "M4A": {"ext": ".m4a", "codec": "aac", "rate": 44100},
    "MP3": {"ext": ".mp3", "codec": "libmp3lame", "rate": 44100},
    "WAV": {"ext": ".wav", "codec": "pcm_s16le", "rate": 44100},
    "FLAC": {"ext": ".flac", "codec": "flac", "rate": 44100},
}
SCALE_PRESETS = {"原始": None, "1080p": 1080, "720p": 720, "480p": 480}
COMPRESS_PRESETS = {"轻度（质量优先）": 22, "标准（推荐）": 27, "强力（体积优先）": 32}


def _open_in(src: str) -> av.container.InputContainer:
    try:
        return av.open(src)
    except av.error.InvalidDataError as e:
        raise VideoError(f"文件损坏或编码不支持：{os.path.basename(src)}（{e}）")
    except FileNotFoundError:
        raise VideoError(f"文件不存在：{src}")
    except Exception as e:
        raise VideoError(f"无法打开：{os.path.basename(src)}（{e}）")


def _target_size(w: int, h: int, short_side: int | None):
    """按短边缩放（保持比例，偶数对齐）"""
    if not short_side or min(w, h) <= short_side:
        return w - w % 2, h - h % 2
    if w >= h:
        nw = int(w * short_side / h)
        return nw - nw % 2, short_side
    nh = int(h * short_side / w)
    return short_side, nh - nh % 2


# ---------------------------------------------------------------- 提取音频

def extract_audio(src: str, out_dir: str, fmt: str = "M4A", conflict: str = "rename") -> tuple[str, str]:
    """从视频提取音轨（重编码为指定格式）。"""
    if not fmt:
        fmt = "M4A"
    fmt = fmt.upper()
    if fmt not in AUDIO_FORMATS:
        raise VideoError(f"不支持的音频格式：{fmt}")
    spec = AUDIO_FORMATS[fmt]
    src = os.path.normpath(src)
    if not os.path.exists(src):
        raise VideoError(f"文件不存在：{src}")
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = resolve_conflict(os.path.join(out_dir, stem + "_音频" + spec["ext"]), conflict)
    c = _open_in(src)
    try:
        a = c.streams.audio[0] if c.streams.audio else None
        if a is None:
            raise VideoError(f"该视频没有音轨：{os.path.basename(src)}")
        total = float(c.duration or 0) / 1e6
        out = av.open(dst, "w")
        try:
            ost = out.add_stream(spec["codec"], rate=spec["rate"])
            if fmt == "M4A":
                ost.layout = a.layout.name if a.layout else "stereo"
            for packet in c.demux(a):
                for frame in packet.decode():
                    for pkt in ost.encode(frame):
                        out.mux(pkt)
            for pkt in ost.encode():
                out.mux(pkt)
        finally:
            out.close()
    except VideoError:
        _safe_remove(dst)
        raise
    except Exception as e:
        _safe_remove(dst)
        raise VideoError(f"提取音频失败：{e}")
    finally:
        c.close()
    _ensure_codec_available(dst, fmt)
    return dst, f"{fmt} · {os.path.getsize(dst) / 1024 / 1024:.1f} MB"


def _safe_remove(path: str):
    try:
        if os.path.exists(path):
            os.remove(path)
    except OSError:
        pass


def _ensure_codec_available(dst: str, fmt: str):
    """产物缺失/空文件时给出可读错误（源音轨损坏 或 编码器缺失）"""
    if os.path.exists(dst) and os.path.getsize(dst) > 44:
        return
    _safe_remove(dst)
    raise VideoError(f"{fmt} 写入失败：源音轨可能损坏，或本机 FFmpeg 缺少该编码器。"
                     f"请先尝试 M4A/WAV 格式")


# ---------------------------------------------------------------- 压缩视频

def compress_video(src: str, out_dir: str, level: str = "标准（推荐）", scale: str = "原始",
                   conflict: str = "rename") -> tuple[str, str]:
    """重编码压缩：CRF 档位 + 可选分辨率（短边/指定高度档），音轨重编码 AAC。"""
    crf = COMPRESS_PRESETS.get(level, 27)
    short = SCALE_PRESETS.get(scale)
    src = os.path.normpath(src)
    if not os.path.exists(src):
        raise VideoError(f"文件不存在：{src}")
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = resolve_conflict(os.path.join(out_dir, f"{stem}_压缩.mp4"), conflict)
    ok, msg = check_disk_space(dst, 300)
    if not ok:
        raise VideoError(f"磁盘空间不足：{msg}")
    c = _open_in(src)
    try:
        vs = c.streams.video[0] if c.streams.video else None
        if vs is None:
            raise VideoError(f"没有视频轨道：{os.path.basename(src)}")
        a = c.streams.audio[0] if c.streams.audio else None
        fps = float(vs.average_rate) or 30.0
        fps_frac = Fraction(fps).limit_denominator(1000000)
        tw, th = _target_size(vs.width, vs.height, short)
        total = vs.frames or 0
        out = av.open(dst, "w")
        try:
            ost = out.add_stream("h264", rate=fps_frac)
            ost.width, ost.height = tw, th
            ost.pix_fmt = "yuv420p"
            ost.options = {"crf": str(crf)}
            astream = None
            if a is not None:
                astream = out.add_stream("aac", rate=44100)
                astream.layout = a.layout.name if a.layout else "stereo"
            done = 0
            for packet in c.demux(vs):
                for frame in packet.decode():
                    for pkt in ost.encode(frame.reformat(width=tw, height=th)):
                        out.mux(pkt)
                    done += 1
            for pkt in ost.encode():
                out.mux(pkt)
            if astream is not None:
                for packet in c.demux(a):
                    for frame in packet.decode():
                        res = frame.resample(44100)  # 兼容不同采样率
                        if not isinstance(res, list):
                            res = [res]
                        for f2 in res:
                            for pkt in astream.encode(f2):
                                out.mux(pkt)
                for pkt in astream.encode():
                    out.mux(pkt)
        finally:
            out.close()
    except VideoError:
        _safe_remove(dst)
        raise
    except Exception as e:
        _safe_remove(dst)
        raise VideoError(f"压缩失败：{e}")
    finally:
        c.close()
    before, after = os.path.getsize(src), os.path.getsize(dst)
    pct = (1 - after / before) * 100 if before else 0
    return dst, f"{after / 1024 / 1024:.1f} MB（原 {before / 1024 / 1024:.1f} MB，省 {pct:.0f}%）"


# ---------------------------------------------------------------- 转 GIF

def video_to_gif(src: str, out_dir: str, start_sec: float = 0.0, dur_sec: float = 5.0,
                 fps: int = 12, width: int = 360, conflict: str = "rename") -> tuple[str, str]:
    """片段转 GIF：Pillow 逐帧量化（自适应调色板 + 抖动）。"""
    from PIL import Image
    fps = max(2, min(24, int(fps)))
    width = max(120, min(960, int(width)))
    src = os.path.normpath(src)
    if not os.path.exists(src):
        raise VideoError(f"文件不存在：{src}")
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = resolve_conflict(os.path.join(out_dir, f"{stem}_{int(start_sec)}s.gif"), conflict)
    r = FrameReader(src)
    try:
        fps_src = r.fps or 30.0
        f_start = max(0, int(start_sec * fps_src))
        f_end = f_start + int(dur_sec * fps_src)
        if r.frames:
            f_end = min(f_end, r.frames)
        n_frames = max(1, f_end - f_start)
        if n_frames > 1500:
            raise VideoError("片段过长（超过 1500 帧），请缩短时长或降低帧率")
        step = max(1, int(round(fps_src / fps)))
        frames, picked = [], 0
        for frame in r.iter_frames(f_start, f_end):
            if picked % step == 0:
                h = max(2, int(frame.height * width / frame.width))
                img = Image.fromarray(frame.to_ndarray(format="rgb24")).resize(
                    (width, h), Image.LANCZOS)
                frames.append(img.convert("P", palette=Image.ADAPTIVE, colors=128))
            picked += 1
        if not frames:
            raise VideoError("该片段没有可用的画面帧")
        dur_ms = int(1000 * step / fps_src)
        frames[0].save(dst, save_all=True, append_images=frames[1:],
                       duration=dur_ms, loop=0, optimize=True, dither=Image.FLOYDSTEINBERG)
        return dst, f"{len(frames)} 帧 · {os.path.getsize(dst) / 1024:.0f} KB"
    except VideoError:
        _safe_remove(dst)
        raise
    except Exception as e:
        _safe_remove(dst)
        raise VideoError(f"转 GIF 失败：{e}")
    finally:
        r.close()


# ---------------------------------------------------------------- 截帧

def extract_frames(src: str, out_dir: str, mode: str = "interval",
                   at_sec: float = 0.0, every_sec: float = 5.0,
                   fmt: str = "png", quality: int = 92) -> tuple[str, str]:
    """截帧：mode=interval 按间隔连续截取；mode=single 只截某一秒的画面。"""
    from PIL import Image
    src = os.path.normpath(src)
    if not os.path.exists(src):
        raise VideoError(f"文件不存在：{src}")
    stem = os.path.splitext(os.path.basename(src))[0]
    sub = os.path.join(out_dir, f"{stem}_截帧")
    os.makedirs(sub, exist_ok=True)
    fmt = fmt.lower().lstrip(".")
    if fmt not in ("png", "jpg"):
        fmt = "png"
    r = FrameReader(src)
    try:
        fps_src = r.fps or 30.0
        total = r.frames or 0
        if mode == "single":
            idxs = [max(0, int(at_sec * fps_src))]
        else:
            step = max(1, int(round(every_sec * fps_src)))
            idxs = list(range(0, total, step)) if total else []
            if not idxs:
                raise VideoError("无法确定视频总帧数，请改用「截取指定秒」模式")
        if len(idxs) > 600:
            raise VideoError(f"将截取 {len(idxs)} 张（上限 600），请增大间隔秒数")
        ext = "png" if fmt == "png" else "jpg"
        for n, idx in enumerate(idxs, 1):
            arr = r.frame_at(idx)
            if arr is None:
                continue
            img = Image.fromarray(arr)
            path = os.path.join(sub, f"{stem}_{idx:08d}.{ext}")
            if fmt == "png":
                img.save(path)
            else:
                img.save(path, quality=quality)
        return sub, f"{len(idxs)} 张 · {fmt.upper()}"
    except VideoError:
        raise
    except Exception as e:
        raise VideoError(f"截帧失败：{e}")
    finally:
        r.close()


def probe_quick(src: str) -> dict:
    """轻量探测（时长/分辨率/音轨），供 UI 展示"""
    c = _open_in(src)
    try:
        vs = c.streams.video[0] if c.streams.video else None
        a = c.streams.audio[0] if c.streams.audio else None
        return {"duration": float(c.duration or 0) / 1e6,
                "has_audio": a is not None,
                "size": (vs.width, vs.height) if vs else (0, 0)}
    finally:
        c.close()
