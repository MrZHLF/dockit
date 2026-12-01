# -*- coding: utf-8 -*-
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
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
pg = w._page_widgets["doodle"]
cv = pg.canvas
vp = pg._scroll.viewport()
print("viewport:", vp.width(), "x", vp.height())
print("canvas fixed:", cv.width(), "x", cv.height(), "| scale:", round(cv._scale_f, 3))
print("last_vw:", getattr(pg, "_last_vw", None))
print("scroll pos: v=", pg._scroll.verticalScrollBar().value(),
      "h=", pg._scroll.horizontalScrollBar().value(),
      "range v=", pg._scroll.verticalScrollBar().maximum(),
      "h=", pg._scroll.horizontalScrollBar().maximum())
