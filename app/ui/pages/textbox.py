# -*- coding: utf-8 -*-
"""文本百宝箱：字符级文本工具合集，按功能分块（转换 / 提取 / 空白与格式 / 大小写）。
操作结果统一写入结果区，支持结果回填连续处理。"""
import os
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from app.ui.widgets import (Card, FlowLayout, PageTemplate, copy_btn, flow_host,
                            ghost_btn, sample_btn)

MORSE = {
    "A": ".-", "B": "-...", "C": "-.-.", "D": "-..", "E": ".", "F": "..-.",
    "G": "--.", "H": "....", "I": "..", "J": ".---", "K": "-.-", "L": ".-..",
    "M": "--", "N": "-.", "O": "---", "P": ".--.", "Q": "--.-", "R": ".-.",
    "S": "...", "T": "-", "U": "..-", "V": "...-", "W": ".--", "X": "-..-",
    "Y": "-.--", "Z": "--..",
    "0": "-----", "1": ".----", "2": "..---", "3": "...--", "4": "....-",
    "5": ".....", "6": "-....", "7": "--...", "8": "---..", "9": "----.",
    " ": "/",
}
MORSE_REV = {v: k for k, v in MORSE.items()}


def morse_encode(text: str) -> str:
    return " ".join(x for x in (MORSE.get(c.upper(), "") for c in text) if x)


def morse_decode(text: str) -> str:
    return "".join(MORSE_REV.get(code, "?") for code in text.strip().split()).replace("/", " ")


def to_unicode(text: str) -> str:
    return "".join(f"\\u{ord(c):04x}" for c in text)


def from_unicode(text: str) -> str:
    return re.sub(r"\\u([0-9a-fA-F]{4})",
                  lambda m: chr(int(m.group(1), 16)), text)


class TextBoxPage(PageTemplate):
    def __init__(self):
        super().__init__("文本百宝箱", "17 种字符级操作，按功能分块：转换 / 提取 / 空白与格式 / 大小写",
                         max_width=1400)
        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ================= 左：输入 =================
        c_in = Card()
        l1 = c_in.layout()
        h1 = FlowLayout(hspace=6, vspace=4)
        t1 = QLabel("输入文本")
        t1.setObjectName("CardTitle")
        h1.addWidget(t1)
        h1.addWidget(copy_btn(lambda: self.src.toPlainText(), self.toast))
        cb = ghost_btn("清空", "clear")
        cb.clicked.connect(lambda: (self.src.clear(), self.res.clear()))
        h1.addWidget(cb)
        imp_btn = ghost_btn("导入 Word/TXT", "open")
        imp_btn.setToolTip("从 .docx / .txt 文件读取文本内容")
        imp_btn.clicked.connect(self._import_file)
        h1.addWidget(imp_btn)
        h1.addWidget(sample_btn(self._load_example))
        l1.addWidget(flow_host(h1))
        self.src = QPlainTextEdit()
        self.src.setPlaceholderText("输入或粘贴文本…\n操作结果写入右侧，点「结果回填」可连续处理")
        l1.addWidget(self.src, 1)
        cols.addWidget(c_in, 5)

        # ================= 右：结果 =================
        c_res = Card()
        l_res = c_res.layout()
        h2 = FlowLayout(hspace=6, vspace=4)
        t2 = QLabel("结果")
        t2.setObjectName("CardTitle")
        h2.addWidget(t2)
        h2.addWidget(copy_btn(lambda: self.res.toPlainText(), self.toast, "复制结果"))
        save_btn = ghost_btn("保存 Word/TXT", "save")
        save_btn.setToolTip("把结果保存为 .docx 或 .txt 文件")
        save_btn.clicked.connect(self._save_result)
        h2.addWidget(save_btn)
        back = ghost_btn("结果回填", "refresh")
        back.setToolTip("把结果作为新的输入，继续施加其他操作")
        back.clicked.connect(self._back)
        h2.addWidget(back)
        l_res.addWidget(flow_host(h2))
        self.res = QPlainTextEdit()
        self.res.setPlaceholderText("结果…")
        self.res.setTextInteractionFlags(Qt.TextSelectableByMouse)
        l_res.addWidget(self.res, 1)
        cols.addWidget(c_res, 5)

        # ================= 中：分块操作面板 =================
        ops_card = Card()
        ol = ops_card.layout()
        ol.setContentsMargins(10, 10, 10, 10)
        ot = QLabel("操 作")
        ot.setObjectName("CardTitle")
        ol.addWidget(ot)

        GROUPS = [
            ("转换", [
                ("摩斯编码", lambda t: morse_encode(t)),
                ("摩斯解码", lambda t: morse_decode(t)),
                ("→ Unicode", lambda t: to_unicode(t)),
                ("← Unicode", lambda t: from_unicode(t)),
                ("文字反转", lambda t: t[::-1]),
                ("每段翻转", lambda t: "\n".join(l[::-1] for l in t.split("\n"))),
            ]),
            ("提取", [
                ("提取 URL", lambda t: self._extract_url(t)),
                ("提取邮箱", lambda t: self._extract_mail(t)),
                ("提取手机号", lambda t: self._extract_phone(t)),
                ("提取数字", lambda t: self._extract_num(t)),
                ("提取中文", lambda t: "".join(
                    re.findall(r"[\u4e00-\u9fff]", t)) or "（无）"),
            ]),
            ("空白与格式", [
                ("删除全部空白", lambda t: re.sub(r"\s+", "", t)),
                ("删除空行", lambda t: "\n".join(
                    l for l in t.split("\n") if l.strip())),
                ("空格转回车", lambda t: t.replace(" ", "\n")),
                ("回车转空格", lambda t: t.replace("\n", " ")),
                ("按逗号分割", lambda t: t.replace("，", "\n").replace(",", "\n")),
            ]),
            ("大小写", [
                ("全部大写", lambda t: t.upper()),
                ("全部小写", lambda t: t.lower()),
                ("首字母大写", lambda t: "\n".join(
                    " ".join(w.capitalize() for w in l.split(" "))
                    for l in t.split("\n"))),
            ]),
        ]
        for gname, ops in GROUPS:
            g_label = QLabel(gname)
            g_label.setObjectName("CardTitle")
            ol.addWidget(g_label)
            for op_name, fn in ops:
                b = QPushButton(op_name)
                b.setFixedHeight(30)
                b.setCursor(Qt.PointingHandCursor)
                b.setStyleSheet(
                    "QPushButton{background:rgba(46,107,230,0.06);border:none;"
                    "border-radius:6px;text-align:left;padding:0 10px;font-size:12px;}"
                    "QPushButton:hover{background:rgba(46,107,230,0.14);}")
                b.clicked.connect(lambda _=False, f=fn, n=op_name: self._run(f, n))
                ol.addWidget(b)
        ol.addStretch(1)
        # 头部按钮较多，压缩内边距防止三栏最小宽超出可视区（16px→8px）
        for _host in (c_in, c_res):   # ops 卡按钮有内联背景样式，不动
            for _b in _host.findChildren(QPushButton):
                if _b.text().strip():
                    _b.setStyleSheet("padding:5px 8px;")

        cols.addWidget(ops_card, 3)

    def _load_example(self):
        self.src.setPlainText(
            "项目主页 https://dockit.example.com/release\n"
            "反馈邮箱 feedback@example.cn，客服 400-800-1234 或 13812345678。\n"
            "Unicode 转义：\\u4f60\\u597d\n"
            "hello  world  测试文本，带  数字 42 和全角标点。")

    # ---------------- 提取辅助 ----------------
    def _extract_url(self, t):
        # 排除中文与全角标点，避免 URL 一直连到后面的中文
        r = re.findall(r"https?://[^\s，,。；：！？\"'<>（）【】,;()\u4e00-\u9fff]+", t)
        return "\n".join(r) if r else "（未找到 URL）"

    def _extract_mail(self, t):
        r = sorted(set(re.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", t)))
        return "\n".join(r) if r else "（未找到邮箱）"

    def _extract_phone(self, t):
        # 不能用 \b（中文紧邻号码时两侧都是 \w，边界不存在），只排除数字即可
        r = sorted(set(re.findall(r"(?<![0-9])1[3-9]\d{9}(?![0-9])", t)))
        return "\n".join(r) if r else "（未找到手机号）"

    def _extract_num(self, t):
        r = re.findall(r"-?\d+\.?\d*", t)
        return "\n".join(r) if r else "（未找到数字）"

    # ---------------- 执行 ----------------
    def _run(self, fn, name):
        t = self.src.toPlainText()
        if not t.strip():
            self.toast("请先输入文本", "warn")
            return
        try:
            self.res.setPlainText(fn(t))
        except Exception as e:
            self.res.setPlainText(f"处理失败：{e}")
            return
        self._stat(t, self.res.toPlainText(), name)

    def _out(self, text: str):
        self.res.setPlainText(text)

    def _import_file(self):
        """导入 .docx / .txt 文件内容到输入区"""
        path, _ = QFileDialog.getOpenFileName(
            self.window(), "导入 Word / TXT", "",
            "文档 (*.docx *.txt);;Word 文档 (*.docx);;文本文件 (*.txt)")
        if not path:
            return
        try:
            if path.lower().endswith(".docx"):
                from app.core.text_disorder import import_docx
                text = import_docx(path)
            else:
                text = open(path, encoding="utf-8", errors="replace").read()
        except Exception as e:
            self.toast(f"导入失败：{e}", "error")
            return
        self.src.setPlainText(text)
        self.toast(f"已导入：{os.path.basename(path)}", "success")

    def _save_result(self):
        """结果保存为 Word / TXT"""
        from PySide6.QtWidgets import QFileDialog
        res = self.res.toPlainText()
        if not res.strip():
            self.toast("结果为空，请先执行操作", "warn")
            return
        path, _ = QFileDialog.getSaveFileName(
            self.window(), "保存结果",
            os.path.expanduser("~/Documents/文本处理结果.docx"),
            "Word 文档 (*.docx);;文本文件 (*.txt)")
        if not path:
            return
        try:
            if path.lower().endswith(".docx"):
                from app.core.text_disorder import export_docx
                export_docx(res, path)
            else:
                open(path, "w", encoding="utf-8").write(res)
        except Exception as e:
            self.toast(f"保存失败：{e}", "error")
            return
        self.toast(f"已保存：{os.path.basename(path)}", "success")

    def _back(self):
        res = self.res.toPlainText()
        if not res.strip():
            self.toast("结果为空", "warn")
            return
        self.src.setPlainText(res)
        self.res.clear()

    def _stat(self, src, res, name):
        pass
