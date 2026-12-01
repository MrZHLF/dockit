# -*- coding: utf-8 -*-
"""转盘几何实证：angle=0 时各方位的扇区颜色映射 + 指针落点验证"""
import os, sys, math
os.environ["QT_QPA_PLATFORM"] = "windows"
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
w.options = ["甲", "乙", "丙", "丁"]
w.angle = 0.0
w._winner = None; w._winner_idx = -1; w._spinning = False
w.canvas.update()
for _ in range(8): app.processEvents()
img = w.canvas.grab().toImage()
cx, cy = img.width()/2, img.height()/2 + 4
R = min(img.width(), img.height())/2 - 30
def sector_at(deg):
    """deg = 视觉顺时针角度（顶部=0），采样半径 0.55R"""
    a = math.radians(deg)
    c = img.pixelColor(int(cx + math.sin(a) * R * 0.55),
                       int(cy - math.cos(a) * R * 0.55))
    best, bi = 999, -1
    for i, hexc in enumerate(PALETTE[:4]):
        qc = QColor(hexc)
        d = abs(c.red()-qc.red()) + abs(c.green()-qc.green()) + abs(c.blue()-qc.blue())
        if d < best: best, bi = d, i
    return bi, best
print("angle=0 时各方位扇区（视觉顺时针角度 -> 选项）:")
for deg in range(0, 360, 30):
    bi, d = sector_at(deg)
    print(f"  {deg:3d}° -> 选项{bi} (色差 {d})")
