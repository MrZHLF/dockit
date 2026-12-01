# -*- coding: utf-8 -*-
"""文本打乱：字符乱序 / 段落乱序 / 段落翻转 / 文字翻转，支持 Word 导入导出与实例。
用途：出打乱练习（古诗文排序题）、生成乱序文本素材等。"""
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel,
                               QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from app.core.config import Config
from app.core import text_disorder as T
from app.ui.widgets import (Card, FlowLayout, PageTemplate, copy_btn, flow_host,
                            ghost_btn, note_card,
                            primary_btn)

EXAMPLES = {
    "实例 · 古诗排序题": "春眠不觉晓，\n处处闻啼鸟。\n夜来风雨声，\n花落知多少。",
    "实例 · 古文句子": "学而时习之，不亦说乎？\n有朋自远方来，不亦乐乎？\n人不知而不愠，不亦君子乎？",
    "实例 · 现代文段落": "文档百宝箱是一款本地运行的效率工具箱，\n涵盖文档转换、图片处理、"
                     "学习辅助等 47 个工具，\n全部离线使用，数据不出电脑。",
    "实例 · 英文句子": "The quick brown fox jumps over the lazy dog.\n"
                   "Pack my box with five dozen liquor jugs.",
}


class TextDisorderPage(PageTemplate):
    def __init__(self):
        super().__init__("文本打乱", "随机打乱字符/段落、翻转段落与文字——出排序练习题的好帮手（支持 Word 导入导出）",
                         max_width=1400)
        self._last_used = ""

        # ---------- 操作说明行 ----------
        c_ops = Card()
        lo = c_ops.layout()
        lo.setContentsMargins(12, 10, 12, 10)
        t = QLabel("操作（作用于原文，结果写入右侧）")
        t.setObjectName("CardTitle")
        lo.addWidget(t)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.chk_ends = QCheckBox("打乱字符时保留首尾字")
        self.chk_ends.setToolTip("保留每段第一个和最后一个字，乱序但略有可读线索")
        row.addWidget(self.chk_ends)
        self.chk_join = QCheckBox("结果合并为一段")
        self.chk_join.setToolTip("把多段结果合并成一段（去换行）")
        row.addWidget(self.chk_join)
        row.addStretch(1)
        self.stat_label = QLabel("")
        self.stat_label.setObjectName("HintLabel")
        row.addWidget(self.stat_label)
        lo.addLayout(row)
        op_row = FlowLayout(hspace=6, vspace=6)   # 六个按钮，窄窗口自动换行
        self.btn_chars = primary_btn("打乱字符", "refresh")
        op_row.addWidget(self.btn_chars)
        self.btn_paras = primary_btn("打乱段落", "refresh")
        op_row.addWidget(self.btn_paras)
        self.btn_rev_p = ghost_btn("翻转段落", "swap")
        op_row.addWidget(self.btn_rev_p)
        self.btn_rev_c = ghost_btn("翻转文字", "swap")
        op_row.addWidget(self.btn_rev_c)
        self.btn_combo = primary_btn("🎲 随机组合", "play")
        self.btn_combo.setToolTip("随机施加 1~3 种操作，效果更乱")
        op_row.addWidget(self.btn_combo)
        self.btn_to_src = ghost_btn("结果回填原文", "refresh")
        self.btn_to_src.setToolTip("把当前结果作为新的原文，可连续多种打乱")
        op_row.addWidget(self.btn_to_src)
        lo.addWidget(flow_host(op_row))
        self.body.addWidget(c_ops)

        # ---------- 双栏：原文 / 结果 ----------
        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        c_src = Card()
        l1 = c_src.layout()
        head1 = FlowLayout(hspace=6, vspace=4)   # 头部控件多，窄窗口自动换行
        t1 = QLabel("① 原文")
        t1.setObjectName("CardTitle")
        head1.addWidget(t1)
        self.example_combo = QComboBox()
        for k in EXAMPLES:
            self.example_combo.addItem(k)
        head1.addWidget(self.example_combo)
        load_btn = primary_btn("加载实例", "open")
        load_btn.clicked.connect(self._load_example)
        head1.addWidget(load_btn)
        self.import_btn = ghost_btn("导入 Word/TXT", "open")
        self.import_btn.clicked.connect(self._import_file)
        head1.addWidget(self.import_btn)
        clear_btn = ghost_btn("清空", "clear")
        clear_btn.clicked.connect(lambda: (self.src_edit.clear(), self._update_stats()))
        head1.addWidget(clear_btn)
        l1.addWidget(flow_host(head1))
        self.src_edit = QPlainTextEdit()
        self.src_edit.setPlaceholderText("输入或粘贴文本（每行一段）…\n"
                                         "也可点击右上角「导入 Word/TXT」或「加载实例」")
        self.src_edit.setMinimumHeight(260)
        l1.addWidget(self.src_edit, 1)
        cols.addWidget(c_src, 5)

        c_res = Card()
        l2 = c_res.layout()
        head2 = FlowLayout(hspace=6, vspace=4)
        t2 = QLabel("② 结果")
        t2.setObjectName("CardTitle")
        head2.addWidget(t2)
        self.save_docx_btn = primary_btn("保存为 Word", "save")
        self.save_docx_btn.clicked.connect(self._save_docx)
        head2.addWidget(self.save_docx_btn)
        self.save_txt_btn = ghost_btn("保存为 TXT", "save")
        self.save_txt_btn.clicked.connect(self._save_txt)
        head2.addWidget(self.save_txt_btn)
        head2.addWidget(copy_btn(lambda: self.res_edit.toPlainText(), self.toast, "复制结果"))
        clear2 = ghost_btn("清空", "clear")
        clear2.clicked.connect(lambda: self.res_edit.clear())
        head2.addWidget(clear2)
        l2.addWidget(flow_host(head2))
        self.res_edit = QPlainTextEdit()
        self.res_edit.setPlaceholderText("打乱结果显示在这里…\n"
                                         "可保存为 Word / TXT，或复制后粘贴到别处")
        self.res_edit.setMinimumHeight(260)
        self.res_edit.setTextInteractionFlags(Qt.TextSelectableByMouse)
        l2.addWidget(self.res_edit, 1)
        cols.addWidget(c_res, 5)

        note_card(self.body, ["打乱字符：每段内字符随机重排（可选保留首尾字）；"
                              "打乱/翻转段落：整段调序。适合制作古诗文排序题、乱序还原练习。",
                              "导入 Word 会读取全部段落；保存 Word 使用微软雅黑 12 磅、1.5 倍行距。"])

        # ---------- 信号 ----------
        self.btn_chars.clicked.connect(self._op_chars)
        self.btn_paras.clicked.connect(self._op_paras)
        self.btn_rev_p.clicked.connect(self._op_rev_paras)
        self.btn_rev_c.clicked.connect(self._op_rev_chars)
        self.btn_combo.clicked.connect(self._op_combo)
        self.btn_to_src.clicked.connect(self._result_to_src)
        self.example_combo.currentTextChanged.connect(self._load_example)
        self.src_edit.textChanged.connect(self._update_stats)
        self._update_stats()

    # ---------------- 工具 ----------------
    def _source(self) -> str:
        return self.src_edit.toPlainText()

    def _write_result(self, text: str, used: str = ""):
        if self.chk_join.isChecked():
            text = text.replace("\n", "")
        self.res_edit.setPlainText(text)
        self._last_used = used or used
        if used:
            self.res_edit.setPlaceholderText(f"本次使用：{' + '.join(used)}")
        self._update_stats()

    def _update_stats(self):
        src = self._source()
        paras = [p for p in src.split("\n") if p.strip()]
        chars = len(src.replace("\n", "").replace(" ", ""))
        self.stat_label.setText(f"{len(paras)} 段 · {chars} 字")

    def _require_source(self) -> bool:
        if not self._source().strip():
            self.toast("请先输入原文，或加载实例 / 导入 Word", "warn")
            return False
        return True

    # ---------------- 操作 ----------------
    def _op_chars(self):
        if not self._require_source():
            return
        self._write_result(T.shuffle_chars(self._source(),
                                           keep_ends=self.chk_ends.isChecked()),
                           ["打乱字符"])

    def _op_paras(self):
        if not self._require_source():
            return
        self._write_result(T.shuffle_paragraphs(self._source()), ["打乱段落"])

    def _op_rev_paras(self):
        if not self._require_source():
            return
        self._write_result(T.reverse_paragraphs(self._source()), ["翻转段落"])

    def _op_rev_chars(self):
        if not self._require_source():
            return
        self._write_result(T.reverse_chars(self._source()), ["翻转文字"])

    def _op_combo(self):
        if not self._require_source():
            return
        result, used = T.random_combo(self._source())
        self._write_result(result, used)
        self.toast("随机组合：" + " + ".join(used), "info")

    def _result_to_src(self):
        res = self.res_edit.toPlainText()
        if not res.strip():
            self.toast("结果为空", "warn")
            return
        self.src_edit.setPlainText(res)
        self.res_edit.clear()
        self.toast("结果已回填原文，可继续施加其他打乱", "info")

    # ---------------- 实例 / 导入 ----------------
    def _load_example(self):
        key = self.example_combo.currentText()
        self.src_edit.setPlainText(EXAMPLES.get(key, ""))

    def _import_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self.window(), "导入 Word / TXT",
            str(Config.get("output/last_dir", "") or ""),
            "文档 (*.docx *.txt);;Word 文档 (*.docx);;文本文件 (*.txt)")
        if not path:
            return
        try:
            if path.lower().endswith(".docx"):
                text = T.import_docx(path)
            else:
                text = open(path, encoding="utf-8", errors="replace").read()
        except T.DisorderError as e:
            self.toast(str(e), "error")
            return
        except OSError as e:
            self.toast(f"读取失败：{e}", "error")
            return
        self.src_edit.setPlainText(text)
        self.toast(f"已导入：{os.path.basename(path)}", "success")

    # ---------------- 保存 ----------------
    def _save_path(self, name: str, ext: str) -> str:
        path, _ = QFileDialog.getSaveFileName(
            self.window(), f"保存{name}", os.path.join(
                str(Config.get("output/last_dir", "") or
                    os.path.expanduser("~/Documents")), name + ext),
            f"{name} (*{ext})")
        return path

    def _save_docx(self):
        res = self.res_edit.toPlainText()
        if not res.strip():
            self.toast("结果为空，请先执行打乱操作", "warn")
            return
        path = self._save_path("文本打乱结果", ".docx")
        if not path:
            return
        try:
            T.export_docx(res, path)
        except T.DisorderError as e:
            self.toast(str(e), "error")
            return
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        self.toast(f"已保存：{os.path.basename(path)}", "success")

    def _save_txt(self):
        res = self.res_edit.toPlainText()
        if not res.strip():
            self.toast("结果为空，请先执行打乱操作", "warn")
            return
        path = self._save_path("文本打乱结果", ".txt")
        if not path:
            return
        open(path, "w", encoding="utf-8").write(res)
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        self.toast(f"已保存：{os.path.basename(path)}", "success")
