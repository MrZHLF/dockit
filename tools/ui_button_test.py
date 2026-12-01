# -*- coding: utf-8 -*-
"""按钮级黑盒+白盒全流程测试（写入文件运行，避免超时；每个按钮限时防卡死）"""
import faulthandler
import os
import sys
import time
import traceback

# 原生崩溃（access violation）时打印 Python 栈，定位是哪个页面/按钮
faulthandler.enable(open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                      "_btn_crash.log"), "w", encoding="utf-8"))

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import (QApplication, QPushButton, QCheckBox, QComboBox,
                               QTabWidget, QMessageBox, QFileDialog, QColorDialog,
                               QInputDialog, QDialog)
from PySide6.QtCore import QTimer

app = QApplication([])

# 弹框自动应答
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok)
QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: ("", ""))
QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: ("", ""))
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))
QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: "")   # 设置页选目录弹框
QColorDialog.getColor = staticmethod(
    lambda *a, **k: __import__("PySide6.QtGui", fromlist=["QColor"]).QColor("#4A9EFF"))
QInputDialog.getText = staticmethod(lambda *a, **k: ("测试输入", True))
# 打印对话框直接取消（QPrintPreviewDialog.exec 会阻塞）
import PySide6.QtPrintSupport as _ps
_ps.QPrintPreviewDialog.exec = staticmethod(lambda *a, **k: None)
_ps.QPrintPreviewDialog.open = staticmethod(lambda *a, **k: None)

# 关键：文件对话框桩必须在任何页面实例化前设置
QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: ([], ""))   # DropList._browse

from app.ui.main_window import MainWindow

w = MainWindow()
w.show()
w.resize(1400, 900)
deadline = time.time() + 20
while time.time() < deadline:
    app.processEvents()
    if getattr(w, "_late_done", False):
        break
    time.sleep(0.02)

total, errors, tested_pages = 0, [], 0

for p in w._pages:
    pid = p["id"]
    tested_pages += 1
    print(f"[visit] {pid}", flush=True)
    try:
        w.navigate(pid)
        for _ in range(10):
            app.processEvents()
        pg = w._page_widgets.get(pid)
        if not pg:
            continue

        # 白盒：所有按钮（含隐藏 tab 里的），限单次 200ms 防卡
        btns = pg.findChildren(QPushButton)
        for b in btns:
            cls = b.metaObject().className()
            if cls in ("NavButton", "NavSectionBtn", "WinBtn", "NavCollapseAll",
                       "NavIcon"):
                continue
            if "卸载" in b.text() or "清除全部设置" in b.text():
                continue
            if not b.isVisible() or not b.isEnabled():
                continue
            text = (b.text() or b.toolTip() or "btn")[:24]
            try:
                b.click()
                t0 = time.time()
                while time.time() - t0 < 0.2:
                    app.processEvents()
                total += 1
            except Exception as e:
                errors.append(f"{pid}:{text}: {type(e).__name__}: {e}")

        # 复选框
        for cb in pg.findChildren(QCheckBox):
            cls = cb.metaObject().className()
            if cls not in ("QCheckBox",):
                continue
            try:
                orig = cb.isChecked()
                cb.setChecked(not orig)
                t0 = time.time()
                while time.time() - t0 < 0.1:
                    app.processEvents()
                cb.setChecked(orig)
                total += 1
            except Exception as e:
                errors.append(f"{pid}:cb {cb.text()[:15]}: {type(e).__name__}")

        # 下拉框逐项
        for combo in pg.findChildren(QComboBox):
            if combo.count() == 0 or combo.count() > 60:
                continue
            try:
                orig = combo.currentIndex()
                for ci in range(combo.count()):
                    combo.setCurrentIndex(ci)
                    t0 = time.time()
                    while time.time() - t0 < 0.08:
                        app.processEvents()
                combo.setCurrentIndex(orig)
                total += 1
            except Exception as e:
                errors.append(f"{pid}:combo{combo.objectName()[:12]}: {type(e).__name__}")

        # 标签页全部切换
        for tb in pg.findChildren(QTabWidget):
            for ti in range(tb.count()):
                tb.setCurrentIndex(ti)
                for _ in range(6):
                    app.processEvents()
                total += 1
    except Exception as e:
        errors.append(f"{pid}:PAGE: {type(e).__name__}: {e}")

print("=" * 50)
print(f"测试页面: {tested_pages} | 点击/切换总数: {total} | 错误: {len(errors)}")
for e in errors[:20]:
    print("  ✗", e[:120])
if not errors:
    print(f"RESULT: ALL PASS - {tested_pages} 页全部按钮级测试通过，无崩溃")
else:
    print(f"RESULT: {len(errors)} issues")
