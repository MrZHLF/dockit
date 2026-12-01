# -*- coding: utf-8 -*-
"""涂鸦引擎线内涂色 + 导入转线稿 验证脚本"""
import os, sys
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor
app = QApplication([])
from app.ui.pages.doodle import DoodleCanvas
from app.core import doodle_templates as DT

c = DoodleCanvas()
fails = []
def px(x, y):
    return c.paint_img.pixelColor(x, y)

c.set_template(DT.line_layer("小猫"))
c.tool = "brush"
c.color = QColor(Qt.red)
c.stroke_width = 12

class E:
    def __init__(self, btn=None, pos=None):
        self._b = btn
        self._p = pos
    def button(self):
        return self._b
    def position(self):
        return self._p

c.mousePressEvent(E(Qt.LeftButton, QPointF(540, 720)))
c.mouseMoveEvent(E(pos=QPointF(960, 720)))
c.mouseReleaseEvent(E())

out_red = sum(1 for x in range(40, 140, 10) for y in range(470, 492, 6)
              if px(x, y).red() > 180 and px(x, y).green() < 90)
in_red = sum(1 for x in range(300, 780, 45) if px(x, 720).red() > 180)
print(f"脸外染红 {out_red}, 脸内染红 {in_red}")
if out_red != 0:
    fails.append("涂色出线框!")
if in_red < 4:
    fails.append("线内涂色未生效")

c.tool = "spray"
c.color = QColor(Qt.yellow)
for _ in range(10):
    c.mousePressEvent(E(Qt.LeftButton, QPointF(540, 720)))
    c.mouseReleaseEvent(E())
spray_out = sum(1 for x in range(100, 240, 25) for y in range(1080, 1140, 15)
                if px(x, y).yellow() > 180)
print("喷枪出界:", spray_out)
if spray_out != 0:
    fails.append("喷枪出线框!")

c.tool = "stamp"
c.stamp = "⭐"
c.mousePressEvent(E(Qt.LeftButton, QPointF(540, 720)))
c.mouseReleaseEvent(E())
stamp_out = sum(1 for x in range(20, 140, 10) for y in range(400, 560, 12)
                if px(x, y).alpha() > 200 and px(x, y).red() > 200)
print("贴纸出界:", stamp_out)
if stamp_out != 0:
    fails.append("贴纸出线框!")

c.tool = "rect"
c.color = QColor(Qt.green)
c.mousePressEvent(E(Qt.LeftButton, QPointF(80, 900)))
c.mouseMoveEvent(E(pos=QPointF(1035, 1050)))
c.mouseReleaseEvent(E(pos=QPointF(1035, 1050)))
rect_in = sum(1 for x in range(490, 590, 25) for y in range(690, 750, 15)
              if px(x, y).green() > 150 and px(x, y).red() < 120
              and px(x, y).alpha() > 200)
print("矩形边进入猫脸内部:", rect_in)
if rect_in != 0:
    fails.append("矩形出线框!")

from PIL import Image as PILImage
from PIL import ImageDraw as PILDraw
src = PILImage.new("RGB", (600, 400), (255, 255, 255))
d2 = PILDraw.Draw(src)
d2.ellipse((150, 80, 450, 320), outline=(0, 0, 0), width=8)
src.save("tools/_import_src.png")
ok = c.import_line_art("tools/_import_src.png")
has_line = any(c.line_img.pixelColor(x, 764).alpha() > 0
               for x in range(240, 520, 10))
print("导入转线稿:", ok, "| 线稿非空:", has_line)
if not ok or not has_line:
    fails.append("导入转线稿失败")

print("RESULT:", "PASS" if not fails else f"FAIL {fails}")
