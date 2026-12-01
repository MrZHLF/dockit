# -*- coding: utf-8 -*-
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
w.options = ["甲", "乙", "丙", "丁", "戊"]
seg = 72.0
for idx, name in ((1, "乙"), (2, "丙"), (4, "戊")):
    w.angle = 0.0
    w._spinning = True
    w._winner = name
    w._winner_idx = idx
    w._spin_wheel()
    d = time.time() + 3
    while w._spinning and time.time() < d:
        app.processEvents(); time.sleep(0.005)
    F = w.angle
    fm = F % 360
    mid_cw = (idx + 0.5) * seg - w.angle - 90
    label_phi = (mid_cw + 90) % 360
    lower = (idx * seg - w.angle) % 360
    upper = ((idx + 1) * seg - w.angle) % 360
    print(f"idx={idx}: F%360={fm:.1f} | label_phi={label_phi:.1f} | span=[{lower:.1f},{upper:.1f}] "
          f"| in_own={lower <= label_phi <= upper}")
