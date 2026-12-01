# -*- coding: utf-8 -*-
"""导航慢归因：Config 落盘 / 预构建争抢 / 绘制 分别计时"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "light"; tm.apply(app)
from app.ui.main_window import MainWindow
w = MainWindow(); w.show(); w.resize(1360, 860)
d = time.time() + 15
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.01)
# 构造几个代表页面
for pid in ("w2p", "ocr", "doodle", "poetry", "codefmt"):
    w.navigate(pid)
app.processEvents()

# 1) 停掉预构建，消除争抢
if hasattr(w, "_prebuild_timer"):
    w._prebuild_timer.stop()
print("预构建已停")

# 2) Config 写入成本
from app.core.config import Config
t0 = time.perf_counter()
for _ in range(10):
    Config.add_recent("w2p")
t1 = time.perf_counter()
for _ in range(10):
    Config.bump_tool("w2p")
t2 = time.perf_counter()
for _ in range(10):
    Config.bump("stat/nav_used")
t3 = time.perf_counter()
print(f"Config: add_recent x10 {(t1-t0)*1000:.0f}ms | bump_tool x10 {(t2-t1)*1000:.0f}ms | bump x10 {(t3-t2)*1000:.0f}ms")

# 3) 停用统计写入后的纯导航耗时
import app.ui.main_window as _mw
orig_bump_tool = Config.bump_tool
orig_add_recent = Config.add_recent
orig_bump = Config.bump
Config.bump_tool = lambda *a: None
Config.add_recent = lambda *a: None
Config.bump = lambda *a: None
t0 = time.perf_counter()
for _ in range(3):
    for p in w._pages:
        w.navigate(p["id"])
    app.processEvents()
avg_no_stat = (time.perf_counter() - t0) * 1000 / (len(w._pages) * 3)
print(f"纯导航(无统计写入) 平均 {avg_no_stat:.1f} ms/次")
Config.bump_tool = orig_bump_tool
Config.add_recent = orig_add_recent
Config.bump = orig_bump

# 4) 恢复统计后再测（对照）
t0 = time.perf_counter()
for _ in range(3):
    for p in w._pages:
        w.navigate(p["id"])
    app.processEvents()
avg_with = (time.perf_counter() - t0) * 1000 / (len(w._pages) * 3)
print(f"带统计写入 平均 {avg_with:.1f} ms/次")

# 5) 纯 setCurrentWidget 成本
t0 = time.perf_counter()
for _ in range(3):
    for p in w._pages:
        w.stack.setCurrentWidget(w._page_widgets[p["id"]])
app.processEvents()
print(f"纯 stack 切换 平均 {(time.perf_counter()-t0)*1000/(len(w._pages)*3):.1f} ms/次")
