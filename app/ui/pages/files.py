# -*- coding: utf-8 -*-
"""文件批量工具：批量重命名 / Word 批量替换文字"""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPlainTextEdit, QPushButton, QSpinBox,
                               QTabWidget, QVBoxLayout, QWidget)

from app.core import converters
from app.core.config import Config
from app.ui.pages.convert_base import ConvertPageBase
from app.ui.widgets import (BusyBar, Card, DropList, OutputDirPicker, PageTemplate,
                            ghost_btn, primary_btn)
from app.ui.worker import JobWorker


# ================================================================ 批量重命名

class BatchRenamePage(PageTemplate):
    def __init__(self):
        super().__init__("批量重命名", "按规则批量重命名文件：编号、前后缀、查找替换、大小写，先预览再执行")
        self.plan: list[tuple[str, str]] = []

        c1, l1 = self.card("① 添加文件", "支持任意类型文件，也可拖入整个文件夹")
        self.drop = DropList(["*"], hint="将文件或文件夹拖拽到此处")
        l1.addWidget(self.drop)

        c2, l2 = self.card("② 重命名规则")
        row = QHBoxLayout()
        lab = QLabel("方式")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.mode = QComboBox()
        self.mode.addItems(["编号 + 前后缀", "查找替换", "大小写转换"])
        row.addWidget(self.mode, 1)
        l2.addLayout(row)

        # 方式一：编号
        self.tpl_box = QWidget()
        tl = QHBoxLayout(self.tpl_box)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.addWidget(QLabel("前缀"))
        self.prefix = QLineEdit()
        self.prefix.setPlaceholderText("如：合同_")
        self.prefix.setMaximumWidth(140)
        tl.addWidget(self.prefix)
        tl.addWidget(QLabel("后缀"))
        self.suffix = QLineEdit()
        self.suffix.setPlaceholderText("如：_2026")
        self.suffix.setMaximumWidth(140)
        tl.addWidget(self.suffix)
        tl.addWidget(QLabel("起始编号"))
        self.start = QSpinBox()
        self.start.setRange(0, 999999)
        self.start.setValue(1)
        tl.addWidget(self.start)
        tl.addWidget(QLabel("位数"))
        self.digits = QSpinBox()
        self.digits.setRange(1, 8)
        self.digits.setValue(3)
        tl.addWidget(self.digits)
        self.keep_name = QCheckBox("保留原文件名")
        self.keep_name.setChecked(True)
        tl.addWidget(self.keep_name)
        tl.addStretch(1)
        l2.addWidget(self.tpl_box)

        # 方式二：查找替换
        self.fr_box = QWidget()
        fl = QHBoxLayout(self.fr_box)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.addWidget(QLabel("查找"))
        self.find_edit = QLineEdit()
        self.find_edit.setPlaceholderText("原文件名中要替换的文字")
        fl.addWidget(self.find_edit, 1)
        fl.addWidget(QLabel("替换为"))
        self.replace_edit = QLineEdit()
        self.replace_edit.setPlaceholderText("留空即删除该文字")
        fl.addWidget(self.replace_edit, 1)
        l2.addWidget(self.fr_box)

        # 方式三：大小写
        self.case_box = QWidget()
        cl = QHBoxLayout(self.case_box)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.addWidget(QLabel("目标"))
        self.case_mode = QComboBox()
        self.case_mode.addItems(["全部小写", "全部大写", "首字母大写"])
        cl.addWidget(self.case_mode)
        cl.addWidget(QLabel("扩展名"))
        self.new_ext = QLineEdit()
        self.new_ext.setPlaceholderText("可选：统一改为如 .pdf")
        cl.addWidget(self.new_ext)
        cl.addStretch(1)
        l2.addWidget(self.case_box)

        self.mode.currentIndexChanged.connect(self._sync_mode)
        self._sync_mode(0)

        c3, l3 = self.card("③ 预览与执行", "确认无误后点击执行；重命名不可自动撤销，请谨慎操作")
        preview_holder = QWidget()
        preview_holder.setLayout(DropListPreview())
        self.preview_list = preview_holder.layout()
        l3.addWidget(preview_holder)
        btns = QHBoxLayout()
        self.preview_btn = ghost_btn("生成预览", "eye")
        self.preview_btn.clicked.connect(self._preview)
        btns.addWidget(self.preview_btn)
        self.apply_btn = primary_btn("执行重命名", "check")
        self.apply_btn.setEnabled(False)
        self.apply_btn.clicked.connect(self._apply)
        btns.addWidget(self.apply_btn)
        btns.addStretch(1)
        self.status = QLabel("就绪")
        self.status.setObjectName("HintLabel")
        btns.addWidget(self.status)
        l3.addLayout(btns)
        self.body.addStretch(1)

        for w in (self.prefix, self.suffix, self.start, self.digits,
                  self.keep_name, self.find_edit, self.replace_edit, self.case_mode,
                  self.new_ext):
            if hasattr(w, "textChanged"):
                w.textChanged.connect(self._invalidate)
            elif hasattr(w, "valueChanged"):
                w.valueChanged.connect(self._invalidate)
            elif hasattr(w, "currentIndexChanged"):
                w.currentIndexChanged.connect(self._invalidate)
            else:
                w.toggled.connect(self._invalidate)
        self.drop.changed.connect(self._invalidate)

    def _sync_mode(self, i):
        self.tpl_box.setVisible(i == 0)
        self.fr_box.setVisible(i == 1)
        self.case_box.setVisible(i == 2)

    def _invalidate(self, *_):
        self.apply_btn.setEnabled(False)
        self.preview_list.load([])
        self.status.setText("规则已修改，请重新生成预览")

    def _params(self) -> dict:
        i = self.mode.currentIndex()
        p = {"mode": ["template", "findreplace", "case"][i]}
        if i == 0:
            p.update(prefix=self.prefix.text(), suffix=self.suffix.text(),
                     start=self.start.value(), digits=self.digits.value(),
                     keep_name=self.keep_name.isChecked())
        elif i == 1:
            p.update(find=self.find_edit.text(), replace=self.replace_edit.text())
        else:
            p.update(case_mode=["lower", "upper", "capitalize"][self.case_mode.currentIndex()],
                     new_ext=self.new_ext.text().strip())
        return p

    def _preview(self):
        if not self.drop.paths:
            self.toast("请先添加文件", "warn")
            return
        try:
            self.plan = converters.batch_rename(self.drop.paths, self._params())
        except converters.UserError as e:
            self.toast(str(e), "warn")
            return
        self.preview_list.load(self.plan)
        self.apply_btn.setEnabled(bool(self.plan))
        self.status.setText(f"预览：{len(self.plan)} 个文件将被重命名")

    def _apply(self):
        if not self.plan:
            return
        plan = list(self.plan)
        r = QMessageBox.question(self.window(), "确认重命名",
                                 f"将对 {len(plan)} 个文件执行重命名，确定继续？")
        if r != QMessageBox.StandardButton.Yes:
            return
        try:
            ok, msg = converters.apply_rename(plan)
            self.status.setText(msg + " · 完成")
            self.toast(msg, "success")
            Config.bump("stat/converted", ok)
            mapping = {os.path.normpath(o): n for o, n in plan}
            self.drop.paths = [mapping.get(os.path.normpath(p), p) for p in self.drop.paths]
            self.drop._refresh()
            self.plan = []
            self.preview_list.load([])
            self.apply_btn.setEnabled(False)
        except Exception as e:
            self.toast(f"执行出错：{e}", "error")


class DropListPreview(QVBoxLayout):
    """重命名预览列表（旧名 → 新名）"""

    def __init__(self):
        super().__init__()
        from PySide6.QtWidgets import QListWidget
        self.list = QListWidget()
        self.list.setFixedHeight(180)
        self.list.setStyleSheet(
            "QListWidget{background:transparent;border:none;}"
            "QListWidget::item{padding:4px 6px;border-bottom:1px solid rgba(128,128,128,40);}")
        self.addWidget(self.list)

    def load(self, plan: list[tuple[str, str]]):
        from PySide6.QtWidgets import QListWidgetItem
        self.list.clear()
        for old, new in plan[:300]:
            item = QListWidgetItem(f"{os.path.basename(old)}   →   {os.path.basename(new)}")
            self.list.addItem(item)
        if len(plan) > 300:
            self.list.addItem(f"… 共 {len(plan)} 项")


# ================================================================ Word 批量替换

class WordReplacePage(ConvertPageBase):
    page_id = "docxreplace"
    suffixes = [".docx"]
    file_title = "Word 文档"
    hint_text = "添加要处理的 .docx 文档，替换在原文件上直接保存（默认自动备份）"

    def __init__(self):
        super().__init__("Word 批量替换文字", "在多个 Word 文档中批量查找替换文本，支持页眉页脚，自动备份原文件")
        self.run_btn.setText("开始替换")

    def add_options(self, lay):
        c = Card()
        l = c.layout_()
        t = QLabel("替换规则（每行一条：旧文本 => 新文本）")
        t.setObjectName("CardTitle")
        l.addWidget(t)
        self.pairs_edit = QPlainTextEdit()
        self.pairs_edit.setPlaceholderText(
            "例如：\n2025年 => 2026年\n某某公司 => 新公司名称\n drafting => 起草")
        self.pairs_edit.setFixedHeight(96)
        l.addWidget(self.pairs_edit)
        opts = QHBoxLayout()
        self.headers_box = QCheckBox("同时替换页眉页脚")
        opts.addWidget(self.headers_box)
        self.backup_box = QCheckBox("修改前备份原文件（_备份 文件夹）")
        self.backup_box.setChecked(True)
        opts.addWidget(self.backup_box)
        opts.addStretch(1)
        l.addLayout(opts)
        lay.addWidget(c)

    def extra_jobs_kwargs(self) -> dict:
        pairs = []
        for line in self.pairs_edit.toPlainText().splitlines():
            if "=>" in line:
                old, _, new = line.partition("=>")
                old, new = old.strip(), new.strip()
                if old:
                    pairs.append((old, new))
        return {"pairs": pairs, "include_headers": self.headers_box.isChecked(),
                "backup": self.backup_box.isChecked()}

    def make_runner(self):
        def run(job):
            backup_dir = ""
            if job.get("backup"):
                backup_dir = os.path.join(job["out_dir"], "_备份")
            return converters.docx_replace_text(job["src"], job["pairs"],
                                                job.get("include_headers", False), backup_dir)
        return run
