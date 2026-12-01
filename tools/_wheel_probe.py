# -*- coding: utf-8 -*-
"""转盘几何实证：指针下的扇区颜色/文字映射"""
import os, sys
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "light"; tm.apply(app)
from app.ui.pages.wheel import WheelPage, PALETTE
w = WheelPage()
w.resize(760, 760); w.show()
for _ in range(8): app.processEvents()

# 4 个选项，PALETTE 前 4 色
w.options = ["甲", "乙", "丙", "丁"]
w.angle = 0.0
w.canvas.update()
for _ in range(8): app.processEvents()

from PySide6.QtGui import QColor
img = w.canvas.grab().toImage()
R = min(img.width(), img.height()) / 2 - 30
cx, cy = img.width()/2, img.height()/2 + 4
# 采样指针位置（顶部，cy - R - 4 + 18 深入 18px）
tip_y = int(cy - R + 10)
tip_x = int(cx)
c = img.pixelColor(tip_x, tip_y)
print("指针下颜色:", c.red(), c.green(), c.blue())
# 与 PALETTE 对比
for i, hexc in enumerate(PALETTE[:4]):
    qc = QColor(hexc)
    print(f"  选项{i} {['甲','乙','丙','丁'][i]} 色 {qc.red()},{qc.green()},{qc.blue()}")
# 采样 4 个扇区中线位置的颜色（视觉时钟方位）
import math
for k in range(4):
    a = math.radians(45 + k*90)   # 视觉顺时针 45/135/225/315°
    x = int(cx + math.sin(a) * R * 0.6)
    y = int(cy - math.cos(a) * R * 0.6)
    cc = img.pixelColor(x, y)
    print(f"  视觉顺时针 {45+k*90}°: {cc.red()},{cc.green()},{cc.blue()}")
