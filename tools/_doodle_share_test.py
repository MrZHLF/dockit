# -*- coding: utf-8 -*-
"""作品分享往返验证：保存→导出 zip→清空→导入→恢复"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QPushButton
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor

app = QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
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

# 1) 涂两幅作品并保存（不同颜色区分）
pg._use_template(pg.gallery.item(0))   # 小猫
for _ in range(5):
    app.processEvents()
cv.tool = "fill"
cv.color = QColor("#F5D90A")
cv.flood_fill(QPointF(540, 720))
pg._save_to_gallery(); app.processEvents()
pg._use_template(pg.gallery.item(1))   # 金鱼
cv.color = QColor("#0090FF")
cv.flood_fill(QPointF(360, 520))
pg._save_to_gallery(); app.processEvents()
gdir = pg._gallery_dir()
dirs_before = sorted(os.listdir(gdir))
print("作品夹:", dirs_before)
len(dirs_before) >= 2 or fails.append("保存不足 2 幅")

# 2) 导出分享包
zp = os.path.abspath("tools/_share_test.zip")
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (zp, "分享包 (*.zip)"))
pg._export_share(); app.processEvents()
import zipfile
exists = os.path.exists(zp)
names = zipfile.ZipFile(zp).namelist() if exists else []
print("分享包:", exists, "| 条目:", len(names))
(exists and len(names) >= 6) or fails.append("分享包条目不足")

# 3) 清空作品夹 → 导入恢复（编号合并）
import shutil
shutil.rmtree(gdir)
pg._reload_gallery_if_needed = None
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (zp, "分享包 (*.zip)"))
pg._import_share(); app.processEvents()
dirs_after = sorted(os.listdir(gdir))
print("导入后作品夹:", dirs_after)
(dirs_after == dirs_before) or fails.append(f"导入恢复不一致 {dirs_after}")
# 作品数据完整（paint/line/thumb 齐全）
for gid in dirs_after:
    for fn in ("paint.png", "line.png", "thumb.png"):
        os.path.exists(os.path.join(gdir, gid, fn)) or fails.append(f"{gid}/{fn} 缺失")
# 4) 再次导入同一包（冲突合并 → 整组换新编号，不覆盖）
pg._import_share(); app.processEvents()
dirs_dup = sorted(os.listdir(gdir))
print("重复导入后:", dirs_dup)
(len(dirs_dup) == len(dirs_before) * 2) or fails.append(f"冲突合并异常 {dirs_dup}")
# 无覆盖：原作品仍完好
orig = dirs_before[0]
os.path.exists(os.path.join(gdir, orig, "paint.png")) or fails.append("原作品被覆盖")

print("=" * 40)
print("RESULT:", "PASS" if not fails else f"FAIL {fails}")
