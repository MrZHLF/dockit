# -*- coding: utf-8 -*-
"""应用入口：DPI、日志、崩溃处理、单实例、主题初始化、主窗口"""
import os
import sys
import traceback

from PySide6.QtCore import Qt, QStandardPaths
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMessageBox

from app.core.config import log_dir
from app.ui.appicon import app_icon
from app.ui.theme import ThemeManager


def _fix_frozen_streams():
    """打包为无窗口 exe 时 sys.stdout/stderr 为 None，
    任何库往里写（如 tqdm 进度条）都会 'NoneType' has no attribute 'write'。
    重定向到日志文件，既防崩溃又留档。"""
    if getattr(sys, "frozen", False) and (sys.stdout is None or sys.stderr is None):
        try:
            stream = open(os.path.join(log_dir(), "console.log"), "a", encoding="utf-8")
            sys.stdout = sys.stderr = stream
        except OSError:
            devnull = open(os.devnull, "w")
            sys.stdout = sys.stderr = devnull


def _setup_logging():
    import logging
    logfile = os.path.join(log_dir(), "dockit.log")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=[logging.FileHandler(logfile, encoding="utf-8")])
    # 日志超过 2MB 时截断
    try:
        if os.path.getsize(logfile) > 2 * 1024 * 1024:
            with open(logfile, "w", encoding="utf-8"):
                pass
    except OSError:
        pass
    return logfile


def _crash_dialog(logfile: str, etype, evalue, tb):
    msg = "".join(traceback.format_exception(etype, evalue, tb))[-3000:]
    try:
        with open(logfile, "a", encoding="utf-8") as f:
            f.write("\n[CRASH]\n" + msg + "\n")
    except OSError:
        pass
    try:
        box = QMessageBox()
        box.setIcon(QMessageBox.Critical)
        box.setWindowTitle("文档百宝箱 遇到问题")
        box.setText("程序遇到未处理的错误，已记录到日志。")
        box.setInformativeText(f"日志位置：{logfile}\n\n{evalue}")
        box.setDetailedText(msg)
        box.exec()
    except Exception:
        pass


def _single_instance() -> bool:
    """返回 True 表示这是第一个实例"""
    sock = QLocalSocket()
    sock.connectToServer("DocKit_SingleInstance")
    if sock.waitForConnected(300):
        sock.disconnectFromServer()
        return False
    QLocalServer.removeServer("DocKit_SingleInstance")
    server = QLocalServer()
    server.listen("DocKit_SingleInstance")
    return True


def run():
    args = sys.argv[1:]
    smoke = "--smoke" in args
    smoke_out = ""
    if "--smoke-out" in args:
        i = args.index("--smoke-out")
        smoke_out = args[i + 1] if i + 1 < len(args) else ""

    # 引擎自检模式（无需 UI）
    if "--engine-test" in args:
        from app.core.selftest import run as engine_run
        out_dir = ""
        if "--test-out" in args:
            i = args.index("--test-out")
            out_dir = args[i + 1] if i + 1 < len(args) else ""
        ok, report = engine_run(out_dir)
        print(report)
        result = os.path.join(out_dir or os.path.join(os.path.expanduser("~"), "dockit_selftest"),
                              "engine_result.txt")
        os.makedirs(os.path.dirname(result), exist_ok=True)
        with open(result, "w", encoding="utf-8") as f:
            f.write(report + "\n")
        # 报告最后一行形如 "=== N/M 通过 ==="
        import re
        m = re.search(r"=== (\d+)/(\d+) 通过", report)
        return 0 if (m and m.group(1) == m.group(2)) else 1

    logfile = _setup_logging()
    _fix_frozen_streams()

    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setApplicationName("DocKit")
    app.setOrganizationName("DocKit")
    app.setStyle("Fusion")

    # 主题初始化（读取配置）
    from app.core.config import Config
    tm = ThemeManager.instance()
    tm.mode = str(Config.get("ui/theme", "auto"))
    tm.accent_id = str(Config.get("ui/accent", "blue"))
    tm.apply(app)

    # 激活门禁（引流锁，详见 docs/激活引流方案A.md）：未激活先弹激活窗，关闭即退出。
    # smoke 自检跳过（由工具自身直测 license 模块）。
    if not smoke:
        from app.core import license as license_mod
        if not license_mod.is_activated():
            from app.ui.activate import ActivateDialog
            if not ActivateDialog().exec():
                return 0

    from app.ui.main_window import MainWindow
    win = MainWindow()
    win.setWindowIcon(app_icon())

    if smoke:
        # 延迟注册：等待后台页面注册完成（最长 15s）再开始遍历
        import time as _t
        _deadline = _t.time() + 15
        while not getattr(win, "_late_done", False) and _t.time() < _deadline:
            app.processEvents()
        return _run_smoke(app, win, smoke_out)

    if not _single_instance():
        QMessageBox.information(None, "文档百宝箱", "程序已在运行，请查看任务栏。")
        return 0

    # 全局崩溃处理
    def hook(etype, evalue, tb):
        _crash_dialog(logfile, etype, evalue, tb)
        sys.__excepthook__(etype, evalue, tb)
    sys.excepthook = hook

    win.show()
    return app.exec()


def _run_smoke(app, win, smoke_out: str):
    """无头自检：逐页截图 + 页面构造验证，写结果 JSON 后退出"""
    import json
    import time
    result = {"ok": True, "pages": [], "errors": []}
    out_dir = smoke_out or os.path.join(os.path.expanduser("~"), "dockit_smoke")
    os.makedirs(out_dir, exist_ok=True)
    if "--smoke-max" in sys.argv:
        win.resize(1920, 1040)
        win.show()
    try:
        for i, page in enumerate(win._pages):
            try:
                win.navigate(page["id"])
                t0 = time.time()
                while time.time() - t0 < 0.25:
                    app.processEvents()
                shot = os.path.join(out_dir, f"{i:02d}_{page['id']}.png")
                win.grab().save(shot)
                result["pages"].append(page["id"])
            except Exception as e:
                result["ok"] = False
                result["errors"].append(f"{page['id']}: {type(e).__name__}: {e}")
                traceback.print_exc()
    finally:
        result_file = os.path.join(out_dir, "smoke_result.json")
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        win.close()
        app.processEvents()
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(run())
