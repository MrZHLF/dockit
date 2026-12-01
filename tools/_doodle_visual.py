# -*- coding: utf-8 -*-
"""涂鸦整页涂色流程视觉验证"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor

app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "dark"; tm.apply(app)
from app.ui.main_window import MainWindow
w = MainWindow(); w.show(); w.resize(1360, 860)
d = time.time() + 15
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.02)
w.navigate("doodle")
for _ in range(15):
    app.processEvents()
pg = w._page_widgets.get("doodle")
it = pg.gallery.item(0)   # 小猫
pg._use_template(it)
for _ in range(6):
    app.processEvents()

class E:
    def __init__(self, btn=None, pos=None):
        self._b = btn
        self._p = pos
    def button(self):
        return self._b
    def position(self):
        return self._p

cv = pg.canvas
cv.tool = "fill"
for color, x, y in (("#F5D90A", 540, 720), ("#FF8FA3", 335, 450),
                    ("#FF8FA3", 745, 450), ("#0090FF", 540, 1450)):
    cv.color = QColor(color)
    cv.flood_fill(QPointF(x, y))
sf = cv._scale_f
cv.tool = "spray"
cv.color = QColor("#30A46C")
for _ in range(6):
    cv.mousePressEvent(E(Qt.LeftButton, QPointF(540 * sf, 700 * sf)))
    cv.mouseReleaseEvent(E())
cv.tool = "stamp"
cv.stamp = "⭐"
for x, y in ((500, 660), (590, 700)):
    cv.mousePressEvent(E(Qt.LeftButton, QPointF(x * sf, y * sf)))
    cv.mouseReleaseEvent(E())
cv.tool = "brush"
cv.color = QColor("#E5484D")
cv.stroke_width = 14
cv.mousePressEvent(E(Qt.LeftButton, QPointF(540 * sf, 720 * sf)))
cv.mouseMoveEvent(E(pos=QPointF(700 * sf, 780 * sf)))
cv.mouseReleaseEvent(E())
for _ in range(10):
    app.processEvents()
w.grab().save("tools/_doodle_final.png")
print("涂色流程截图完成")
