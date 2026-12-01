# -*- coding: utf-8 -*-
"""危险操作确认对话框验证"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication, QMessageBox
app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "light"; tm.apply(app)
from app.ui.main_window import MainWindow
w = MainWindow(); w.show(); w.resize(1360, 860)
d = time.time() + 15
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.02)
fails = []

# 记录弹窗调用
calls = []
orig_q = QMessageBox.question
QMessageBox.question = staticmethod(lambda *a, **k: (calls.append(k[1] if len(k) > 1 else str(a)), QMessageBox.StandardButton.No)[1])

# 1) 错题本删除所选 → 弹确认，选 No → 不删除
w.navigate("wrongbook")
for _ in range(10):
    app.processEvents()
pg = w._page_widgets["wrongbook"]
if pg.listw.count() == 0:
    pg.entries = pg.entries + [{"id": "t1", "image": "x.png", "subject": "测试", "note": "", "time": 0}]
    pg._reload_list(); app.processEvents()
before = len(pg.entries)
pg.listw.selectAll(); app.processEvents()
calls.clear()
pg._delete_selected(); app.processEvents()
confirm_shown = len(calls) > 0
after_no = len(pg.entries)
print(f"错题本删除: 确认弹窗={confirm_shown}, 选 No 后条目不变={after_no == before}")
confirm_shown and after_no == before or fails.append("错题本删除确认异常")

# 2) 历史清空 → 弹确认，选 No → 不清空
w.navigate("history")
for _ in range(10):
    app.processEvents()
pg2 = w._page_widgets["history"]
from app.core import history as _hist
_hist.record("测试", "", "x.png")
pg2._reload(); app.processEvents()
before_n = pg2.tree.topLevelItemCount()
calls.clear()
pg2._clear(); app.processEvents()
after_n = pg2.tree.topLevelItemCount()
print(f"历史清空: 确认弹窗={len(calls) > 0}, 选 No 后条目不变={after_n == before_n}")
(len(calls) > 0 and after_n == before_n) or fails.append("历史清空确认异常")
# 3) 选 Yes → 真清空
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
pg2._clear(); app.processEvents()
cleared = pg2.tree.topLevelItemCount() == 0
print(f"历史清空: 选 Yes 后清空={cleared}")
cleared or fails.append("历史清空 Yes 未生效")

print("=" * 40)
print("RESULT:", "PASS" if not fails else f"FAIL {fails}")
