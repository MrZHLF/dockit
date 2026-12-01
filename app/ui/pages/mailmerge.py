# -*- coding: utf-8 -*-
"""邮件合并：Word 模板（{{字段}}）+ Excel 数据 → 批量生成文档（python-docx，免装 Word）"""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget)

from app.core import converters
from app.core.config import Config
from app.core.converters.mailmerge import read_data_sheet
from app.ui.widgets import (BusyBar, Card, DropList, OutputDirPicker, PageTemplate,
                            ghost_btn, note_card, primary_btn)
from app.ui.worker import JobWorker


class MailMergePage(PageTemplate):
    def __init__(self):
        super().__init__("邮件合并", "Word 模板 + Excel 名单 → 批量生成通知 / 合同 / 奖状 / 证书",
                         max_width=1400)
        self.worker = None
        self.last_output = ""

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---- 左：模板与数据 ----
        left_card, l1 = self.card("① 模板与数据")
        t = QLabel("Word 模板（.docx，字段写 {{字段名}}）")
        t.setObjectName("CardDesc")
        l1.addWidget(t)
        self.tpl_drop = DropList([".docx"], single=True,
                                 hint="拖入 Word 模板，如：录取通知书.docx")
        l1.addWidget(self.tpl_drop, 1)
        t2 = QLabel("Excel 数据（.xlsx，第一行为字段名）")
        t2.setObjectName("CardDesc")
        l1.addWidget(t2)
        self.data_drop = DropList([".xlsx"], single=True,
                                  hint="拖入 Excel 名单，如：名单.xlsx")
        l1.addWidget(self.data_drop, 1)
        self.data_info = QLabel("添加 Excel 后这里显示识别到的字段与行数")
        self.data_info.setObjectName("HintLabel")
        self.data_info.setWordWrap(True)
        l1.addWidget(self.data_info)
        self.data_drop.changed.connect(self._sync_data_info)
        cols.addWidget(left_card, 5)

        # ---- 右：选项与执行 ----
        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(14)
        cols.addWidget(right, 4)

        c2 = Card()
        l2 = c2.layout()
        t3 = QLabel("② 输出设置")
        t3.setObjectName("CardTitle")
        l2.addWidget(t3)
        row = QHBoxLayout()
        lab = QLabel("文件名字段")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("用某字段命名文件，如：姓名（留空则按序号）")
        row.addWidget(self.name_edit, 1)
        l2.addLayout(row)
        d = QLabel("保存位置")
        d.setObjectName("CardDesc")
        l2.addWidget(d)
        self.out_picker = OutputDirPicker()
        l2.addWidget(self.out_picker)
        rl.addWidget(c2)

        c3 = Card()
        l3 = c3.layout()
        run_row = QHBoxLayout()
        self.run_btn = primary_btn("开始批量生成", "play")
        self.run_btn.setFixedHeight(38)
        self.run_btn.setToolTip("按 Excel 逐行生成文档（快捷键 Ctrl+Enter）")
        run_row.addWidget(self.run_btn)
        run_row.addStretch(1)
        self.open_btn = ghost_btn("打开输出文件夹", "open")
        self.open_btn.setEnabled(False)
        run_row.addWidget(self.open_btn)
        l3.addLayout(run_row)
        self.busy = BusyBar()
        l3.addWidget(self.busy)
        self.status = QLabel("就绪 · 模板里写 {{字段名}}，生成时自动替换成 Excel 对应的值")
        self.status.setObjectName("HintLabel")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
        l3.addWidget(self.status)
        rl.addWidget(c3)
        note_card(rl, ["模板示例：亲爱的 {{姓名}} 同学，你在 {{班级}} 的期末成绩为 {{分数}} 分。",
                       "字段名必须与 Excel 第一行一致；支持正文与表格内替换。"])

        self.run_btn.clicked.connect(self._run)
        self.open_btn.clicked.connect(self._open_out)
        from PySide6.QtGui import QKeySequence, QShortcut
        sc = QShortcut(QKeySequence("Ctrl+Return"), self)
        sc.setContext(Qt.WidgetWithChildrenShortcut)
        sc.activated.connect(self._shortcut_run)

    # ---------------- 交互 ----------------
    def _sync_data_info(self):
        if not self.data_drop.paths:
            self.data_info.setText("添加 Excel 后这里显示识别到的字段与行数")
            return
        try:
            headers, records = read_data_sheet(self.data_drop.paths[0])
            self.data_info.setText(
                f"识别到 {len(headers)} 个字段（{'、'.join(headers[:8])}"
                f"{'…' if len(headers) > 8 else ''}），共 {len(records)} 行数据")
        except converters.UserError as e:
            self.data_info.setText(str(e))

    def _shortcut_run(self):
        if self.run_btn.isEnabled():
            self.run_btn.click()

    def _open_out(self):
        import subprocess
        if self.last_output and os.path.exists(self.last_output):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self.last_output)])

    # ---------------- 执行 ----------------
    def _run(self):
        if not self.tpl_drop.paths:
            self.toast("请先添加 Word 模板（.docx）", "warn")
            return
        if not self.data_drop.paths:
            self.toast("请先添加 Excel 数据表（.xlsx）", "warn")
            return
        try:
            out_dir = self.out_picker.get_dir(self.data_drop.paths[0])
        except converters.UserError as e:
            self.toast(str(e), "warn")
            return
        self.out_picker.persist()
        self.run_btn.setEnabled(False)
        self.busy.start()
        self.status.setText("正在批量生成文档…")
        jobs = [(self.tpl_drop.paths[0], self.data_drop.paths[0],
                 self.name_edit.text().strip())]

        def runner(job):
            made, msg = converters.mail_merge(job[0], job[1], out_dir, job[2],
                                              Config.get("output/conflict", "rename"))
            return msg, f"python-docx"

        try:
            self.worker = JobWorker(jobs, runner, self)
            self.worker.sig_result.connect(self._on_result)
            self.worker.sig_done.connect(self._done)
            self.worker.start()
        except Exception as e:
            self._done()
            self.status.setText(f"任务启动失败：{e}")

    def _on_result(self, i, status, msg, engine):
        if status == "ok":
            self.last_output = self.out_picker.dir_edit.text() or ""
            self.status.setText("批量生成完成：" + msg)
        else:
            self.status.setText("生成失败：" + msg)

    def _done(self):
        self.run_btn.setEnabled(True)
        self.busy.stop()
        ok = self.status.text().startswith("批量生成完成")
        if ok:
            Config.bump("stat/converted", 1)
            self.open_btn.setEnabled(True)
            from app.core import history as _hist
            out_dir = self.out_picker.dir_edit.text().strip()
            _hist.record("邮件合并",
                         self.data_drop.paths[0] if self.data_drop.paths else "",
                         out_dir)
            from app.ui.widgets import beep_done
            beep_done()
            self.tpl_drop.clear()
            self.data_drop.clear()
            self.toast("批量生成完成，模板与数据列表已清空", "success")
        else:
            self.toast("生成失败，请检查模板与数据格式", "error")
