# -*- coding: utf-8 -*-
"""性能体检：启动分阶段计时 / 内存基线 / 导航耗时 / 泄漏检查"""
import os, sys, time, json
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import psutil

T0 = time.perf_counter()
from PySide6.QtWidgets import QApplication
t_import_qt = time.perf_counter() - T0

T1 = time.perf_counter()
app = QApplication([])
t_qapp = time.perf_counter() - T1

from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "light"; tm.apply(app)

T2 = time.perf_counter()
from app.ui.main_window import MainWindow
w = MainWindow()
t_mw_ctor = time.perf_counter() - T2

w.show(); w.resize(1360, 860)
T3 = time.perf_counter()
d = time.time() + 15
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.01)
t_late_done = time.perf_counter() - T3
t_show_total = time.perf_counter() - T0

proc = psutil.Process()
def mem_mb():
    return proc.memory_info().rss / 1e6

m_baseline = mem_mb()

# 导航全部页面（首次构造）
times = []
for p in w._pages:
    pid = p["id"]
    t0 = time.perf_counter()
    w.navigate(pid)
    ms = (time.perf_counter() - t0) * 1000
    times.append((pid, ms))
slow = [(p, m) for p, m in times if m > 120]
print(f"[启动] import-qt {t_import_qt*1000:.0f}ms | qapp {t_qapp*1000:.0f}ms | "
      f"主窗构造 {t_mw_ctor*1000:.0f}ms | late_init(含预构建启动) {t_late_done*1000:.0f}ms")
print(f"[启动] 总耗时(到全部就绪) {t_show_total*1000:.0f}ms")
print(f"[内存] 基线 {m_baseline:.0f} MB")
print(f"[导航] 首次构造平均 {sum(m for _,m in times)/len(times):.1f}ms | 超120ms: {[(p,round(m)) for p,m in slow]}")

# 已构造页面重复导航 × 3 轮
for round_i in range(3):
    for p in w._pages:
        w.navigate(p["id"])
    app.processEvents()
m_after_nav = mem_mb()
print(f"[内存] 3 轮全页导航后 {m_after_nav:.0f} MB (Δ{(m_after_nav-m_baseline):+.0f} MB)")

# 再次计时重复导航
t0 = time.perf_counter()
for _ in range(2):
    for p in w._pages:
        w.navigate(p["id"])
avg_repeat = (time.perf_counter() - t0) * 1000 / (len(w._pages) * 2)
print(f"[导航] 重复导航平均 {avg_repeat:.1f} ms/次")

# 大内存对象排查：QImage 数量级 / 涂鸦画布缓冲
from PySide6.QtGui import QImage
big_imgs = 0
for pid, pg in w._page_widgets.items():
    for img in pg.findChildren(QImage):
        pass
print("[体检] 完成")
