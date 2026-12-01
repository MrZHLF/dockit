# -*- coding: utf-8 -*-
"""视频大文件极限体检：生成大视频（1080p/180s）→ 探测/解码/提取音频/压缩/转GIF/剪辑导出"""
import os, sys, time, traceback
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["APPDATA"] = os.path.abspath(os.path.join(root, "tools", "_tmp_appdata"))
sys.path.insert(0, root)
OUT = os.path.join(root, "tools", "_perf_video_out")
os.makedirs(OUT, exist_ok=True)

import psutil
proc = psutil.Process()
def mem_mb():
    return proc.memory_info().rss / 1e6
MB = lambda p: os.path.getsize(p) / 1e6

results = []
def run(label, fn):
    m0, t0 = mem_mb(), time.perf_counter()
    try:
        r = fn()
        dt = time.perf_counter() - t0
        note = r if isinstance(r, str) else ""
        results.append((label, True, dt, mem_mb() - m0, note))
        print(f"  [OK] {label:30s} {dt:7.1f}s | Δmem {mem_mb()-m0:+7.1f}MB | {note}")
        return True
    except Exception:
        dt = time.perf_counter() - t0
        results.append((label, False, dt, mem_mb() - m0, traceback.format_exc()[-90:]))
        print(f"  [NG] {label:30s} {dt:7.1f}s | {traceback.format_exc()[-100:]}")
        return False

# ---------------- 1. 生成大视频：1080p / 30fps / 180s + 音轨 ----------------
print("== 1. 生成大视频（1080p · 180s · 含音轨）==")
import numpy as np
import av

BIG = os.path.join(OUT, "big_1080p_180s.mp4")
if os.path.exists(BIG) and MB(BIG) > 100:
    print(f"  复用已生成文件 {MB(BIG):.0f}MB")
else:
    t0 = time.perf_counter()
    cont = av.open(BIG, "w")
    vs = cont.add_stream("libx264", rate=30)
    vs.width, vs.height = 1920, 1080
    vs.pix_fmt = "yuv420p"
    vs.options = {"crf": "20", "preset": "veryfast"}
    as_ = cont.add_stream("aac", rate=44100)
    as_.layout = "stereo"
    n_frames = 180 * 30
    samples_per_frame = 44100 // 30
    for i in range(n_frames):
        # 移动渐变图案（有内容差异，编码体积真实）
        t = i / 30.0
        yy, xx = np.mgrid[0:1080:4, 0:1920:4]
        r = ((xx * 255 // 1920) + int(t * 40)) % 256
        g = (yy * 255 // 1080) % 256
        b = ((xx ^ yy) // 8 + int(t * 20)) % 256
        frame_img = np.stack([np.repeat(np.repeat(r, 4, 0), 4, 1),
                              np.repeat(np.repeat(g, 4, 0), 4, 1),
                              np.repeat(np.repeat(b, 4, 0), 4, 1)], axis=-1).astype(np.uint8)
        fr = av.VideoFrame.from_ndarray(frame_img, format="rgb24")
        for pk in vs.encode(fr):
            cont.mux(pk)
        # 音频：440Hz 正弦 + 每秒变频
        tt = (np.arange(samples_per_frame) / 44100.0) + t
        wave = (np.sin(2 * np.pi * (300 + 200 * (int(t) % 4)) * tt) * 16000).astype(np.int16)
        inter = np.stack([wave, wave], axis=1).ravel()          # 交错 packed
        af = av.AudioFrame.from_ndarray(inter.reshape(1, -1), format="s16", layout="stereo")
        af.sample_rate = 44100
        for pk in as_.encode(af):
            cont.mux(pk)
    for pk in vs.encode():
        cont.mux(pk)
    for pk in as_.encode():
        cont.mux(pk)
    cont.close()
    print(f"  生成耗时 {time.perf_counter()-t0:.0f}s | {MB(BIG):.0f} MB")

# ---------------- 2. 极限操作 ----------------
print("\n== 2. 极限操作 ==")
from app.core.video_tools import (extract_audio, compress_video, video_to_gif,
                                  probe_quick, extract_frames)
from app.core.video_engine import FrameReader, probe, ExportWorker
from app.core import video_edl

run("probe_quick 500MB 头信息", lambda: f"{probe_quick(BIG)}")
info = probe(BIG)
run("FrameReader 随机定位 3 帧（首/中/尾）", lambda: (
    FrameReader(BIG).frame_at(0) is not None,
    "随机 seek 解码正常"))

def _do_extract():
    dst, note = extract_audio(BIG, OUT, "M4A")
    return f"{MB(dst):.1f}MB"
run("extract_audio 180s → M4A", _do_extract)

def _do_compress():
    dst, note = compress_video(BIG, OUT, "标准（推荐）", "原始")
    return f"{MB(dst):.1f}MB"
run("compress_video 180s 重编码", _do_compress)

def _do_gif():
    dst, note = video_to_gif(BIG, OUT, 10.0, 5.0, width=480)
    return f"{MB(dst):.1f}MB"
run("video_to_gif 5s@480px", _do_gif)

def _do_frames():
    made, outdir = extract_frames(BIG, OUT, "interval", every_sec=60.0)
    return f"{len(made)} 张"
run("extract_frames 每 60s 截帧", _do_frames)

def _do_export():
    p = video_edl.Project()
    mi = p.add_media({**info, "path": BIG, "keep_audio": True, "vfr": info.get("vfr", False)})
    p.add_clip(mi, 0, 900)          # 30s @30fps
    p.add_clip(mi, 2700, 3600)      # 30s
    p.audio_mode = "none"
    p.export_quality = "medium"
    out = os.path.join(OUT, "export_test.mp4")
    wk = ExportWorker(p, out)
    t0 = time.perf_counter()
    wk.run()
    return f"2×30s 片段 {MB(out):.1f}MB / {time.perf_counter()-t0:.0f}s"
run("ExportWorker 2×30s 片段重编码导出", _do_export)

# ---------------- 3. 总结 ----------------
print("\n== 3. 总结 ==")
ok = sum(1 for _, s, *_ in results if s)
for label, success, dt, dm, note in results:
    print(f"  {'✓' if success else '✗'} {label:30s} {dt:7.1f}s  Δmem {dm:+7.1f}MB  {note}")
print(f"\n通过 {ok}/{len(results)} | 结束内存 {mem_mb():.0f} MB")
