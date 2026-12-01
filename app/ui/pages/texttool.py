# -*- coding: utf-8 -*-
"""文本工具：编解码 / 哈希 / 清洗 / 统计"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QTabWidget, QVBoxLayout,
                               QWidget)

from app.core import textutils as tu
from app.ui.widgets import (Card, PageTemplate, copy_btn, ghost_btn, primary_btn,
                            sample_btn)


class TextPage(PageTemplate):
    def __init__(self):
        super().__init__("文本工具", "编解码、哈希、清洗、简繁转换、命名风格转换与统计，全部本地处理", max_width=1400)
        self.tabs = QTabWidget()
        self.body.addWidget(self.tabs, 1)
        self.tabs.addTab(self._tab_codec(), "编解码")
        self.tabs.addTab(self._tab_hash(), "哈希摘要")
        self.tabs.addTab(self._tab_clean(), "文本清洗")
        self.tabs.addTab(self._tab_case(), "大小写与命名")
        self.tabs.addTab(self._tab_zh(), "中文处理")
        self.tabs.addTab(self._tab_stats(), "字数统计")

    # ------------------------------------------------------------ 编解码
    def _tab_codec(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        c = Card()
        l = c.layout_()
        head = QHBoxLayout()
        t = QLabel("编解码")
        t.setObjectName("CardTitle")
        head.addWidget(t)
        head.addStretch(1)
        head.addWidget(sample_btn(self._load_example))
        l.addLayout(head)
        self.codec_in = QPlainTextEdit()
        self.codec_in.setPlaceholderText("输入要转换的文本…\n点「试一试」看示例：中文 → Base64 / URL 编码 / Unicode 转义")
        self.codec_in.setMinimumHeight(150)
        l.addWidget(self.codec_in)
        btns = QHBoxLayout()
        for text, fn in [("Base64 编码", lambda: self._codec(tu.b64_encode)),
                         ("Base64 解码", lambda: self._codec(tu.b64_decode)),
                         ("URL 编码", lambda: self._codec(tu.url_encode)),
                         ("URL 解码", lambda: self._codec(tu.url_decode)),
                         ("Unicode 转义", lambda: self._codec(tu.unicode_escape)),
                         ("Unicode 还原", lambda: self._codec(tu.unicode_unescape))]:
            b = ghost_btn(text)
            b.clicked.connect(fn)
            btns.addWidget(b)
        btns.addStretch(1)
        l.addLayout(btns)
        row = QHBoxLayout()
        self.codec_out = QPlainTextEdit()
        self.codec_out.setReadOnly(True)
        self.codec_out.setMinimumHeight(150)
        row.addWidget(self.codec_out, 1)
        row.addWidget(copy_btn(lambda: self.codec_out.toPlainText(), self.toast, "复制结果"))
        l.addLayout(row)
        self.codec_err = QLabel("")
        self.codec_err.setObjectName("HintLabel")
        l.addWidget(self.codec_err)
        lay.addWidget(c, 1)
        
        return w

    def _load_example(self):
        """编解码示例：一段含中英文与符号的文本"""
        self.codec_in.setPlainText(
            "文档百宝箱 DocKit —— 本地离线工具箱！\n"
            "https://example.com/查询?q=页码&page=1")
        self._codec(tu.b64_encode)

    def _codec(self, fn):
        try:
            self.codec_out.setPlainText(fn(self.codec_in.toPlainText()))
            self.codec_err.setText("")
        except Exception as e:
            self.codec_err.setText(f"✗ 转换失败：{e}（请确认输入内容与所选操作匹配）")

    # ------------------------------------------------------------ 哈希
    def _tab_hash(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        c = Card()
        l = c.layout_()
        head = QHBoxLayout()
        t = QLabel("文本哈希")
        t.setObjectName("CardTitle")
        head.addWidget(t)
        head.addStretch(1)
        head.addWidget(sample_btn(self._load_hash_example))
        head.addWidget(copy_btn(lambda: "\n".join(f"{n}: {v}" for n, v in self._last_hashes),
                                self.toast, "复制全部"))
        l.addLayout(head)
        self.hash_in = QPlainTextEdit()
        self.hash_in.setPlaceholderText("输入任意文本，自动计算所有摘要…")
        self.hash_in.setMinimumHeight(110)
        self.hash_in.textChanged.connect(self._hash_text)
        l.addWidget(self.hash_in)
        self._hash_rows: list[tuple[str, QLineEdit]] = []
        for name in ("MD5", "SHA1", "SHA256", "SHA512"):
            row = QHBoxLayout()
            lab = QLabel(name)
            lab.setObjectName("CardDesc")
            lab.setMinimumWidth(70)
            val = QLineEdit()
            val.setReadOnly(True)
            row.addWidget(lab)
            row.addWidget(val, 1)
            row.addWidget(copy_btn(lambda v=val: v.text(), self.toast))
            l.addLayout(row)
            self._hash_rows.append((name, val))
        lay.addWidget(c, 1)

        c2 = Card()
        l2 = c2.layout_()
        t2 = QLabel("文件哈希（校验下载文件完整性）")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        row2 = QHBoxLayout()
        self.file_path = QLineEdit()
        self.file_path.setReadOnly(True)
        self.file_path.setPlaceholderText("选择文件后自动计算 MD5 / SHA1 / SHA256")
        row2.addWidget(self.file_path, 1)
        pick = primary_btn("选择文件", "open")
        pick.clicked.connect(self._pick_hash_file)
        row2.addWidget(pick)
        l2.addLayout(row2)
        self._file_rows: list[tuple[str, QLineEdit]] = []
        for name in ("MD5", "SHA1", "SHA256"):
            row3 = QHBoxLayout()
            lab = QLabel(name)
            lab.setObjectName("CardDesc")
            lab.setMinimumWidth(70)
            val = QLineEdit()
            val.setReadOnly(True)
            row3.addWidget(lab)
            row3.addWidget(val, 1)
            row3.addWidget(copy_btn(lambda v=val: v.text(), self.toast))
            l2.addLayout(row3)
            self._file_rows.append((name, val))
        lay.addWidget(c2)
        
        self._last_hashes: list[tuple[str, str]] = []
        return w

    def _load_hash_example(self):
        """哈希示例：填入一段文本，自动计算 MD5/SHA 系列摘要"""
        self.hash_in.setPlainText("文档百宝箱 DocKit")
        self._hash_text()

    def _hash_text(self):
        text = self.hash_in.toPlainText()
        try:
            self._last_hashes = tu.text_hashes(text)
            for (name, val), (n2, h) in zip(self._hash_rows, self._last_hashes):
                val.setText(h)
        except Exception:
            pass

    def _pick_hash_file(self):
        path, _ = QFileDialog.getOpenFileName(self.window(), "选择文件")
        if not path:
            return
        self.file_path.setText(path)
        try:
            for (name, val), (n2, h) in zip(self._file_rows, tu.file_hashes(path)):
                val.setText(h)
        except Exception as e:
            self.toast(f"读取失败：{e}", "error")

    # ------------------------------------------------------------ 清洗
    def _tab_clean(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        c = Card()
        l = c.layout_()
        head = QHBoxLayout()
        t = QLabel("文本清洗")
        t.setObjectName("CardTitle")
        head.addWidget(t)
        head.addStretch(1)
        head.addWidget(sample_btn(self._load_clean_example))
        l.addLayout(head)
        self.clean_in = QPlainTextEdit()
        self.clean_in.setPlaceholderText("粘贴需要清洗的文本，或点右上角「试一试」…")
        self.clean_in.setMinimumHeight(150)
        l.addWidget(self.clean_in)
        opts = QHBoxLayout()
        self.opt_collapse = QCheckBox("合并连续空格")
        self.opt_collapse.setChecked(True)
        self.opt_trim = QCheckBox("去除行首尾空白")
        self.opt_trim.setChecked(True)
        self.opt_empty = QCheckBox("删除空行")
        self.opt_full = QCheckBox("全角转半角")
        self.opt_crlf = QCheckBox("换行统一为 LF")
        self.opt_dedupe = QCheckBox("重复行去重")
        self.opt_sort = QCheckBox("行排序")
        self.opt_number = QCheckBox("添加行号")
        for b in (self.opt_collapse, self.opt_trim, self.opt_empty, self.opt_full,
                  self.opt_crlf, self.opt_dedupe, self.opt_sort, self.opt_number):
            opts.addWidget(b)
            b.toggled.connect(self._auto_clean)   # 勾选立即生效（用户反馈：勾了没反应）
        opts.addStretch(1)
        l.addLayout(opts)
        btns = QHBoxLayout()
        run = primary_btn("一键清洗", "check")
        run.clicked.connect(self._clean)
        btns.addWidget(run)
        btns.addStretch(1)
        btns.addWidget(copy_btn(lambda: self.clean_out.toPlainText(), self.toast, "复制结果"))
        l.addLayout(btns)
        self.clean_out = QPlainTextEdit()
        self.clean_out.setReadOnly(True)
        self.clean_out.setPlaceholderText("清洗后的文本会显示在这里…")
        self.clean_out.setMinimumHeight(150)
        l.addWidget(self.clean_out)
        self.clean_err = QLabel("")
        self.clean_err.setObjectName("HintLabel")
        l.addWidget(self.clean_err)
        lay.addWidget(c, 1)
        
        return w

    def _load_clean_example(self):
        """填入一段「脏」文本，方便直接看出清洗效果"""
        self.clean_in.setPlainText(
            "  欢迎使用 文档百宝箱！  \n"
            "\n"
            "  这里 可以  一键清理  多余空格、空行和重复行。  \n"
            "ＡＢＣ　１２３　全角字符也能转半角。\n"
            "  这里 可以  一键清理  多余空格、空行和重复行。  ")

    def _auto_clean(self):
        """勾选选项后立即应用（输入非空时）——用户不用再找「一键清洗」按钮"""
        if self.clean_in.toPlainText().strip():
            self._clean()

    def _clean(self):
        try:
            self._clean_impl()
        except Exception as e:
            msg = f"清洗出错：{type(e).__name__}: {e}"
            self.clean_err.setText(msg)
            self.toast(msg, "error")

    def _clean_impl(self):
        opts = {"collapse_space": self.opt_collapse.isChecked(),
                "trim": self.opt_trim.isChecked(),
                "no_empty": self.opt_empty.isChecked(),
                "full_half": self.opt_full.isChecked(),
                "crlf": self.opt_crlf.isChecked(),
                "dedupe": self.opt_dedupe.isChecked(),
                "sort_lines": self.opt_sort.isChecked(),
                "number_lines": self.opt_number.isChecked()}
        src = self.clean_in.toPlainText()
        if not src.strip():
            self.clean_err.setText("请先在上方粘贴文本，或点「试一试」查看示例")
            self.toast("请先输入需要清洗的文本", "warn")
            return
        out = tu.clean_text(src, opts)
        self.clean_out.setPlainText(out)
        saved = len(src) - len(out)
        self.clean_err.setText(f"✓ 完成：{len(src):,} → {len(out):,} 字符（减少 {saved:,}）")
        self.toast(f"已清洗：{len(src):,} → {len(out):,} 字符", "success")

    # ------------------------------------------------------------ 大小写与命名
    def _tab_case(self) -> QWidget:
        from app.core import devtools
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        c = Card()
        l = c.layout_()
        self.case_in = QPlainTextEdit()
        self.case_in.setPlaceholderText("输入单词或短语（如 user name / userName / 用户名），自动转换全部命名风格…")
        self.case_in.setFixedHeight(80)
        self.case_in.textChanged.connect(self._case_run)
        l.addWidget(self.case_in)
        self.case_rows: list[tuple[str, QLineEdit]] = []
        for name in ("小驼峰 camelCase", "大驼峰 PascalCase", "蛇形 snake_case",
                     "常量 CONSTANT_CASE", "短横线 kebab-case", "空格小写 lower", "首字母大写 Title"):
            row = QHBoxLayout()
            lab = QLabel(name)
            lab.setObjectName("CardDesc")
            lab.setMinimumWidth(170)
            val = QLineEdit()
            val.setReadOnly(True)
            row.addWidget(lab)
            row.addWidget(val, 1)
            row.addWidget(copy_btn(lambda v=val: v.text(), self.toast))
            l.addLayout(row)
            self.case_rows.append((name, val))
        lay.addWidget(c, 1)
        
        return w

    def _case_run(self):
        from app.core import devtools
        styles = dict((n, v) for n, v in devtools.name_styles(self.case_in.toPlainText()))
        for name, val in self.case_rows:
            val.setText(styles.get(name, ""))

    # ------------------------------------------------------------ 中文处理
    def _tab_zh(self) -> QWidget:
        from app.core import devtools
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        c = Card()
        l = c.layout_()
        self.zh_in = QPlainTextEdit()
        self.zh_in.setPlaceholderText("输入中文文本…（支持：简体⇄繁体转换、中英文之间自动加空格）")
        self.zh_in.setMinimumHeight(150)
        l.addWidget(self.zh_in)
        btns = QHBoxLayout()
        for text, fn in [("简体 → 繁体", lambda: self._zh(lambda s: devtools.zh_convert(s, True))),
                         ("繁体 → 简体", lambda: self._zh(lambda s: devtools.zh_convert(s, False))),
                         ("中英文加空格", lambda: self._zh(devtools.pangu_spacing))]:
            b = ghost_btn(text)
            b.clicked.connect(fn)
            btns.addWidget(b)
        btns.addStretch(1)
        btns.addWidget(copy_btn(lambda: self.zh_out.toPlainText(), self.toast, "复制结果"))
        l.addLayout(btns)
        self.zh_out = QPlainTextEdit()
        self.zh_out.setReadOnly(True)
        self.zh_out.setMinimumHeight(150)
        l.addWidget(self.zh_out)
        self.zh_err = QLabel("")
        self.zh_err.setObjectName("HintLabel")
        l.addWidget(self.zh_err)
        lay.addWidget(c)
        
        return w

    def _zh(self, fn):
        try:
            self.zh_out.setPlainText(fn(self.zh_in.toPlainText()))
            self.zh_err.setText("")
        except Exception as e:
            self.zh_err.setText(f"✗ 转换失败：{e}")

    # ------------------------------------------------------------ 统计
    def _tab_stats(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        c = Card()
        l = c.layout_()
        self.stats_in = QPlainTextEdit()
        self.stats_in.setPlaceholderText("粘贴任意文本，实时统计…")
        self.stats_in.textChanged.connect(self._stats)
        l.addWidget(self.stats_in, 1)
        self._stat_rows: dict[str, QLineEdit] = {}
        names = ["总字符", "汉字", "英文单词/数字组", "行数", "UTF-8 字节"]
        grid_rows = QHBoxLayout()
        for name in names:
            col = QVBoxLayout()
            num = QLineEdit()
            num.setReadOnly(True)
            num.setAlignment(Qt.AlignCenter)
            lab = QLabel(name)
            lab.setObjectName("CardDesc")
            lab.setAlignment(Qt.AlignCenter)
            col.addWidget(num)
            col.addWidget(lab)
            self._stat_rows[name] = num
            grid_rows.addLayout(col, 1)
        l.addLayout(grid_rows)
        lay.addWidget(c)
        
        return w

    def _stats(self):
        s = self.stats_in.toPlainText()
        r = tu.text_stats(s)
        for name, val in r.items():
            self._stat_rows[name].setText(f"{val:,}")
