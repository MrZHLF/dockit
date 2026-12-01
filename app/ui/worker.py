# -*- coding: utf-8 -*-
"""后台工作线程：顺序执行转换任务，信号回报进度"""
import sys

from PySide6.QtCore import QThread, Signal

from app.core.converters import SkipFile, UserError


class FnWorker(QThread):
    """通用函数线程：fn 在后台执行，返回值/异常经 done 信号发出"""
    done = Signal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        if sys.platform == "win32":
            try:
                import pythoncom
                pythoncom.CoInitialize()
            except Exception:
                pass
        try:
            self.done.emit(self.fn())
        except Exception as e:
            self.done.emit(e)
        finally:
            if sys.platform == "win32":
                try:
                    import pythoncom
                    pythoncom.CoUninitialize()
                except Exception:
                    pass


class JobWorker(QThread):
    sig_start = Signal(int)                   # 开始处理第 i 个任务
    sig_result = Signal(int, str, str, str)   # i, status(ok/fail/skip), message, engine
    sig_done = Signal()                       # 全部结束

    def __init__(self, jobs: list, runner, parent=None):
        super().__init__(parent)
        self.jobs = jobs
        self.runner = runner

    def run(self):
        if sys.platform == "win32":
            try:
                import pythoncom
                pythoncom.CoInitialize()
            except Exception:
                pass
        try:
            for i, job in enumerate(list(self.jobs)):
                self.sig_start.emit(i)
                try:
                    out, engine = self.runner(job)
                    self.sig_result.emit(i, "ok", str(out), str(engine))
                except SkipFile as e:
                    self.sig_result.emit(i, "skip", str(e), "已跳过")
                except UserError as e:
                    self.sig_result.emit(i, "fail", str(e), "")
                except Exception as e:
                    self.sig_result.emit(i, "fail", f"{type(e).__name__}: {e}", "")
        finally:
            self.sig_done.emit()
            if sys.platform == "win32":
                try:
                    import pythoncom
                    pythoncom.CoUninitialize()
                except Exception:
                    pass
