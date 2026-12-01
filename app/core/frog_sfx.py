# -*- coding: utf-8 -*-
"""青蛙跳格音效：程序化生成 WAV（零素材），QSoundEffect 多通道并发播放。

原作（Web 版）用 WebAudio 实时合成；桌面端等价实现为启动时一次性生成
全部音效文件（data_dir/cache/frog_sfx/），页面加载时建好播放器。
音色对齐原作：蛙鸣（锯齿低鸣）、完美（连击音阶，音高随连击上升）、
落地噗、落水（噪声爆发+下滑）、渡塘里程碑（上行琶音）、雷声（低频隆隆）、
结算（下行）、吃虫（短促呱）。
"""
import math
import os
import struct
import wave

from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QSoundEffect

from app.core.config import data_dir

_RATE = 22050
_DIR = os.path.join(data_dir(), "cache", "frog_sfx")


def _wav_bytes(samples: list[float]) -> bytes:
    buf = bytearray()
    for v in samples:
        v = max(-1.0, min(1.0, v))
        buf += struct.pack("<h", int(v * 32767))
    return bytes(buf)


def _tone(freq, dur, *, vol=0.25, slide=None, attack=0.015, type_="sine",
          delay=0.0, tail=0.05):
    n = int(_RATE * (dur + delay + tail))
    out = [0.0] * n
    d0 = int(_RATE * delay)
    for i in range(d0, n):
        t = (i - d0) / _RATE
        if t > dur:
            break
        f = freq if slide is None else freq + (slide - freq) * (t / dur)
        env = 1.0
        if t < attack:
            env = t / max(attack, 1e-4)
        else:
            env = max(0.0, 1.0 - (t - attack) / max(dur - attack, 1e-4))
        if type_ == "sine":
            v = math.sin(2 * math.pi * f * t)
        elif type_ == "tri":
            v = 2 * abs(2 * (f * t % 1) - 1) - 1
        else:  # sawtooth
            v = 2 * (f * t % 1) - 1
        out[i] = vol * env * v
    return out


def _mix(*layers):
    n = max(len(x) for x in layers)
    out = [0.0] * n
    for lay in layers:
        for i, v in enumerate(lay):
            out[i] += v
    return out


def _noise(dur, *, vol=0.3, freq=800, freq_slide=None, decay=6.0):
    import random
    rnd = random.Random(7)
    n = int(_RATE * dur)
    out = [0.0] * n
    f = freq
    prev = 0.0
    for i in range(n):
        t = i / _RATE
        if freq_slide:
            f = freq + (freq_slide - freq) * (t / dur)
        # 简易低通白噪声
        w = rnd.uniform(-1, 1)
        prev = prev * 0.72 + w * 0.28
        env = math.exp(-decay * t)
        out[i] = vol * env * prev * 2.2
    return out


def _croak_bytes(pitch):
    return _wav_bytes(_mix(
        _tone(150 * pitch, 0.09, type_="sawtooth", vol=0.16, slide=95 * pitch),
        _tone(140 * pitch, 0.12, type_="sawtooth", vol=0.13, slide=85 * pitch,
              delay=0.12)))


def _perfect_bytes(combo):
    # 连击音阶：音高随连击数沿五声音阶上行
    scale = [523, 587, 659, 784, 880, 1046, 1174, 1318, 1568, 1760]
    f = scale[min(combo - 1, len(scale) - 1)]
    return _wav_bytes(_mix(
        _tone(f, 0.12, vol=0.22, type_="tri"),
        _tone(f * 1.5, 0.14, vol=0.12, type_="sine", delay=0.06)))


def _land_bytes():
    return _wav_bytes(_mix(_tone(180, 0.08, vol=0.18, slide=90),
                           _noise(0.1, vol=0.1, freq=600, decay=18)))


def _splash_bytes():
    return _wav_bytes(_mix(
        _noise(0.5, vol=0.42, freq=1400, freq_slide=300, decay=5.0),
        _tone(220, 0.25, vol=0.08, slide=70, delay=0.05)))


def _milestone_bytes():
    layers = []
    for i, f in enumerate((523, 659, 784, 1046)):
        layers.append(_tone(f, 0.16, vol=0.16, type_="tri", delay=i * 0.09))
    return _wav_bytes(_mix(*layers))


def _gameover_bytes():
    return _wav_bytes(_mix(
        _tone(392, 0.22, vol=0.16, type_="tri"),
        _tone(330, 0.24, vol=0.15, type_="tri", delay=0.18),
        _tone(262, 0.34, vol=0.14, type_="tri", delay=0.36),
        _tone(180, 0.3, vol=0.14, slide=70, delay=0.72)))


def _thunder_bytes():
    return _wav_bytes(_mix(_noise(1.3, vol=0.5, freq=220, freq_slide=90, decay=2.4),
                           _noise(0.25, vol=0.3, freq=600, decay=8.0)))


def _gulp_bytes():
    return _wav_bytes(_tone(320, 0.1, vol=0.2, slide=520, type_="sine"))


def _sad_bytes():
    return _wav_bytes(_mix(
        _tone(180, 0.28, type_="sawtooth", vol=0.14, slide=70),
        _tone(120, 0.4, type_="sawtooth", vol=0.1, slide=55, delay=0.22)))


# 音效清单：名字 → 生成函数
_BUILDERS = {
    "croak0": lambda: _croak_bytes(0.85),
    "croak1": lambda: _croak_bytes(1.0),
    "croak2": lambda: _croak_bytes(1.15),
    "perfect0": lambda: _perfect_bytes(1),
    "perfect1": lambda: _perfect_bytes(2),
    "perfect2": lambda: _perfect_bytes(3),
    "perfect3": lambda: _perfect_bytes(4),
    "perfect4": lambda: _perfect_bytes(5),
    "perfect5": lambda: _perfect_bytes(6),
    "perfect6": lambda: _perfect_bytes(8),
    "perfect7": lambda: _perfect_bytes(10),
    "land": _land_bytes,
    "splash": _splash_bytes,
    "milestone": _milestone_bytes,
    "gameover": _gameover_bytes,
    "thunder": _thunder_bytes,
    "gulp": _gulp_bytes,
    "sad": _sad_bytes,
}


def ensure_files() -> str:
    """启动时生成全部音效文件（已存在则跳过），返回目录"""
    os.makedirs(_DIR, exist_ok=True)
    for name, builder in _BUILDERS.items():
        path = os.path.join(_DIR, name + ".wav")
        if not os.path.exists(path):
            data = builder()
            with wave.open(path, "wb") as w:
                w.setnchannels(1)
                w.setsampwidth(2)
                w.setframerate(_RATE)
                w.writeframes(data)
    return _DIR


class FrogSfx:
    """音效播放器集合：页面持有一个实例，muted 状态可切换"""

    def __init__(self):
        ensure_files()
        self.players = {}
        for name in _BUILDERS:
            eff = QSoundEffect()
            eff.setSource(QUrl.fromLocalFile(os.path.join(_DIR, name + ".wav")))
            eff.setVolume(0.55)
            self.players[name] = eff
        self.muted = False

    def set_muted(self, m):
        self.muted = m

    def play(self, name, pitch_combo=None):
        if self.muted:
            return
        if name == "croak":
            name = f"croak{pitch_combo or 1}"
        elif name == "perfect":
            name = f"perfect{min(7, max(0, (pitch_combo or 1) - 1))}"
        eff = self.players.get(name)
        if eff is None:
            return
        try:
            eff.stop()
            eff.play()
        except Exception:
            pass
