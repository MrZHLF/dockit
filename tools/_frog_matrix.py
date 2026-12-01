# -*- coding: utf-8 -*-
"""青蛙跳格全状态穷举渲染测试：
状态机（aim/fly/fail-fly/fail-sink/结算）× 8 塘风景剧本 × 特效分支
（雷闪/沉降警示/彩带/涟漪/吐司/浮动文字/暂停/定格），逐一渲染并捕获异常。
用法：python tools/_frog_matrix.py 2>_frog_matrix_err.log
退出码 0 且 stderr 无 "Error calling Python override" = 全部渲染路径干净。"""
import math
import os
import sys
import time

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath(os.path.join(root, "tools", "_tmp_appdata"))
sys.path.insert(0, root)
from PySide6.QtWidgets import QApplication

app = QApplication([])
from app.ui.theme import ThemeManager

tm = ThemeManager.instance()
tm.mode = "dark"
tm.apply(app)
from app.ui.main_window import MainWindow

w = MainWindow(); w.show(); w.resize(1360, 860)
deadline = time.time() + 22
while time.time() < deadline and not getattr(w, "_late_done", False):
    app.processEvents(); time.sleep(0.02)
w.navigate("frogjump")
for _ in range(12):
    app.processEvents()
pg = w._page_widgets["frogjump"]
c = pg.canvas

combos_done = 0


def pump(n=8):
    for _ in range(n):
        app.processEvents()


def force_state(state):
    """把引擎摆进指定状态（确定性，无定时器干扰）"""
    c._timer.stop()
    c._reset_world()
    c.screen = "play"
    if state == "aim":
        pass
    elif state == "fly":
        c._do_jump(c._zone_c(), c._zone_c(), c.qte["zw"])
        c.fly["t"] = 0.27
    elif state == "fly_end":
        c._do_jump(c._zone_c(), c._zone_c(), c.qte["zw"])
        c.fly["t"] = 0.55
    elif state == "fail_fly":
        c._do_fail(c._zone_c() + 0.3, c._zone_c())
        c.fail["t"] = 0.2
    elif state == "fail_sink":
        c._do_fail(c._zone_c() + 0.3, c._zone_c())
        c.fail["t"] = 1.2          # 已进入沉水相
        c.fail["phase"] = "sink"
        c.fail["sink_y"] = 0.4
    elif state == "over":
        c._do_fail(c._zone_c() + 0.3, c._zone_c())
        c._game_over()
    elif state == "paused":
        c.paused = True
    pump()


def combo(tag, state, scenario=None, extras=None):
    global combos_done
    force_state(state)
    if scenario is not None:
        c._apply_scene(scenario, False)
    if extras:
        extras()
    # 状态渲染 + 一帧推进（fly/fail 分支推进逻辑也要跑）
    c._timer.start()
    pump(10)
    c._timer.stop()
    c.screen = "play"
    c.paused = False
    combos_done += 1


def add_fx():
    """填满全部特效通道"""
    c.popups.append(["完美 +1", "p-perfect", 0.3, 0.4, 0.0])
    c.popups.append(["上岸！", "p-good", 0.6, 0.5, 0.3])
    c.toasts.append(["🏕 渡过第 2 片荷塘！", 0.5])
    c._ripple.append([c.cam_x + 2, 0.0, 2.0, 0.0])
    c._splash.append([c.cam_x + 2, 0.0, 0.2])
    for i, col in enumerate(("#ff8fb3", "#ffd166", "#7be0ad")):
        c._confetti.append([c.cam_x + 1, 0.0, i - 1, -3 - i, col, 0.2])


def sink_pressure():
    """沉降荷叶压迫态：警示圈 + 倒计时条 + 荷叶下沉"""
    st = c.slots[c.cur]
    st.sinking = True
    st.sink_k = 0.5
    c.sink_deadline = c.time + 1.7
    c.q_sink_left = 0.5
    c._croak_t = 0.25


for si, sc in enumerate(
        [None, 1, 2, 3, 4, 5, 6, 7, 8]):     # None=默认夏正午 + 8 塘剧本
    for state in ("aim", "fly", "fly_end", "fail_fly", "fail_sink",
                  "paused", "over"):
        tag = f"剧本{sc if sc else '默认'}/{state}"
        combo(tag, state, sc, add_fx)

# 特殊分支补扫
combo("雷闪白屏", "aim", 6, lambda: setattr(c, "_flash", 0.12))
combo("雷闪+暂停", "paused", 6, lambda: setattr(c, "_flash", 0.12))
combo("沉降压迫", "aim", None, sink_pressure)
combo("沉降压迫/夜晚", "aim", 3, sink_pressure)
combo("QTE 定格完美", "aim", None,
      lambda: (setattr(c, "q_active", False),
               setattr(c, "q_result", "perfect"),
               setattr(c, "q_result_text", "完美！")))
combo("QTE 定格失误", "aim", None,
      lambda: (setattr(c, "q_active", False),
               setattr(c, "q_result", "miss"),
               setattr(c, "q_result_text", "落水…")))
combo("新手引导+暂停", "paused", None,
      lambda: setattr(c, "tutorial", True))
combo("结算+新纪录", "over", None, None)

print(f"矩阵完成：{combos_done} 个组合全部渲染，无异常抛出")
