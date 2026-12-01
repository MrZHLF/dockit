# -*- coding: utf-8 -*-
"""全页面健康审计 + 双主题截图：
1) 每页检查：图标按钮 tooltip 覆盖率、可用按钮数、禁用态主按钮、页面标题
2) 每页 light/dark 截图到 tools/_audit_shots/<pid>_light.png / _dark.png
"""
import os, sys, time, json
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication, QPushButton, QLabel, QTabWidget

app = QApplication([])
from app.ui.theme import ThemeManager
tm = ThemeManager.instance()
from app.ui.main_window import MainWindow
w = MainWindow(); w.show(); w.resize(1360, 860)
w.move(0, 0)
d = time.time() + 20
while time.time() < d and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.02)
for _ in range(80):
    app.processEvents(); time.sleep(0.02)   # 预构建大半完成

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_audit_shots")
os.makedirs(OUT, exist_ok=True)

def spin(ms):
    end = time.time() + ms / 1000
    while time.time() < end:
        app.processEvents(); time.sleep(0.01)

report = {}
pages = [p for p in w._pages if p["id"] not in ("welcome",)]

def audit_mode(mode):
    tm.mode = mode; tm.apply(app); spin(250)
    for p in pages:
        pid = p["id"]
        w.navigate(pid); spin(120)
        pg = w._page_widgets.get(pid)
        if pg is None:
            report.setdefault(pid, {})["构造失败"] = True
            continue
        info = report.setdefault(pid, {})
        btns = pg.findChildren(QPushButton)
        icon_btns = [b for b in btns if not b.text().strip()]
        no_tip = [b for b in icon_btns if not b.toolTip()]
        enabled = [b for b in btns if b.isEnabled()]
        info[f"btn_total_{mode}"] = len(btns)
        info[f"icon_no_tip_{mode}"] = len(no_tip)
        if no_tip and mode == "light":
            info["no_tip_samples"] = [b.objectName() or type(b).__name__ for b in no_tip][:6]
        info[f"enabled_btns_{mode}"] = len(enabled)
        # 页面标题存在性
        titles = [l for l in pg.findChildren(QLabel) if l.objectName() == "PageTitle"]
        info[f"page_title_{mode}"] = bool(titles)
        # 截图
        px = pg.grab()
        px.save(os.path.join(OUT, f"{pid}_{mode}.png"))

audit_mode("light")
audit_mode("dark")

# 回到浅色（用户默认），输出汇总
tm.mode = "light"; tm.apply(app); spin(150)
w.navigate("home"); spin(100)

issues = []
TITLE_EXEMPT = {"home"}   # 首页用英雄区设计，无 PageTitle 属正常
for pid, info in report.items():
    if info.get("构造失败"):
        issues.append(f"{pid}: 页面构造失败")
        continue
    n = info.get("icon_no_tip_light", 0)
    if n > 0:
        issues.append(f"{pid}[light]: {n} 个图标按钮缺 tooltip: "
                      f"{info.get('no_tip_samples', [])[:4]}")
    if pid not in TITLE_EXEMPT and not info.get("page_title_light") \
            and not info.get("page_title_dark"):
        issues.append(f"{pid}: 缺 PageTitle 标题")

print(json.dumps({k: v for k, v in report.items()}, ensure_ascii=False)[:0])
print(f"页面数: {len(pages)} | 截图: {len(os.listdir(OUT))} 张")
print("问题清单:")
for s in issues:
    print("  -", s)
if not issues:
    print("  （无）")
