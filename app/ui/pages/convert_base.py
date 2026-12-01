# -*- coding: utf-8 -*-
"""转换类页面公共基类：拖拽列表 + 选项 + 保存位置 + 运行/进度/结果"""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from app.core import converters
from app.core.config import Config
from app.ui import icons
from app.ui.widgets import (BusyBar, Card, DropList, OutputDirPicker, PageTemplate,
                            ghost_btn, icon_btn, primary_btn, soft_btn)
from app.ui.worker import JobWorker


class ConvertPageBase(PageTemplate):
    suffixes: list = []
    file_title: str = "选择文件"
    allow_reorder = False
    single = False
    hint_text = ""

    def __init__(self, title: str, subtitle: str, max_width: int | None = 1400):
        super().__init__(title, subtitle, max_width=max_width)
        self.worker: JobWorker | None = None
        self.last_output: str = ""
        self._ok = self._fail = self._skip = 0
        self._results: dict = {}

        # 双栏：左侧文件列表（占主要空间并纵向撑满），右侧选项 + 保存位置 + 执行
        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        left_card, ll = self.card("① 选择文件",
                                  self.hint_text or "支持拖拽文件到此区域，可一次添加多个批量处理")
        self.drop = DropList(self.suffixes, allow_reorder=self.allow_reorder,
                             single=self.single)
        ll.addWidget(self.drop, 1)
        cols.addWidget(left_card, 5)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(14)
        cols.addWidget(right, 4)

        opt_card = Card()
        opt_card.layout().setSpacing(8)
        ol = opt_card.layout_()
        ot = QLabel("② 转换选项")
        ot.setObjectName("CardTitle")
        ol.addWidget(ot)
        self.add_options(ol)
        if ol.count() <= 1:   # 子页面没有额外选项时隐藏空卡
            opt_card.hide()
        rl.addWidget(opt_card)

        out_card, ol2 = self.card("③ 选择保存位置")
        self.out_picker = OutputDirPicker()
        ol2.addWidget(self.out_picker)
        # card() 把卡片加进了 body，需要挪到右栏
        self.body.removeWidget(out_card)
        rl.addWidget(out_card)
        rl.addStretch(1)

        run_card = Card()
        self.add_run_area(run_card.layout_())
        rl.addWidget(run_card)

    # ---- 子类扩展点 ----
    def add_options(self, lay: QVBoxLayout):
        pass

    def make_runner(self):
        raise NotImplementedError

    def extra_jobs_kwargs(self) -> dict:
        return {}

    # ---- 运行区 ----
    def add_run_area(self, lay: QVBoxLayout):
        row = QHBoxLayout()
        row.setSpacing(10)
        self.run_btn = primary_btn("开始转换", "play")
        self.run_btn.setFixedHeight(38)
        self.run_btn.clicked.connect(self._on_run)
        row.addWidget(self.run_btn)
        self._bind_run_shortcut()
        self.cancel_btn = ghost_btn("取消", "close")
        self.cancel_btn.setVisible(False)
        self.cancel_btn.clicked.connect(self._on_cancel)
        row.addWidget(self.cancel_btn)
        row.addStretch(1)
        self.open_out_btn = soft_btn("打开输出文件夹", "open")
        self.open_out_btn.setToolTip("转换完成后可点击，定位到最近输出的文件")
        self.open_out_btn.setEnabled(False)
        self.open_out_btn.clicked.connect(self._open_last)
        row.addWidget(self.open_out_btn)
        lay.addLayout(row)

        self.busy = BusyBar()
        lay.addWidget(self.busy)
        from PySide6.QtWidgets import QProgressBar
        self.batch_bar = QProgressBar()
        self.batch_bar.setRange(0, 100)
        self.batch_bar.setValue(0)
        self.batch_bar.setVisible(False)
        self.batch_bar.setFormat("已处理 %v / %m 个文件")
        lay.addWidget(self.batch_bar)
        self.status_label = QLabel("就绪 · 等待任务")
        self.status_label.setObjectName("HintLabel")
        self.status_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.status_label)

        # 最近一次输出快捷入口：显示上次输出的文件名，点击直达
        # （来自输出历史，重启后依然可用；本次转换完成后立即更新）
        self.last_out_lab = QLabel("")
        self.last_out_lab.setObjectName("HintLabel")
        self.last_out_lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.last_out_lab.linkActivated.connect(self._open_link)
        lay.addWidget(self.last_out_lab)

    def _open_link(self, link: str):
        if link == "#folder":
            self._open_last()
            return
        if link and os.path.exists(link):
            os.startfile(link)

    def _refresh_last_out(self):
        """从输出历史中找本工具最近一次成功输出的文件，展示为快捷入口"""
        try:
            from app.core import history as _hist
            from app.ui.theme import ThemeManager
            acc = ThemeManager.instance().pal["accent"]
            sub = ThemeManager.instance().pal["text_sub"]
            for it in _hist.load():
                if it.get("tool") == self.page_title and it.get("output"):
                    p = it["output"]
                    if os.path.exists(p):
                        name = os.path.basename(p)
                        self.last_output = p
                        self.last_out_lab.setText(
                            f'最近输出：<a href="{p}" style="color:{acc};">{name}</a>'
                            f'　<a href="#folder" style="color:{sub};">打开所在文件夹</a>')
                        self.open_out_btn.setEnabled(True)
                        return
        except Exception:
            pass
        self.last_out_lab.setText("")

    def showEvent(self, e):
        # 页面可能被后台预构建：显示时刷新最近输出入口
        super().showEvent(e)
        self._refresh_last_out()

    def _bind_run_shortcut(self):
        """Ctrl+Enter 快捷执行（输入框内回车不受影响）"""
        from PySide6.QtGui import QKeySequence, QShortcut
        sc = QShortcut(QKeySequence("Ctrl+Return"), self)
        sc.setContext(Qt.WidgetWithChildrenShortcut)
        sc.activated.connect(self._shortcut_run)

    def _shortcut_run(self):
        if hasattr(self, "run_btn") and self.run_btn.isEnabled():
            self.run_btn.click()

    def _open_last(self):
        import subprocess
        if self.last_output and os.path.exists(self.last_output):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self.last_output)])

    def _collect_jobs(self) -> list[dict]:
        if not self.drop.paths:
            raise converters.UserError("请先添加需要转换的文件")
        jobs = []
        kwargs = self.extra_jobs_kwargs()
        for src in self.drop.paths:
            out_dir = self.out_picker.get_dir(src)
            jobs.append(dict(src=src, out_dir=out_dir, **kwargs))
        return jobs

    def _on_run(self):
        try:
            jobs = self._collect_jobs()
        except converters.UserError as e:
            self.toast(str(e), "warn")
            return
        self.out_picker.persist()
        self.drop.reset_status()
        self._ok = self._fail = self._skip = 0
        self._results: dict = {}
        self._results = {}   # 记录每个文件的结果，完成后据此清理列表
        conflict = Config.get("output/conflict", "rename")
        if conflict == "auto":
            conflict = "rename"
        for j in jobs:
            j["conflict"] = conflict
        runner = self.make_runner()
        from app.core.converters.common import clear_renamed_events
        clear_renamed_events()
        try:
            self.run_btn.setEnabled(False)
            self.cancel_btn.setVisible(True)
            self.open_out_btn.setEnabled(False)
            if len(jobs) > 1:
                self.batch_bar.setRange(0, len(jobs))
                self.batch_bar.setValue(0)
                self.batch_bar.setVisible(True)
            else:
                self.busy.start()
            self.status_label.setText(f"正在转换 {len(jobs)} 个文件，请稍候…")
            self.worker = JobWorker(jobs, runner, self)
            self.worker.sig_start.connect(self._on_file_start)
            self.worker.sig_result.connect(self._on_file_result)
            self.worker.sig_done.connect(self._on_all_done)
            self.worker.start()
        except Exception as e:
            # 任何启动异常都必须恢复按钮，避免卡在“执行中”
            self._on_all_done()
            self.status_label.setText(f"任务启动失败：{e}")

    def _on_cancel(self):
        if self.worker and self.worker.isRunning():
            self.status_label.setText("正在等待当前文件完成，之后将停止…")
            self.worker.jobs = []

    def _on_file_start(self, i: int):
        self.drop.set_status(i, "working")
        if i < len(self.drop.paths):
            self.status_label.setText(
                f"({i + 1}/{len(self.drop.paths)}) 正在转换：{os.path.basename(self.drop.paths[i])}")

    def _on_file_result(self, i: int, status: str, msg: str, engine: str):
        self._results[i] = (status, msg)
        if self.batch_bar.isVisible():
            self.batch_bar.setValue(self.batch_bar.value() + 1)
        if status == "ok":
            self.drop.set_status(i, "ok")
            self.last_output = msg
            self._ok += 1
            from app.core import history as _hist
            src = self.drop.paths[i] if i < len(self.drop.paths) else ""
            _hist.record(self.page_title, src, msg)
        elif status == "skip":
            self.drop.set_status(i, "skip")
            self._skip += 1
        else:
            self.drop.set_status(i, "fail", msg)
            self._fail += 1

    def _on_all_done(self):
        self.run_btn.setEnabled(True)
        self.cancel_btn.setVisible(False)
        self.busy.stop()
        self.batch_bar.setVisible(False)
        # 清理列表：成功的文件移除（已出结果），失败/跳过的保留供查看与重试；
        # refresh 会重建行控件丢状态，清理后需按新索引回填状态
        kept = []   # (path, status, msg)
        removed = 0
        for i, p in enumerate(self.drop.paths):
            st, msg = self._results.get(i, ("fail", ""))
            if st == "ok":
                removed += 1
            else:
                kept.append((p, st, msg))
        if removed:
            self.drop.paths = [p for p, _, _ in kept]
            self.drop._refresh()
            self.drop.changed.emit()
            for j, (_p, st, msg) in enumerate(kept):
                self.drop.set_status(j, st, msg)
        tail = f"；已移除 {removed} 个成功文件" if removed else ""
        if not kept:
            tail = "，列表已清空" if removed else tail
        from app.core.converters.common import renamed_count
        if renamed_count():
            tail += f"；{renamed_count()} 个文件因重名自动改名"
        self.status_label.setText(
            f"完成：成功 {self._ok} 个，跳过 {self._skip} 个，失败 {self._fail} 个{tail}")
        if self._ok:
            Config.bump("stat/converted", self._ok)
            self.open_out_btn.setEnabled(bool(self.last_output))
            self._refresh_last_out()
            if Config.get_bool("output/open_after", False):
                self._open_last()
            from app.ui.widgets import beep_done
            beep_done()
            self.toast(f"转换完成：成功 {self._ok} 个", "success" if not self._fail else "info")
        elif self._fail:
            self.toast("转换失败，请查看文件列表中的错误信息", "error")
