# -*- coding: utf-8 -*-
"""输出历史：跨会话记录每次成功任务的输出文件，一键打开/定位/清空"""
import os
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QTreeWidget,
                               QTreeWidgetItem, QVBoxLayout, QWidget)

from app.core import history
from app.ui.widgets import Card, PageTemplate, ghost_btn, note_card


class HistoryPage(PageTemplate):
    def __init__(self):
        super().__init__("输出历史", "每次成功转换/导出的输出文件都在这里，换一天也能找到",
                         max_width=1400)
        c = Card()
        l = c.layout()
        row = QHBoxLayout()
        self.filter_edit = QLineEdit()
        self.filter_edit.setPlaceholderText("按文件名 / 工具名过滤…")
        self.filter_edit.textChanged.connect(lambda _t: self._reload())
        row.addWidget(self.filter_edit, 1)
        self.open_btn = ghost_btn("打开所在文件夹", "open")
        self.open_btn.setEnabled(False)
        row.addWidget(self.open_btn)
        self.open_file_btn = ghost_btn("打开文件", "open")
        self.open_file_btn.setEnabled(False)
        row.addWidget(self.open_file_btn)
        clear_btn = ghost_btn("清空历史", "clear")
        row.addWidget(clear_btn)
        l.addLayout(row)
        self.tree = QTreeWidget()
        self.tree.setColumnCount(3)
        self.tree.setHeaderLabels(["时间", "工具", "输出文件"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.tree.setColumnWidth(0, 130)
        self.tree.setColumnWidth(1, 150)
        self.tree.itemSelectionChanged.connect(self._sync_btns)
        l.addWidget(self.tree, 1)
        from app.ui.widgets import EmptyState
        self.empty = EmptyState("还没有输出记录", [
            "转换、导出成功的文件都会自动记录在这里",
            "换一天也能按文件名或工具名快速找回",
        ], icon="🗃")
        self.empty.setVisible(False)
        l.addWidget(self.empty, 1)
        self.body.addWidget(c, 1)
        note_card(self.body, ["历史只记录本机路径，保存在本机（不上传）；最多保留 500 条。"])
        self.open_btn.clicked.connect(lambda: self._open(False))
        self.open_file_btn.clicked.connect(lambda: self._open(True))
        clear_btn.clicked.connect(self._clear)
        self._reload()

    def showEvent(self, e):
        # 页面可能在启动后被后台预构建，数据是旧的：每次显示都重新加载，
        # 保证其它页面刚生成的记录立刻可见
        super().showEvent(e)
        self._reload()

    def _reload(self):
        q = self.filter_edit.text().strip().lower()
        self.tree.clear()
        items = history.load()
        n = 0
        for it in items:
            if q and q not in it["output"].lower() and q not in it["tool"].lower():
                continue
            ts = time.strftime("%m-%d %H:%M", time.localtime(it["time"]))
            node = QTreeWidgetItem([ts, it["tool"], it["output"]])
            node.setData(0, Qt.UserRole, it["output"])
            node.setToolTip(2, it["output"])
            self.tree.addTopLevelItem(node)
            n += 1
        # 空态引导：区分「还没有记录」与「没匹配到过滤条件」
        if n == 0:
            if items and q:
                self.empty.set_text("没有匹配的输出记录", [f"换个关键词试试（当前过滤：{q}）"])
            else:
                self.empty.set_text("还没有输出记录", [
                    "转换、导出成功的文件都会自动记录在这里",
                    "换一天也能按文件名或工具名快速找回"])
        self.tree.setVisible(n > 0)
        self.empty.setVisible(n == 0)
        self._sync_btns()

    def _selected_outputs(self) -> list:
        return [it.data(0, Qt.UserRole) for it in self.tree.selectedItems()]

    def _sync_btns(self):
        has = bool(self._selected_outputs())
        self.open_btn.setEnabled(has)
        self.open_file_btn.setEnabled(has)

    def _open(self, open_file: bool):
        import subprocess
        outs = [p for p in self._selected_outputs() if p and os.path.exists(p)]
        for p in outs[:3]:
            if open_file:
                subprocess.Popen(["explorer", p])
            else:
                subprocess.Popen(["explorer", "/select,", os.path.normpath(p)])

    def _clear(self):
        from PySide6.QtWidgets import QMessageBox
        r = QMessageBox.question(
            self.window(), "清空历史", "确定清空全部输出历史？此操作不可恢复。")
        if r != QMessageBox.StandardButton.Yes:
            return
        history.clear()
        self._reload()
        self.toast("历史已清空", "info")
