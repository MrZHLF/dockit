# -*- coding: utf-8 -*-
"""词频统计：中英文词频、字数占比分析（jieba 分词，内置停用词，导出 CSV）"""
import collections
import os
import re

from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QSpinBox, QVBoxLayout, QWidget)

from app.ui.theme import ThemeManager
from app.ui.widgets import (Card, EmptyState, PageTemplate, copy_btn, ghost_btn,
                            note_card, primary_btn, sample_btn)

# 内置常用中文停用词（精选高频虚词/标点）
STOPWORDS = set("""的 了 在 是 我 有 和 就 不 人 都 一 一个 上 也 很 到 说 要 去 你 会 着 没有 看 好
这 那 与 及 或 等 对 为 而 以 但 从 被 把 让 给 向 往 则 之 其 更 已 无 于 还 吧 呢 啊 呀 吗 哦 嗯
吗 吧 呗 咯 啦 咱 咱们 什么 怎么 这个 那个 这样 那样 因为 所以 但是 可是 如果 虽然 于是 然后
可以 应该 需要 就是 还是 只是 不过 一些 我们 你们 他们 她们 它们 自己 大家 现在 时候 地方 东西""".split())


class WordFreqPage(PageTemplate):
    def __init__(self):
        super().__init__("词频统计", "中英文词频、字数与占比分析——内置中文停用词，支持导出 CSV（jieba 分词）",
                         max_width=1400)
        self._rows_data: list = []

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        c1 = Card()
        l1 = c1.layout()
        rowh = QHBoxLayout()
        t1 = QLabel("原文")
        t1.setObjectName("CardTitle")
        rowh.addWidget(t1)
        rowh.addStretch(1)
        rowh.addWidget(sample_btn(self._load_example))
        l1.addLayout(rowh)
        self.input = QPlainTextEdit()
        self.input.setPlaceholderText("粘贴文章、弹幕、评论、报告文本…")
        self.input.setMinimumHeight(280)
        l1.addWidget(self.input, 1)
        cols.addWidget(c1, 1)

        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("统计结果")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        self.summary = QLabel("")
        self.summary.setObjectName("HintLabel")
        self.summary.setWordWrap(True)
        self.summary.setVisible(False)
        l2.addWidget(self.summary)
        self.wf_empty = EmptyState("统计结果会显示在这里", [
            "在左侧粘贴文章、弹幕、评论或报告文本，也可以点「试一试」",
            "选好分词模式和 TOP 数量，点「开始统计」即可看到词频表格，还能导出 CSV",
        ], icon="📊")
        l2.addWidget(self.wf_empty, 1)
        self.result = QPlainTextEdit()
        self.result.setReadOnly(True)
        self.result.setStyleSheet(MONO_R)
        self.result.setVisible(False)
        l2.addWidget(self.result, 1)
        btns = QHBoxLayout()
        b_csv = ghost_btn("导出 CSV", "save")
        b_csv.clicked.connect(self._export_csv)
        btns.addWidget(b_csv)
        btns.addStretch(1)
        l2.addLayout(btns)
        cols.addWidget(c2, 1)

        # 配置
        c3 = Card()
        l3 = c3.layout()
        row = QHBoxLayout()
        row.addWidget(QLabel("分词模式"))
        self.mode = QComboBox()
        self.mode.addItems(["词语（jieba 精确分词）", "单字（中文按字）", "英文单词"])
        row.addWidget(self.mode, 1)
        row.addWidget(QLabel("TOP"))
        self.top_n = QSpinBox()
        self.top_n.setRange(5, 500)
        self.top_n.setValue(50)
        row.addWidget(self.top_n)
        self.stop = QCheckBox("去停用词")
        self.stop.setChecked(True)
        row.addWidget(self.stop)
        self.punct = QCheckBox("统计标点")
        row.addWidget(self.punct)
        gen = primary_btn("开始统计", "check")
        gen.clicked.connect(self._run)
        row.addWidget(gen)
        row.addWidget(copy_btn(lambda: self.result.toPlainText(), self.toast, "复制结果"))
        row.addStretch(1)
        l3.addLayout(row)
        self.body.addWidget(c3)
        self.body.addStretch(1)

    def _load_example(self):
        self.input.setPlainText(
            "春天的公园里桃花开了，孩子们在桃花树下跑步、放风筝。"
            "跑步的少年绕着公园跑了三圈，放风筝的孩子数着天上的风筝，"
            "一只、两只、三只……风筝越飞越高，笑声越传越远。"
            "公园里的春天，因为桃花、跑步的人和放风筝的笑声，变得格外热闹。")

    def _tokens(self, text: str) -> list[str]:
        mode = self.mode.currentIndex()
        if mode == 2:   # 英文单词
            return re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", text)
        if mode == 1:   # 单字
            return [ch for ch in text if not ch.isspace()]
        import jieba
        return [t for t in jieba.cut(text) if t.strip()]

    def _run(self):
        try:
            self._run_impl()
        except Exception as e:
            import traceback
            traceback.print_exc()
            self.toast(f"统计出错：{type(e).__name__}: {e}", "error")

    def _run_impl(self):
        text = self.input.toPlainText()
        if not text.strip():
            self.toast("请先输入文本", "warn")
            return
        tokens = self._tokens(text)
        counter = collections.Counter()
        for t in tokens:
            t = t.strip()
            if not t:
                continue
            if not self.punct.isChecked() and all(not ch.isalnum() for ch in t):
                continue
            if self.stop.isChecked() and t.lower() in STOPWORDS:
                continue
            counter[t] += 1
        total = sum(counter.values()) or 1
        topn = self.top_n.value()
        lines = [f"{'排名':<6}{'词':<20}{'次数':<8}{'占比'}",
                 "-" * 44]
        for i, (word, cnt) in enumerate(counter.most_common(topn), 1):
            lines.append(f"{i:<6}{word:<20}{cnt:<8}{cnt / total * 100:.2f}%")
        # 关键：统计完成后必须把空状态切到结果区，否则结果写在隐藏控件里，用户以为按钮没反应
        self.wf_empty.setVisible(False)
        self.summary.setVisible(True)
        self.result.setVisible(True)
        self.result.setPlainText("\n".join(lines))
        han = len(re.findall(r"[\u4e00-\u9fff]", text))
        eng_words = len(re.findall(r"[A-Za-z]+", text))
        punct = len([ch for ch in text if not ch.isalnum() and not ch.isspace()])
        self.summary.setText(
            f"总字符 {len(text):,} · 汉字 {han:,} · 英文单词 {eng_words:,} · "
            f"标点/符号 {punct:,} · 分词后 {len(tokens):,} 个 · 去重后 {len(counter):,} 个词 · "
            f"已列出 TOP {min(topn, len(counter))}")
        self._rows_data = counter.most_common()

    def _export_csv(self):
        if not self._rows_data:
            self.toast("请先统计", "warn")
            return
        path, _ = QFileDialog.getSaveFileName(self.window(), "导出 CSV",
                                              os.path.expanduser("~/Documents/词频.csv"),
                                              "CSV (*.csv)")
        if not path:
            return
        with open(path, "w", encoding="utf-8-sig") as f:
            f.write("排名,词,次数,占比\n")
            total = sum(c for _w, c in self._rows_data) or 1
            for i, (word, cnt) in enumerate(self._rows_data, 1):
                f.write(f"{i},{word},{cnt},{cnt / total * 100:.2f}%\n")
        self.toast(f"已导出：{os.path.basename(path)}", "success")


MONO_R = 'font-family:Consolas,monospace;font-size:12.5px;'
