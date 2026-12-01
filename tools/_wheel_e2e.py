# -*- coding: utf-8 -*-
"""大转盘端到端：每个 winner 实际 spin 一轮，验证指针旁颜色与文字"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor
from PySide6.QtCore import QPointF
app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "light"; tm.apply(app)
from app.ui.pages.wheel import WheelPage, PALETTE
w = WheelPage()
w.resize(760, 760); w.show()
for _ in range(8): app.processEvents()
w.options = ["甲", "乙", "丙", "丁", "戊"]
fails = []
for idx, name in enumerate(["甲", "乙", "丙", "丁", "戊"]):
    w.angle = 0.0
    w._spinning = True
    w._winner = name
    w._winner_idx = idx
    w.result_label.setText("……")
    w._spin_wheel()
    d = time.time() + 3
    while w._spinning and time.time() < d:
        app.processEvents(); time.sleep(0.005)
    for _ in range(6): app.processEvents()
    # 结果
    res = w.result_label.text()
    # 指针旁颜色采样（±26px 避开指针）
    img = w.canvas.grab().toImage()
    cx, cy = img.width()/2, img.height()/2 + 4
    import math
    R = min(img.width(), img.height())/2 - 30
    found = None
    for dx in (-28, 28):
        c = img.pixelColor(int(cx + dx), int(cy - R + 22))
        for i, hexc in enumerate(PALETTE[:5]):
            qc = QColor(hexc)
            if (abs(c.red()-qc.red()) < 30 and abs(c.green()-qc.green()) < 30
                    and abs(c.blue()-qc.blue()) < 30):
                found = i
    ok = (found == idx) and (res == name)
    verdict = 'OK' if ok else 'NG'
    print(f"  winner {name}(idx{idx}): 指针旁扇区 {found} | 结果文本 {res} -> {verdict}")
    ok or fails.append(name)
print("RESULT:", "PASS" if not fails else f"FAIL {fails}")
