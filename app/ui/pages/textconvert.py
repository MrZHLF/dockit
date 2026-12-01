# -*- coding: utf-8 -*-
"""文本文档转换：PDF/Word → TXT，TXT/Markdown/HTML → PDF"""
from PySide6.QtWidgets import QTabWidget, QVBoxLayout

from app.core import converters
from app.ui.pages.convert_base import ConvertPageBase
from app.ui.widgets import PageTemplate, note_card


class PdfToTextPage(ConvertPageBase):
    page_id = "pdf2txt"
    suffixes = [".pdf"]
    file_title = "PDF 文档"

    def __init__(self):
        super().__init__("PDF 转文本", "提取 PDF 中的全部文字为 .txt，按页分段，适合资料整理")
        self.run_btn.setText("开始提取")

    def make_runner(self):
        def run(job):
            return converters.pdf_to_text(job["src"], job["out_dir"], job.get("conflict", "rename"))
        return run


class WordToTextPage(ConvertPageBase):
    page_id = "docx2txt"
    suffixes = [".docx", ".docm"]
    file_title = "Word 文档"

    def __init__(self):
        super().__init__("Word 转文本", "提取 Word 文档的段落与表格内容为 .txt 纯文本")
        self.run_btn.setText("开始提取")

    def make_runner(self):
        def run(job):
            return converters.docx_to_text(job["src"], job["out_dir"], job.get("conflict", "rename"))
        return run


class TxtToPdfPage(ConvertPageBase):
    page_id = "txt2pdf"
    suffixes = [".txt"]
    file_title = "文本文件"

    def __init__(self):
        super().__init__("文本转 PDF", "把 .txt 文本排版为 A4 PDF，自动识别 UTF-8 / GBK 编码")
        self.run_btn.setText("开始转换")

    def add_options(self, lay):
        note_card(lay, ["说明：A4 版面、微软雅黑排版；中文与英文混排均可。"])

    def make_runner(self):
        def run(job):
            return converters.txt_to_pdf(job["src"], job["out_dir"], job.get("conflict", "rename"))
        return run


class HtmlToPdfPage(ConvertPageBase):
    page_id = "html2pdf"
    suffixes = [".html", ".htm"]
    file_title = "HTML 文件"

    def __init__(self):
        super().__init__("HTML 转 PDF", "把网页 HTML 文件排版为 A4 PDF（标题/段落/表格/图片）")
        self.run_btn.setText("开始转换")

    def add_options(self, lay):
        note_card(lay, ["说明：适合保存网页文章、接口文档；不支持复杂 CSS 样式与 JavaScript。"])

    def make_runner(self):
        def run(job):
            return converters.html_to_pdf(job["src"], job["out_dir"], job.get("conflict", "rename"))
        return run


class MarkdownToPdfPage(ConvertPageBase):
    page_id = "md2pdf"
    suffixes = [".md", ".markdown"]
    file_title = "Markdown 文件"

    def __init__(self):
        super().__init__("Markdown 转 PDF", "把 Markdown 笔记排版为 A4 PDF，支持表格与代码块")
        self.run_btn.setText("开始转换")

    def add_options(self, lay):
        note_card(lay, ["支持：标题、列表、表格、代码块、引用、粗斜体。"])

    def make_runner(self):
        def run(job):
            return converters.markdown_to_pdf(job["src"], job["out_dir"], job.get("conflict", "rename"))
        return run


class TextConvertPage(PageTemplate):
    def __init__(self):
        super().__init__("文本文档转换", "纯文本 / Markdown / HTML 与 PDF、Word 之间的轻量转换，全部离线",
                         max_width=1400, no_scroll=True)
        tabs = QTabWidget()
        self.body.addWidget(tabs, 1)
        pages = [PdfToTextPage(), WordToTextPage(), TxtToPdfPage(),
                 MarkdownToPdfPage(), HtmlToPdfPage()]
        for name, page in zip(("PDF → 文本", "Word → 文本", "文本 → PDF",
                               "Markdown → PDF", "HTML → PDF"), pages):
            page.set_compact()
            tabs.addTab(page, name)
