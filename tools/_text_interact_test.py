# -*- coding: utf-8 -*-
"""文本清洗/词频/文本整理 交互行为验证"""
import os, sys, time
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance(); tm.mode = "light"; tm.apply(app)
from app.ui.main_window import MainWindow
w = MainWindow(); w.show(); w.resize(1360, 860)
d = time.time() + 15
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.01)
fails = []

# 1) 文本清洗：勾选去重+删空行 → 一键清洗
w.navigate("text")
for _ in range(10): app.processEvents()
pg = w._page_widgets["text"]
pg.clean_in.setPlainText("苹果\n\n苹果\n香蕉 苹果\n")
pg.opt_dedupe.setChecked(True)
pg.opt_empty.setChecked(True)
try:
    pg._clean()
    out = pg.clean_out.toPlainText()
    print("清洗输出:", repr(out[:60]))
    ("苹果" in out and out.count("苹果") == 1 and "\n\n" not in out) or fails.append("清洗结果不对")
except Exception as e:
    fails.append(f"清洗异常 {e}")

# 2) 词频统计
w.navigate("wordfreq")
for _ in range(10): app.processEvents()
pg2 = w._page_widgets["wordfreq"]
pg2.input.setPlainText("春天的公园里桃花开了。孩子们在桃花树下跑步，跑步的少年笑得很开心。桃花真美。")
try:
    pg2._run()
    out = pg2.result.toPlainText()
    print("词频输出前 120:", repr(out[:120]))
    out.strip() or fails.append("词频统计无输出")
except Exception as e:
    import traceback; traceback.print_exc()
    fails.append(f"词频异常 {type(e).__name__}")

# 3) 文本整理 去重
w.navigate("textorg")
for _ in range(10): app.processEvents()
pg3 = w._page_widgets["textorg"]
pg3.input.setPlainText("a\nb\na\nc")
pg3._apply("dedupe")
out3 = pg3.output.toPlainText()
print("整理输出:", repr(out3))
out3 == "a\nb\nc" or fails.append("去重结果不对")

print("=" * 40)
print("RESULT:", "PASS" if not fails else f"FAIL {fails}")
