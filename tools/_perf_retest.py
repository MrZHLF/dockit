# -*- coding: utf-8 -*-
"""v1.55 性能复测：启动/内存/导航/涂鸦专项"""
import os, sys, time
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath(os.path.join(root, "tools", "_tmp_appdata"))
sys.path.insert(0, root)
import psutil
proc = psutil.Process()
def mem():
    return proc.memory_info().rss / 1e6

T0 = time.perf_counter()
from PySide6.QtWidgets import QApplication
app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "light"; tm.apply(app)
T1 = time.perf_counter()
from app.ui.main_window import MainWindow
w = MainWindow(); w.show(); w.resize(1360, 860)
d = time.time() + 15
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.01)
t_ready = time.perf_counter() - T0
m0 = mem()
print(f"[启动] 主题+导入 {(T1-T0)*1000:.0f}ms | 主窗+预构建启动 {t_ready*1000:.0f}ms | 内存 {m0:.0f}MB")

# 预构建进行中的导航延迟（用户体验关键）
pg_times = []
for pid in ("w2p", "ocr", "doodle", "wordtest"):
    t0 = time.perf_counter()
    w.navigate(pid)
    pg_times.append((pid, (time.perf_counter()-t0)*1000))
    for _ in range(10): app.processEvents()
print(f"[预构建期导航] {[(p, round(m)) for p, m in pg_times]}")

# 涂鸦页专项：构建时间 + 缩略图渲染时间
t0 = time.perf_counter()
w.navigate("doodle")
for _ in range(15): app.processEvents()
t_doodle = (time.perf_counter()-t0)*1000
pg = w._page_widgets["doodle"]
m1 = mem()
print(f"[涂鸦] 页面导航+缩略图总耗时 {t_doodle:.0f}ms | gallery 条目 {pg.gallery.count()} | 内存 {m1:.0f}MB")

# 缩略图单独计时（清空重灌）
t0 = time.perf_counter()
pg._fill_gallery("全部分类")
for _ in range(20): app.processEvents()
t_gal = (time.perf_counter()-t0)*1000
print(f"[涂鸦] _fill_gallery(100 缩略图) {t_gal:.0f} ms")

# 分类切换耗时
t0 = time.perf_counter()
pg.cat_combo.setCurrentIndex(1)
for _ in range(15): app.processEvents()
print(f"[涂鸦] 分类切换 {((time.perf_counter()-t0)*1000):.0f} ms")
pg.cat_combo.setCurrentIndex(0)
for _ in range(10): app.processEvents()

# 内存泄漏检查：3 轮全页导航
for r in range(3):
    for p in w._pages:
        w.navigate(p["id"])
    app.processEvents()
m2 = mem()
print(f"[泄漏] 3 轮导航后内存 {m2:.0f} MB (Δ{(m2-m1):+.0f} MB)")

# 重复导航平均
t0 = time.perf_counter()
for _ in range(2):
    for p in w._pages:
        w.navigate(p["id"])
avg = (time.perf_counter()-t0)*1000/(len(w._pages)*2)
print(f"[导航] 重复导航平均 {avg:.1f} ms/次")

# 大文件转换复测（Word→PDF 60 页）
from docx import Document as Docx
doc = Docx()
for i in range(60):
    doc.add_heading(f"第 {i+1} 章", level=1)
    for _ in range(6):
        doc.add_paragraph("性能复测段落文本。" * 8)
big = os.path.join(root, "tools", "_perf_out", "retest.docx")
doc.save(big)
from app.core.converters import word_to_pdf
t0 = time.perf_counter()
r = word_to_pdf(big, os.path.join(root, "tools", "_perf_out"))
print(f"[转换] Word→PDF 60页 {(time.perf_counter()-t0)*1000:.0f} ms -> {os.path.basename(r) if isinstance(r, str) else r}")
print(f"[结束] 内存 {mem():.0f} MB")
