# -*- coding: utf-8 -*-
"""抽签模式验证：高亮停格 == 结果"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "light"; tm.apply(app)
from app.ui.pages.wheel import WheelPage
w = WheelPage()
w.resize(760, 760); w.show()
for _ in range(8):
    app.processEvents()
w.options = ["面馆", "在家做饭", "火锅", "食堂", "轻食"]
w.mode_combo.setCurrentIndex(1)   # 抽签模式
fails = []
for trial in range(6):
    w.result_label.setText("……")
    w._spinning = True
    w.spin_btn.setEnabled(False)
    import random
    w._winner = random.choice(w.options)
    w._winner_idx = w.options.index(w._winner)
    w._draw_lottery()
    last_flashed = None
    d = time.time() + 5
    while w._spinning and time.time() < d:
        app.processEvents(); time.sleep(0.005)
        last_flashed = w.result_label.text()
    for _ in range(4):
        app.processEvents()
    res = w.result_label.text()
    ok = (res == w._winner) and (last_flashed == res)
    print(f"  trial {trial}: winner={w._winner} 高亮最后={last_flashed} 结果={res} -> {'OK' if ok else 'NG'}")
    ok or fails.append(trial)
print("RESULT:", "PASS" if not fails else f"FAIL {fails}")
