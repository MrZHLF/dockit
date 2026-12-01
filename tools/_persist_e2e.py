# -*- coding: utf-8 -*-
"""统计写入 → 退出落盘 → 重启读回 端到端（两进程模拟）"""
import os, sys, subprocess, time
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, root)

# 进程 1：导航 2 次后正常退出（退出兜底 flush）
sys.path.insert(0, root)
from PySide6.QtWidgets import QApplication
app = QApplication([])
from app.ui.main_window import MainWindow
w = MainWindow(); w.show(); w.resize(1360, 860)
d = time.time() + 15
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.01)
w.navigate("w2p")
w.navigate("ocr")
for _ in range(6):
    app.processEvents()
from app.core.config import Config
before = Config.tools_usage()
print("进程1 退出前: w2p =", before.get("w2p"), "ocr =", before.get("ocr"))
w.close()
app.processEvents()
del w, app

# 进程 2（同脚本顺序模拟重启）：重新实例化 Config/QSettings
from PySide6.QtCore import QSettings
from app.core.config import Config as C2
C2._s = None
import app.core.config as _cfg_mod
_cfg_mod.Config = C2
after = C2.tools_usage()
print("进程2 读回: w2p =", after.get("w2p"), "ocr =", after.get("ocr"))
ok = after.get("w2p", 0) >= before.get("w2p", 0) and after.get("ocr", 0) >= before.get("ocr", 0)
print("RESULT:", "PASS" if ok else "FAIL")
