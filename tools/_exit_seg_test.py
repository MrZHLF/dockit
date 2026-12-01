# -*- coding: utf-8 -*-
"""退出段错误最小复现"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor
app = QApplication([])
from app.ui.main_window import MainWindow
w = MainWindow(); w.show(); w.resize(1360, 860)
d = time.time() + 15
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.02)
w.navigate("doodle")
for _ in range(12):
    app.processEvents()
pg = w._page_widgets["doodle"]
cv = pg.canvas
pg._use_template(pg.gallery.item(0))
for _ in range(6):
    app.processEvents()
cv.tool = "fill"
cv.color = QColor("#F5D90A")
cv.flood_fill(QPointF(540, 720))
cv.tool = "brush"
cv.color = QColor(Qt.red)
cv.mousePressEvent(type("E", (), {"button": lambda s: Qt.LeftButton,
                                  "position": lambda s: QPointF(270, 360)})())
cv.mouseMoveEvent(type("E", (), {"position": lambda s: QPointF(480, 432)})())
cv.mouseReleaseEvent(type("E", (), {"position": lambda s: QPointF(480, 432)})())
for _ in range(6):
    app.processEvents()
print("区域缓存数:", len(cv._region_list), "- 即将正常退出")
