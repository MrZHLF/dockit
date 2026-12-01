# -*- coding: utf-8 -*-
"""涂鸦音效：程序生成 WAV（无外部素材），winsound 异步播放（Windows 零依赖）。

音效开关持久化在 Config("doodle/sound")，默认开。
"""
import io
import math
import struct
import wave

from app.core.config import Config

_RATE = 22050


def _wav_bytes(samples: list[float]) -> bytes:
    """把 [-1, 1] 浮点采样打包为 16-bit 单声道 WAV 字节"""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(_RATE)
        frames = bytearray()
        for v in samples:
            v = max(-1.0, min(1.0, v))
            frames += struct.pack("<h", int(v * 32767))
        w.writeframes(bytes(frames))
    return buf.getvalue()


def _sweep(f0: int, f1: int, dur: float, vol: float = 0.5,
           decay: float = 3.0) -> list[float]:
    """频率滑移 + 指数衰减的正弦音（ bubbly pop 感）"""
    n = int(_RATE * dur)
    out = []
    for i in range(n):
        t = i / _RATE
        freq = f0 + (f1 - f0) * (i / n)
        env = math.exp(-decay * t)
        out.append(vol * env * math.sin(2 * math.pi * freq * t))
    return out


def _thock(dur: float = 0.12, vol: float = 0.55) -> list[float]:
    """低频短敲（贴纸盖印感）"""
    n = int(_RATE * dur)
    out = []
    for i in range(n):
        t = i / _RATE
        env = math.exp(-22 * t)
        out.append(vol * env * math.sin(2 * math.pi * 210 * t) * 0.9
                   + vol * env * 0.25 * math.sin(2 * math.pi * 420 * t))
    return out


def _chime(dur: float = 0.32, vol: float = 0.45) -> list[float]:
    """上行双音（保存成功感）"""
    n = int(_RATE * dur)
    out = []
    for i in range(n):
        t = i / _RATE
        f = 660 if t < dur / 2 else 880
        env = math.exp(-6 * (t % (dur / 2)))
        out.append(vol * env * math.sin(2 * math.pi * f * t))
    return out


_CACHE: dict[str, bytes] = {}


def _bytes_for(kind: str) -> bytes:
    if kind not in _CACHE:
        if kind == "fill":
            _CACHE[kind] = _wav_bytes(_sweep(880, 320, 0.20, 0.5, 7.0))
        elif kind == "stamp":
            _CACHE[kind] = _wav_bytes(_thock())
        elif kind == "save":
            _CACHE[kind] = _wav_bytes(_chime())
        else:
            _CACHE[kind] = _wav_bytes(_sweep(660, 440, 0.14, 0.4, 8.0))
    return _CACHE[kind]


def play(kind: str):
    """异步播放音效；开关关闭或非 Windows 时静默跳过"""
    try:
        import winsound
    except ImportError:
        return
    if not Config.get_bool("doodle/sound", True):
        return
    try:
        winsound.PlaySound(_bytes_for(kind),
                           winsound.SND_MEMORY | winsound.SND_ASYNC)
    except Exception:
        pass
