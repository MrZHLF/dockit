# -*- coding: utf-8 -*-
"""定位每页撑宽的 body 行：打印各 body 子项的 min 宽，标记最宽者"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "offscreen"
root = os.path.abspath(".")
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, root)
from PySide6.QtWidgets import QApplication, QWidget, QTabWidget
app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "light"; tm.apply(app)
from app.ui.main_window import MainWindow
w = MainWindow(); w.show(); w.resize(1360, 860)
d = time.time() + 20
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.02)
for _ in range(30): app.processEvents(); time.sleep(0.02)

TARGETS = ["copybook", "today", "textdisorder", "textbox", "api", "about"]
for pid in TARGETS:
    w.navigate(pid)
    end = time.time() + 0.3
    while time.time() < end: app.processEvents(); time.sleep(0.005)
    pg = w._page_widgets[pid]
    print(f"== {pid} (页宽 {pg.width()}, 溢出 {pg.scroll.horizontalScrollBar().maximum()}px)")
    lay = pg.body
    rows = []
    for i in range(lay.count()):
        it = lay.itemAt(i)
        wdg = it.widget(); sub = it.layout()
        if wdg is not None:
            rows.append((i, f"WIDGET {type(wdg).__name__}", wdg.minimumSizeHint().width()))
        elif sub is not None:
            rows.append((i, "LAYOUT", sub.minimumSize().width()))
    rows.sort(key=lambda r: -r[2])
    for i, kind, mn in rows[:4]:
        print(f"   row{i}: {kind} min={mn}")
    # tab 页需深入 tab
    for tw in pg.findChildren(QTabWidget):
        for t in range(tw.count()):
            tp = tw.widget(t)
            tl = tp.layout()
            if tl is None:
                continue
            mx = 0; mrow = -1
            for j in range(tl.count()):
                it2 = tl.itemAt(j)
                if it2.layout() is not None:
                    mn = it2.layout().minimumSize().width()
                elif it2.widget() is not None:
                    mn = it2.widget().minimumSizeHint().width()
                else:
                    continue
                if mn > mx:
                    mx, mrow = mn, j
            if mx > 1100:
                print(f"   tab[{tw.tabText(t)}] 最宽行 row{mrow} min={mx}")
