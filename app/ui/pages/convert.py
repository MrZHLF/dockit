# -*- coding: utf-8 -*-
"""Word→PDF / PDF→Word / Office→PDF 三个转换页面"""
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLineEdit

from app.core import converters
from app.ui.pages.convert_base import ConvertPageBase
from app.ui.widgets import Card


def _note_card(lay, lines: list[str]):
    """往选项布局中追加说明文字（轻量提示）"""
    from app.ui.widgets import note_card
    note_card(lay, lines)


class WordToPdfPage(ConvertPageBase):
    page_id = "w2p"
    suffixes = [".docx", ".doc", ".docm", ".rtf"]
    file_title = "Word 文档"

    def __init__(self):
        super().__init__("Word 转 PDF", "将 Word 文档转换为 PDF，保持排版与字体；支持批量转换")
        self.run_btn.setText("开始转换")

    def add_options(self, lay):
        # 引擎探测可能启动 Word COM（首-call ~1 秒），放后台线程，
        # 探测完成后回填标签 —— 否则首次点开本页会卡住 1 秒
        self._engine_lab = QLabel("当前转换引擎：检测中…")
        self._engine_lab.setObjectName("HintLabel")
        self._engine_lab.setWordWrap(True)
        lay.addWidget(self._engine_lab)
        _note_card(lay, [
            "安装 Microsoft Office 或 LibreOffice 可获得最高还原度；"
            "两者均未安装时自动使用内置离线引擎（基础样式）。",
            "支持格式：.docx / .doc / .docm / .rtf；旧版 .doc 与 .rtf 需要已安装 Office 或 LibreOffice。",
        ])
        from app.ui.worker import FnWorker

        def job():
            from app.core import converters as _cv
            return _cv.detect_word_engine()

        def done(engine):
            if isinstance(engine, str) and hasattr(self, "_engine_lab"):
                self._engine_lab.setText(f"当前转换引擎：{engine}")

        self._engine_worker = FnWorker(job)
        self._engine_worker.done.connect(done)
        self._engine_worker.start()

    def make_runner(self):
        def run(job):
            return converters.word_to_pdf(job["src"], job["out_dir"], job.get("conflict", "rename"))
        return run


class PdfToWordPage(ConvertPageBase):
    page_id = "p2w"
    suffixes = [".pdf"]
    file_title = "PDF 文档"

    def __init__(self):
        super().__init__("PDF 转 Word", "将 PDF 还原为可编辑的 .docx 文档，离线转换，文件不出电脑")
        self.run_btn.setText("开始转换")

    def add_options(self, lay):
        c = Card()
        l = c.layout_()
        row = QHBoxLayout()
        lab = QLabel("页码范围")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.pages_edit = QLineEdit()
        self.pages_edit.setPlaceholderText("全部页面（可选，例如：1-3,5,8-10）")
        row.addWidget(self.pages_edit, 1)
        l.addLayout(row)
        lay.addWidget(c)
        _note_card(lay, [
            "说明：基于版面分析还原文字、表格与段落；纯扫描件（图片型 PDF）无法提取文字。",
        ])

    def extra_jobs_kwargs(self) -> dict:
        return {"pages_spec": self.pages_edit.text()}

    def make_runner(self):
        def run(job):
            return converters.pdf_to_word(job["src"], job["out_dir"],
                                          job.get("conflict", "rename"),
                                          job.get("pages_spec", ""))
        return run


class OfficeToPdfPage(ConvertPageBase):
    page_id = "o2p"
    suffixes = [".xlsx", ".xls", ".pptx", ".ppt"]
    file_title = "Excel / PowerPoint"

    def __init__(self):
        super().__init__("Office 转 PDF", "将 Excel 表格、PowerPoint 演示文稿一键导出为 PDF")
        self.run_btn.setText("开始导出")

    def add_options(self, lay):
        _note_card(lay, [
            "说明：此功能调用本机 Microsoft Office 导出，效果与 Office 里“另存为 PDF”一致，需要已安装 Office。",
        ])

    def make_runner(self):
        def run(job):
            return converters.office_to_pdf(job["src"], job["out_dir"], job.get("conflict", "rename"))
        return run
