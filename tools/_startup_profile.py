# -*- coding: utf-8 -*-
"""启动剖析：各页面模块 import 耗时 + 主窗构造 + 预构建节奏"""
import os
import sys
import time

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath(os.path.join(root, "tools", "_tmp_appdata"))
sys.path.insert(0, root)

t0 = time.perf_counter()
from PySide6.QtWidgets import QApplication

t_qt = (time.perf_counter() - t0) * 1000
app = QApplication([])

from app.ui.theme import ThemeManager

tm = ThemeManager.instance()
tm.mode = "light"
tm.apply(app)

# 逐模块 import 计时（register_pages 的 import 列表）
import importlib
import io
import re

src = open(os.path.join(root, "app", "ui", "pages", "__init__.py"),
           encoding="utf-8").read()
imports = re.findall(r"^\s+from app\.ui\.pages\.(\w+) import", src, re.M)
results = []
for mod in imports:
    t1 = time.perf_counter()
    importlib.import_module(f"app.ui.pages.{mod}")
    results.append((mod, (time.perf_counter() - t1) * 1000))
total_imp = sum(ms for _, ms in results)
results.sort(key=lambda r: -r[1])
print(f"Qt/PySide import: {t_qt:.0f}ms")
print(f"页面模块 import 总计: {total_imp:.0f}ms，最重的 10 个：")
for mod, ms in results[:10]:
    print(f"  {mod:14s} {ms:6.0f}ms")

T2 = time.perf_counter()
from app.ui.main_window import MainWindow

t_mw_import = (time.perf_counter() - T2) * 1000
w = MainWindow()
t_mw_ctor = (time.perf_counter() - T2) * 1000
w.show(); w.resize(1360, 860)
deadline = time.time() + 22
while time.time() < deadline and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.02)
t_ready = (time.perf_counter() - T2) * 1000
# 预构建全部页面
from PySide6.QtCore import QTimer
while any(w._page_widgets.get(p["id"]) is None for p in w._pages):
    app.processEvents(); time.sleep(0.02)
t_all = (time.perf_counter() - T2) * 1000
print(f"main_window import: {t_mw_import:.0f}ms | 构造 {t_mw_ctor:.0f}ms")
print(f"就绪(欢迎页可点) {t_ready:.0f}ms | 55 页全部构建完成 {t_all:.0f}ms")
