# -*- coding: utf-8 -*-
"""接口调试通用组件：键值对表格编辑器（Params / Headers / 表单字段通用）"""
import os

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QToolButton, QVBoxLayout, QWidget)

from app.ui.theme import ThemeManager


class KVEditor(QWidget):
    """键值对行编辑器：[启用] [键] [值(或文件路径)] [×]
    file_mode=True 时值行附带「选择文件」按钮，行类型可为 文本/文件（multipart form-data）。
    """
    changed = Signal()

    def __init__(self, parent=None, file_mode: bool = False,
                 key_hint: str = "键", value_hint: str = "值"):
        super().__init__(parent)
        self.file_mode = file_mode
        self._rows: list[dict] = []
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(4)
        self._key_hint = key_hint
        self._value_hint = value_hint
        self.add_row()

    # ---------------- 行管理 ----------------
    def add_row(self, key: str = "", value: str = "", enabled: bool = True,
                is_file: bool = False):
        row = QWidget()
        h = QHBoxLayout(row)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(4)
        cb = QCheckBox()
        cb.setChecked(enabled)
        cb.setToolTip("启用/禁用该条目")
        k_edit = QLineEdit(key)
        k_edit.setPlaceholderText(self._key_hint)
        k_edit.setStyleSheet(MONO)
        v_edit = QLineEdit(value)
        v_edit.setStyleSheet(MONO)
        if self.file_mode:
            v_edit.setPlaceholderText("文本值，或选择文件路径")
        else:
            v_edit.setPlaceholderText(self._value_hint)
        type_btn = None
        pick = None
        if self.file_mode:
            type_btn = QPushButton("文本")
            type_btn.setCheckable(True)
            type_btn.setFixedWidth(44)
            type_btn.setToolTip("切换 文本/文件 类型")
            pick = QToolButton()
            pick.setText("…")
            pick.setFixedWidth(24)
            pick.setVisible(False)
            pick.setToolTip("选择文件")
        del_btn = QToolButton()
        del_btn.setText("×")
        del_btn.setFixedSize(20, 20)
        del_btn.setStyleSheet("QToolButton{color:#9AA3B2;border:none;font-weight:700;}"
                              "QToolButton:hover{color:#E5484D;}")

        h.addWidget(cb)
        h.addWidget(k_edit, 2)
        if type_btn:
            h.addWidget(type_btn)
        h.addWidget(v_edit, 3)
        if pick:
            h.addWidget(pick)
        h.addWidget(del_btn)

        row_data = {"widget": row, "cb": cb, "key": k_edit, "value": v_edit,
                    "type": type_btn, "path": value if is_file and value else "",
                    "pick": pick, "del": del_btn, "is_file": is_file}
        self._rows.append(row_data)

        def on_type(toggled):
            is_file_now = toggled
            if is_file_now and not os.path.exists(v_edit.text()):
                v_edit.setPlaceholderText("选择文件路径…")
            row_data["is_file"] = is_file_now
            self.changed.emit()
        if type_btn:
            type_btn.toggled.connect(on_type)

        def pick_file():
            path, _ = QFileDialog.getOpenFileName(self.window(), "选择文件")
            if path:
                v_edit.setText(path)
                row_data["is_file"] = True
                if type_btn:
                    type_btn.setChecked(True)
                self.changed.emit()
        if pick:
            pick.clicked.connect(pick_file)

        cb.toggled.connect(lambda _t: self.changed.emit())
        k_edit.textChanged.connect(lambda _t: self.changed.emit())
        v_edit.textChanged.connect(lambda _t: self.changed.emit())

        def remove_row():
            if len(self._rows) > 1:
                self._remove_row(row_data)
            else:
                # 最后一行清空而不是删除
                cb.setChecked(True)
                k_edit.setText("")
                v_edit.setText("")
            self.changed.emit()
        del_btn.clicked.connect(remove_row)
        self._lay.addWidget(row)
        self.changed.emit()
        return row_data

    def _remove_row(self, row_data: dict):
        row_data["widget"].setParent(None)
        row_data["widget"].deleteLater()
        if row_data in self._rows:
            self._rows.remove(row_data)

    def set_rows(self, pairs: list, replace: bool = True):
        """批量填充。pairs: [(k, v)] 或 [(k, v, is_file)]"""
        if replace:
            for rd in list(self._rows):
                self._remove_row(rd)
        for pair in pairs:
            k, v = pair[0], pair[1]
            is_file = pair[2] if len(pair) > 2 else False
            rd = self.add_row(k, v, True, is_file)
            rd["value"].setText(v)
        self.changed.emit()

    def enabled_rows(self) -> list[tuple[str, str, bool]]:
        """返回启用的 (键, 值, 是否文件) 列表"""
        out = []
        for rd in self._rows:
            if not rd["cb"].isChecked():
                continue
            k = rd["key"].text().strip()
            if not k:
                continue
            out.append((k, rd["value"].text(), rd["is_file"]))
        return out

    def clear(self):
        for rd in list(self._rows):
            self._remove_row(rd)
        self.add_row()

    # ---------------- 快捷预设 ----------------
    def add_preset(self, key: str, value: str):
        rd = self.add_row(key, value, True)
        return rd


MONO = 'font-family:Consolas,monospace;font-size:12.5px;'
