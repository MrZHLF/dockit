# -*- coding: utf-8 -*-
"""深色启动全页截图：从启动即深色，避免运行时切换的残影干扰目检"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication

app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance()
tm.mode = "light"
tm.apply(app)
from app.ui.main_window import MainWindow
w = MainWindow(); w.show(); w.resize(1360, 860)
w.move(0, 0)
d = time.time() + 20
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.02)
for _ in range(80):
    app.processEvents(); time.sleep(0.02)

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_light_shots")
os.makedirs(OUT, exist_ok=True)

pages = [p for p in w._pages if p["id"] != "welcome"]
for p in pages:
    pid = p["id"]
    w.navigate(pid)
    end = time.time() + 0.22
    while time.time() < end:
        app.processEvents(); time.sleep(0.005)
    pg = w._page_widgets.get(pid)
    if pg is None:
        continue
    w.grab().save(os.path.join(OUT, f"{pid}.png"))   # 整窗抓图：pg.grab 对透明背景/继承色渲染不可靠

print(f"深色截图 {len(os.listdir(OUT))} 张 → {OUT}")
