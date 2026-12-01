# -*- coding: utf-8 -*-
"""转盘完整验证：标签位置数学 + 指针落点 + 结果一致性（5 选项全部）"""
import os, sys, time, math
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QApplication
app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "light"; tm.apply(app)
from app.ui.pages.wheel import WheelPage, PALETTE
w = WheelPage()
w.resize(760, 760); w.show()
for _ in range(8):
    app.processEvents()
w.options = ["甲", "乙", "丙", "丁", "戊"]
seg = 72.0
fails = []
for idx, name in enumerate(["甲", "乙", "丙", "丁", "戊"]):
    mid_cw = (idx + 0.5) * seg - w.angle - 90
    label_phi = (mid_cw + 90) % 360
    lo = (idx * seg - w.angle) % 360
    hi = ((idx + 1) * seg - w.angle) % 360
    in_own = (label_phi - lo) % 360 <= (hi - lo) % 360
    w.angle = 0.0
    w._spinning = True
    w._winner = name
    w._winner_idx = idx
    w.result_label.setText("……")
    w._spin_wheel()
    d = time.time() + 3
    while w._spinning and time.time() < d:
        app.processEvents(); time.sleep(0.005)
    for _ in range(6):
        app.processEvents()
    img = w.canvas.grab().toImage()
    cx = img.width() / 2
    cy = img.height() / 2 + 4
    R = min(img.width(), img.height()) / 2 - 30
    qc = QColor(PALETTE[idx % len(PALETTE)])
    found = False
    for dx in (-28, 28):
        for rf in (0.55, 0.75):
            c = img.pixelColor(int(cx + dx), int(cy - R * rf))
            if (abs(c.red() - qc.red()) < 30 and abs(c.green() - qc.green()) < 30
                    and abs(c.blue() - qc.blue()) < 30):
                found = True
    res = w.result_label.text()
    ok = in_own and found and res == name
    print(f"  winner {name}(idx{idx}): 标签在自身扇区 {in_own} | 指针旁 winner 色 {found} | 结果 {res} -> {'OK' if ok else 'NG'}")
    ok or fails.append(name)
print("RESULT:", "PASS" if not fails else f"FAIL {fails}")
