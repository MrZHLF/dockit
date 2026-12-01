# -*- coding: utf-8 -*-
"""v1.46 新功能验证：笔头质感 / 作品夹 / 音效开关"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage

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
fails = []

class E:
    def __init__(self, btn=None, pos=None):
        self._b = btn
        self._p = pos
    def button(self):
        return self._b
    def position(self):
        return self._p

def px(x, y):
    return cv.paint_img.pixelColor(x, y)

# 1) 笔头切换
pg._brush_kind_changed(1)
cv.brush_kind == "crayon" or fails.append("蜡笔切换失败")
pg.brush_combo.setCurrentIndex(2)
cv.brush_kind == "water" or fails.append("水彩切换失败")
pg.brush_combo.setCurrentIndex(3)
cv.brush_kind == "marker" or fails.append("马克笔切换失败")
print("笔头切换: PASS")

# 2) 蜡笔质感（半透明颗粒，且不出线框）
pg._use_template(pg.gallery.item(0))
for _ in range(6):
    app.processEvents()
cv.brush_kind = "crayon"
cv.color = QColor(Qt.blue)
cv.stroke_width = 10
sf = cv._scale_f
cv.mousePressEvent(E(Qt.LeftButton, QPointF(540 * sf, 720 * sf)))
cv.mouseMoveEvent(E(pos=QPointF(760 * sf, 720 * sf)))
cv.mouseReleaseEvent(E())
c = px(560, 720)
print("蜡笔像素:", c.red(), c.green(), c.blue(), c.alpha())
if not (c.blue() > 120 and 60 < c.alpha() < 251):
    fails.append("蜡笔质感未生效")
# 出框检查：x<240（脸外）不应有蓝
out = sum(1 for x in range(60, 230, 20) for y in range(700, 740, 10)
          if px(x, y).blue() > 120 and px(x, y).alpha() > 100)
out == 0 or fails.append("蜡笔出线框!")
print("蜡笔出框:", out)

# 3) 水彩 / 马克笔半透明
cv.brush_kind = "water"
cv.mousePressEvent(E(Qt.LeftButton, QPointF(540 * sf, 640 * sf)))
cv.mouseMoveEvent(E(pos=QPointF(700 * sf, 640 * sf)))
cv.mouseReleaseEvent(E())
c2 = px(560, 640)
print("水彩像素:", c2.red(), c2.green(), c2.blue(), c2.alpha())
if not (c2.alpha() > 40 and c2.alpha() < 200):
    fails.append("水彩质感未生效")
cv.brush_kind = "marker"
cv.color = QColor("#FFB224")
cv.mousePressEvent(E(Qt.LeftButton, QPointF(400 * sf, 560 * sf)))
cv.mouseMoveEvent(E(pos=QPointF(620 * sf, 560 * sf)))
cv.mouseReleaseEvent(E())
c3 = px(450, 560)
print("马克笔像素:", c3.red(), c3.green(), c3.blue(), c3.alpha())
if not (c3.alpha() > 80 and c3.alpha() < 220):
    fails.append("马克笔质感未生效")

# 4) 作品夹保存 → 清空 → 载入恢复
cv.tool = "fill"
cv.color = QColor("#F5D90A")
cv.flood_fill(QPointF(540, 720))
pg._save_to_gallery()
app.processEvents()
gdir = os.path.join(os.environ["APPDATA"], "DocKit", "doodle_gallery")
gids = sorted(os.listdir(gdir)) if os.path.isdir(gdir) else []
print("作品夹条目:", gids)
gids or fails.append("作品未保存")
cv.clear_paint()
app.processEvents()
empty = all(px(x, 720).alpha() == 0 for x in range(300, 800, 100))
empty or fails.append("清空失败")
if gids:
    paint = QImage(os.path.join(gdir, gids[-1], "paint.png"))
    line = QImage(os.path.join(gdir, gids[-1], "line.png"))
    cv.push_undo()
    cv.paint_img = paint.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    cv.line_img = line.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    cv._invalidate_regions()
    cv.update()
    restored = any(px(x, 720).yellow() > 200 for x in range(300, 800, 100))
    line_ok = cv.line_img.pixelColor(540, 460).alpha() > 0 or \
        any(cv.line_img.pixelColor(x, y).alpha() > 0
            for x in range(240, 840, 40) for y in range(300, 1000, 60))
    restored or fails.append("作品载入失败")
    line_ok or fails.append("线稿层未随作品恢复")
    print("作品载入恢复:", restored, "| 线稿恢复:", line_ok)

# 5) 音效开关持久化
pg.sound_btn.setChecked(False)
pg._toggle_sound()
v1 = Config_v = __import__("app.core.config", fromlist=["Config"]).Config.get_bool("doodle/sound", True)
pg.sound_btn.setChecked(True)
pg._toggle_sound()
v2 = __import__("app.core.config", fromlist=["Config"]).Config.get_bool("doodle/sound", True)
(v1 is False and v2 is True) or fails.append("音效开关未持久化")
print("音效开关:", v1, "->", v2)

print("RESULT:", "PASS" if not fails else f"FAIL {fails}")
