# -*- coding: utf-8 -*-
"""富文本编辑器：Word 式密集工具栏 + 左编辑右预览，一键复制排版到公众号/网站发布"""
import os

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import (QColor, QFont, QImage, QTextBlockFormat, QTextCharFormat,
                           QTextCursor, QTextDocument, QTextListFormat)
from PySide6.QtWidgets import (QColorDialog, QComboBox, QFontComboBox, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QMessageBox, QSizePolicy,
                               QTextBrowser, QTextEdit, QVBoxLayout, QWidget)

from app.core.config import Config
from app.core.publish import html_to_toutiao, html_to_wechat
from app.ui.widgets import (Card, FlowLayout, PageTemplate, flow_host, note_card,
                            primary_btn)

SEP = "｜"


def _copy_plain_btn(getter, toast):
    from PySide6.QtWidgets import QApplication, QPushButton
    b = QPushButton("复制纯文本")
    b.setCursor(Qt.PointingHandCursor)

    def do():
        QApplication.clipboard().setText(getter())
        toast("纯文本已复制", "success")
    b.clicked.connect(do)
    return b


def _list_format(style_name: str) -> QTextListFormat:
    fmt = QTextListFormat()
    fmt.setStyle(getattr(QTextListFormat, style_name))
    fmt.setIndent(1)
    return fmt


class RichEditPage(PageTemplate):
    def __init__(self):
        super().__init__("富文本编辑", "Word 式排版工具 + 实时预览；一键复制排版到公众号/网站发布",
                         max_width=None)
        self._image_count = 0
        self._head_combo: QComboBox = None

        # ================= 工具栏行1：撤销/字体/字符格式 =================
        # 行内容用流式布局：窗口窄时按钮自动换行，不再被裁切（修复非全屏显示不全）
        c1 = Card()
        l1 = c1.layout()
        l1.setSpacing(6)
        r1 = FlowLayout(hspace=4, vspace=6)
        r1.setSpacing(4)

        def small_btn(text, fn, tip="", checkable=False):
            from PySide6.QtWidgets import QPushButton
            b = QPushButton(text)
            b.setCheckable(checkable)
            b.setCursor(Qt.PointingHandCursor)
            if tip:
                b.setToolTip(tip)
            b.clicked.connect(fn)
            return b

        r1.addWidget(small_btn("撤销", lambda: self.edit.undo(), "撤销 (Ctrl+Z)"))
        r1.addWidget(small_btn("重做", lambda: self.edit.redo(), "重做 (Ctrl+Y)"))
        r1.addWidget(QLabel(SEP))
        self.font_family = QFontComboBox()
        self.font_family.setFixedWidth(150)
        self.font_family.currentFontChanged.connect(self._set_font_family)
        r1.addWidget(self.font_family)
        self.font_size = QComboBox()
        self.font_size.setEditable(True)
        self.font_size.addItems([str(s) for s in (10, 11, 12, 14, 16, 18, 20, 24, 28, 36)])
        self.font_size.setCurrentText("14")
        self.font_size.setFixedWidth(60)
        self.font_size.activated.connect(lambda _t: self._set_font_size())
        r1.addWidget(self.font_size)
        self.head_combo = QComboBox()
        self.head_combo.addItems(["正文", "标题 1", "标题 2", "标题 3"])
        self.head_combo.setFixedWidth(88)
        self.head_combo.activated.connect(lambda idx: self._apply_heading(idx))
        r1.addWidget(self.head_combo)
        r1.addWidget(QLabel(SEP))
        self.b_bold = small_btn("B", lambda: self._toggle_fmt("bold"), "加粗 (Ctrl+B)",
                                checkable=True)
        self.b_bold.setStyleSheet("font-weight:800;")
        self.b_italic = small_btn("I", lambda: self._toggle_fmt("italic"), "斜体 (Ctrl+I)",
                                  checkable=True)
        self.b_italic.setStyleSheet("font-style:italic;")
        self.b_under = small_btn("U", lambda: self._toggle_fmt("underline"), "下划线 (Ctrl+U)",
                                 checkable=True)
        self.b_under.setStyleSheet("text-decoration:underline;")
        self.b_strike = small_btn("S", lambda: self._toggle_fmt("strikeOut"), "删除线",
                                  checkable=True)
        self.b_strike.setStyleSheet("text-decoration:line-through;")
        for b in (self.b_bold, self.b_italic, self.b_under, self.b_strike):
            r1.addWidget(b)
        r1.addWidget(small_btn("上标", lambda: self._vert_align("sup")))
        r1.addWidget(small_btn("下标", lambda: self._vert_align("sub")))
        r1.addWidget(QLabel(SEP))
        r1.addWidget(small_btn("字色", lambda: self._set_text_color()))
        r1.addWidget(small_btn("底纹", lambda: self._set_bg_color()))
        r1.addWidget(small_btn("清除格式", lambda: self._clear_format()))
        l1.addWidget(flow_host(r1))

        # ================= 工具栏行2：段落/列表/插入 =================
        r2 = FlowLayout(hspace=4, vspace=6)
        r2.setSpacing(4)
        for tip, align in (("左对齐", Qt.AlignLeft), ("居中", Qt.AlignHCenter),
                           ("右对齐", Qt.AlignRight), ("两端对齐", Qt.AlignJustify)):
            glyph = {"左对齐": "⯇", "居中": "≡", "右对齐": "⯈", "两端对齐": "☰"}[tip]
            r2.addWidget(small_btn(glyph, lambda _=False, a=align: self._set_align(a), tip))
        r2.addWidget(QLabel(SEP))
        r2.addWidget(small_btn("缩进−", lambda: self._indent(-1), "减少缩进"))
        r2.addWidget(small_btn("缩进+", lambda: self._indent(1), "增加缩进"))
        r2.addWidget(QLabel(SEP))
        r2.addWidget(small_btn("• 无序列表", lambda: self._insert_list("ListDisc")))
        r2.addWidget(small_btn("1. 有序列表", lambda: self._insert_list("ListDecimal")))
        r2.addWidget(QLabel(SEP))
        r2.addWidget(QLabel("行距"))
        self.line_h = QComboBox()
        self.line_h.addItems(["1.0", "1.15", "1.5", "2.0"])
        self.line_h.setFixedWidth(64)
        self.line_h.activated.connect(lambda _t: self._set_line_height())
        r2.addWidget(self.line_h)
        r2.addWidget(QLabel(SEP))
        r2.addWidget(small_btn("引用", lambda: self._apply_quote(), "引用样式"))
        r2.addWidget(small_btn("代码", lambda: self._apply_code(), "代码样式"))
        r2.addWidget(small_btn("分隔线", lambda: self._insert_hr(), "插入水平分隔线"))
        r2.addWidget(small_btn("表格", lambda: self._insert_table(), "插入 3×3 表格"))
        r2.addWidget(small_btn("链接", lambda: self._insert_link(), "插入超链接"))
        r2.addWidget(small_btn("图片", lambda: self._insert_image(), "插入图片"))
        l1.addWidget(flow_host(r2))
        self.body.addWidget(c1)

        # ---------------- 双栏：编辑 + 预览 ----------------
        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        c2 = Card()
        l2 = c2.layout()
        row3 = QHBoxLayout()
        t2 = QLabel("编辑区（所见即所得）")
        t2.setObjectName("CardTitle")
        row3.addWidget(t2)
        row3.addStretch(1)
        self.word_count = QLabel("0 字 · 0 段")
        self.word_count.setObjectName("HintLabel")
        row3.addWidget(self.word_count)
        l2.addLayout(row3)
        self.edit = QTextEdit()
        self.edit.setAcceptRichText(True)
        self.edit.setStyleSheet("background:white;color:#111;")
        self.edit.setHtml("<h1>文章标题</h1><p>在这里输入正文，用上方工具排版……</p>")
        self.edit.textChanged.connect(self._sync)
        self.edit.textChanged.connect(self._update_count)
        self.edit.cursorPositionChanged.connect(self._sync_fmt_buttons)
        l2.addWidget(self.edit, 1)
        cols.addWidget(c2, 1)

        c3 = Card()
        l3 = c3.layout()
        row4 = QHBoxLayout()
        t3 = QLabel("预览（发布后大致效果）")
        t3.setObjectName("CardTitle")
        row4.addWidget(t3)
        row4.addStretch(1)
        row4.addWidget(_copy_plain_btn(lambda: self.edit.toPlainText(), self.toast))
        l3.addLayout(row4)
        self.preview = QTextBrowser()
        self.preview.setStyleSheet("background:white;color:#111;")
        l3.addWidget(self.preview, 1)
        cols.addWidget(c3, 1)

        # ---------------- 发布 / 文件 ----------------
        c4 = Card()
        l4 = c4.layout()
        row5 = FlowLayout(hspace=6, vspace=6)   # 按钮多，窄窗口自动换行（旧版单行 min 1364px 撑爆页面）
        copy_rich = primary_btn("复制排版（去其他网站粘贴）", "copy")
        copy_rich.setFixedHeight(40)
        copy_rich.clicked.connect(self._copy_rich)
        row5.addWidget(copy_rich)
        row5.addWidget(QLabel("主题"))
        self.pub_theme = QComboBox()
        self.pub_theme.addItems(["商务蓝", "极简黑白", "清新绿", "暖橙杂志", "粉紫少女", "古风棕"])
        self.pub_theme.setToolTip("公众号/头条排版配色主题")
        row5.addWidget(self.pub_theme)
        self.wx_btn = primary_btn("复制公众号排版", "copy")
        self.wx_btn.setFixedHeight(40)
        self.wx_btn.setToolTip("生成公众号内联样式 HTML 并复制，到公众号编辑器直接 Ctrl+V")
        self.wx_btn.clicked.connect(self._copy_wechat)
        row5.addWidget(self.wx_btn)
        self.tt_btn = primary_btn("复制头条排版", "copy")
        self.tt_btn.setFixedHeight(40)
        self.tt_btn.setToolTip("生成今日头条兼容 HTML 并复制")
        self.tt_btn.clicked.connect(self._copy_toutiao)
        row5.addWidget(self.tt_btn)
        row5.addWidget(small_btn("导出 PDF", self._export_pdf))
        row5.addWidget(small_btn("打印", self._print))
        row5.addWidget(small_btn("保存 HTML", self._save_html))
        row5.addWidget(small_btn("打开 HTML", self._open_html))
        row5.addWidget(small_btn("清空全文", self._clear_all))
        l4.addWidget(flow_host(row5))
        note_card(l4, [
            "「复制排版」把带格式富文本放入剪贴板——到公众号后台、网站编辑器、Word 里直接 Ctrl+V，"
            "加粗/颜色/对齐/列表/表格/图片全部保留。",
        ])
        self.body.addWidget(c4)
        self._sync()
        self._update_count()

    # ---------------- 字符格式 ----------------
    def _merge_char(self, fmt: QTextCharFormat):
        cur = self.edit.textCursor()
        if not cur.hasSelection():
            cur.select(QTextCursor.WordUnderCursor)
        cur.mergeCharFormat(fmt)
        self.edit.mergeCurrentCharFormat(fmt)
        self.edit.setFocus()

    def _toggle_fmt(self, attr: str):
        fmt = QTextCharFormat()
        if attr == "bold":
            fmt.setFontWeight(QFont.Bold if not self.b_bold.isChecked() else QFont.Normal)
        elif attr == "italic":
            fmt.setFontItalic(not self.b_italic.isChecked())
        elif attr == "underline":
            fmt.setFontUnderline(not self.b_under.isChecked())
        elif attr == "strikeOut":
            fmt.setFontStrikeOut(not self.b_strike.isChecked())
        self._merge_char(fmt)

    def _set_font_family(self, font):
        fmt = QTextCharFormat()
        fmt.setFontFamilies([font.family()])
        self._merge_char(fmt)

    def _set_font_size(self):
        fmt = QTextCharFormat()
        try:
            fmt.setFontPointSize(float(self.font_size.currentText()))
        except ValueError:
            return
        self._merge_char(fmt)

    def _set_text_color(self):
        c = QColorDialog.getColor(QColor("#1F2329"), self.window(), "选择文字颜色")
        if c.isValid():
            fmt = QTextCharFormat()
            fmt.setForeground(c)
            self._merge_char(fmt)

    def _set_bg_color(self):
        c = QColorDialog.getColor(QColor("#FFF3BF"), self.window(), "选择文字底纹")
        if c.isValid():
            fmt = QTextCharFormat()
            fmt.setBackground(c)
            self._merge_char(fmt)

    def _clear_format(self):
        cur = self.edit.textCursor()
        cur.setCharFormat(QTextCharFormat())
        blk = QTextBlockFormat()
        blk.setAlignment(cur.blockFormat().alignment())
        cur.setBlockFormat(blk)
        self.edit.setCurrentCharFormat(QTextCharFormat())

    def _vert_align(self, kind: str):
        fmt = QTextCharFormat()
        fmt.setVerticalAlignment(QTextCharFormat.AlignSuperScript if kind == "sup"
                                 else QTextCharFormat.AlignSubScript)
        self._merge_char(fmt)

    # ---------------- 段落格式 ----------------
    def _set_align(self, align):
        cur = self.edit.textCursor()
        blk = cur.blockFormat()
        blk.setAlignment(align)
        cur.setBlockFormat(blk)
        self.edit.setFocus()

    def _indent(self, delta: int):
        cur = self.edit.textCursor()
        blk = cur.blockFormat()
        blk.setIndent(max(0, blk.indent() + delta))
        cur.setBlockFormat(blk)
        self.edit.setFocus()

    def _insert_list(self, style_name: str):
        cur = self.edit.textCursor()
        cur.createList(_list_format(style_name))
        self.edit.setFocus()

    def _set_line_height(self):
        cur = self.edit.textCursor()
        blk = cur.blockFormat()
        blk.setLineHeight(int(float(self.line_h.currentText()) * 100),
                          QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        cur.setBlockFormat(blk)
        self.edit.setFocus()

    def _apply_quote(self):
        cur = self.edit.textCursor()
        blk = QTextBlockFormat()
        blk.setLeftMargin(24)
        blk.setTopMargin(6)
        blk.setBottomMargin(6)
        cur.mergeBlockFormat(blk)
        fmt = QTextCharFormat()
        fmt.setForeground(QColor("#6B7280"))
        fmt.setFontItalic(True)
        cur.mergeCharFormat(fmt)
        cur.clearSelection()
        self.edit.setFocus()

    def _apply_code(self):
        fmt = QTextCharFormat()
        fmt.setFontFamilies(["Consolas", "Courier New"])
        fmt.setBackground(QColor("#F3F4F6"))
        self._merge_char(fmt)

    def _apply_heading(self, level: int):
        sizes = {0: 14, 1: 24, 2: 20, 3: 17}
        cur = self.edit.textCursor()
        cur.select(QTextCursor.BlockUnderCursor)
        fmt = QTextCharFormat()
        fmt.setFontPointSize(float(sizes.get(level, 14)))
        fmt.setFontWeight(QFont.Bold if level > 0 else QFont.Normal)
        cur.mergeCharFormat(fmt)
        cur.clearSelection()   # 清除整段选择，避免后续插入操作把段落内容替换掉
        self.head_combo.setCurrentIndex(level)
        self.edit.setFocus()

    # ---------------- 插入 ----------------
    def _insert_hr(self):
        cur = self.edit.textCursor()
        if cur.currentTable() is not None:
            cur.movePosition(QTextCursor.End)
            self.toast("分隔线已插入到表格之后", "info")
        # 用横线字符行模拟分隔线（避免 insertHtml("<hr>") 破坏文档结构）
        cur.insertBlock()
        fmt = QTextCharFormat()
        fmt.setForeground(QColor("#9AA3B2"))
        fmt.setFontPointSize(10)
        cur.setCharFormat(fmt)
        cur.insertText("─" * 40)
        self.edit.setFocus()

    def _insert_table(self):
        cur = self.edit.textCursor()
        table = cur.insertTable(3, 3)
        table.format().setCellPadding(6)
        table.format().setBorder(1)
        self.edit.setFocus()

    def _insert_link(self):
        cur = self.edit.textCursor()
        default_text = cur.selectedText() or "链接文字"
        text, ok = QInputDialog.getText(self.window(), "插入链接", "链接文字：",
                                        QLineEdit.Normal, default_text)
        if not ok or not text:
            return
        url, ok = QInputDialog.getText(self.window(), "插入链接", "网址（https://…）：",
                                       QLineEdit.Normal, "https://")
        if not ok or not url:
            return
        fmt = QTextCharFormat()
        fmt.setAnchor(True)
        fmt.setAnchorHref(url)
        fmt.setUnderlineStyle(QTextCharFormat.SingleUnderline)
        fmt.setForeground(QColor("#2E6BE6"))
        cur.insertText(text, fmt)
        self.edit.setFocus()

    def _insert_image(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self.window(), "插入图片", "",
                                              "图片 (*.png *.jpg *.jpeg *.webp *.gif)")
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            self.toast("图片无法读取", "error")
            return
        if img.width() > 640:
            img = img.scaledToWidth(640, Qt.SmoothTransformation)
        self._image_count += 1
        name = f"img_{self._image_count}"
        self.edit.document().addResource(QTextDocument.ImageResource, QUrl(name), img)
        self.edit.textCursor().insertImage(name)
        self.toast("图片已插入", "success")

    # ---------------- 同步 ----------------
    def _sync(self):
        self.preview.setHtml(self.edit.toHtml())

    def _update_count(self):
        text = self.edit.toPlainText()
        paras = len([p for p in text.splitlines() if p.strip()])
        self.word_count.setText(f"{len(text):,} 字 · {paras} 段")

    def _sync_fmt_buttons(self):
        fmt = self.edit.textCursor().charFormat()
        self.b_bold.setChecked(fmt.fontWeight() >= QFont.Bold)
        self.b_italic.setChecked(fmt.fontItalic())
        self.b_under.setChecked(fmt.fontUnderline())

    # ---------------- 发布 / 文件 ----------------
    def _copy_wechat(self):
        """复制公众号排版 HTML（纯 HTML 进剪贴板，公众号编辑器识别内联样式）"""
        from PySide6.QtWidgets import QApplication
        html = self.edit.toHtml()
        out = html_to_wechat(html, self.pub_theme.currentText())
        QApplication.clipboard().setText(out)
        self.toast("公众号排版已复制（含内联样式），到公众号编辑器 Ctrl+V 即可", "success")

    def _copy_toutiao(self):
        from PySide6.QtWidgets import QApplication
        html = self.edit.toHtml()
        out = html_to_toutiao(html, self.pub_theme.currentText())
        QApplication.clipboard().setText(out)
        self.toast("头条排版已复制，到头条号后台粘贴即可", "success")

    def _copy_rich(self):
        from PySide6.QtCore import QMimeData
        from PySide6.QtWidgets import QApplication
        mime = QMimeData()
        mime.setHtml(self.edit.toHtml())
        mime.setText(self.edit.toPlainText())
        QApplication.clipboard().setMimeData(mime)
        self.toast("排版已复制——去目标网站编辑器里 Ctrl+V 即可", "success")

    def _export_pdf(self):
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getSaveFileName(self.window(), "导出 PDF",
                                              os.path.join(d, "文章.pdf"), "PDF 文件 (*.pdf)")
        if not path:
            return
        from PySide6.QtPrintSupport import QPrinter
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(path)
        doc = QTextDocument()
        doc.setDefaultFont(QFont("Microsoft YaHei", 11))
        doc.setHtml(self.edit.toHtml())
        doc.print_(printer)
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        self.toast(f"已导出：{os.path.basename(path)}", "success")

    def _print(self):
        from PySide6.QtPrintSupport import QPrintDialog, QPrinter
        printer = QPrinter(QPrinter.HighResolution)
        dialog = QPrintDialog(printer, self.window())
        if dialog.exec() == QPrintDialog.Accepted:
            doc = QTextDocument()
            doc.setDefaultFont(QFont("Microsoft YaHei", 11))
            doc.setHtml(self.edit.toHtml())
            doc.print_(printer)

    def _save_html(self):
        from PySide6.QtWidgets import QFileDialog
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        path, _ = QFileDialog.getSaveFileName(self.window(), "保存 HTML",
                                              os.path.join(d, "文章.html"), "HTML 文件 (*.html)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.edit.toHtml())
        Config.set("output/last_dir", os.path.dirname(path))
        self.toast(f"已保存：{os.path.basename(path)}", "success")

    def _open_html(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self.window(), "打开 HTML", "",
                                              "HTML 文件 (*.html *.htm)")
        if not path:
            return
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            self.edit.setHtml(f.read())
        self.toast("已打开", "success")

    def _clear_all(self):
        if QMessageBox.question(self.window(), "确认清空",
                                "将清空编辑区全部内容，确定？") == QMessageBox.StandardButton.Yes:
            self.edit.clear()
            self.toast("已清空", "info")
