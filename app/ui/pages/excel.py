# -*- coding: utf-8 -*-
"""Excel 工具：Excel↔CSV 互转、多表合并"""
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QSpinBox,
                               QTabWidget, QVBoxLayout, QWidget)

from app.core import converters
from app.core.config import Config
from app.ui.pages.convert_base import ConvertPageBase
from app.ui.widgets import Card, PageTemplate, note_card


def _labeled(label: str, widget) -> QHBoxLayout:
    row = QHBoxLayout()
    lab = QLabel(label)
    lab.setObjectName("CardDesc")
    lab.setMinimumWidth(88)
    row.addWidget(lab)
    row.addWidget(widget, 1)
    return row


class ExcelToCsvPage(ConvertPageBase):
    page_id = "xls2csv"
    suffixes = [".xlsx", ".xlsm"]
    file_title = "Excel 工作簿"

    def __init__(self):
        super().__init__("Excel 转 CSV", "把 .xlsx 工作簿的每个工作表导出为 CSV 文件，自动处理编码与分隔符")
        self.run_btn.setText("开始转换")

    def add_options(self, lay):
        c = Card()
        l = c.layout()
        self.enc = QComboBox()
        self.enc.addItems(["UTF-8（带 BOM，Excel 打开不乱码）", "GBK（兼容旧系统）"])
        l.addLayout(_labeled("编码", self.enc))
        self.delim = QComboBox()
        self.delim.addItems(["逗号 ,（标准）", "分号 ;", "制表符 Tab"])
        l.addLayout(_labeled("分隔符", self.delim))
        lay.addWidget(c)

    def extra_jobs_kwargs(self) -> dict:
        return {"encoding": "utf-8-sig" if self.enc.currentIndex() == 0 else "gbk",
                "delimiter": [",", ";", "\t"][self.delim.currentIndex()]}

    def make_runner(self):
        def run(job):
            return converters.excel_to_csv(job["src"], job["out_dir"], job["encoding"],
                                           job["delimiter"], job.get("conflict", "rename"))
        return run


class CsvToExcelPage(ConvertPageBase):
    page_id = "csv2xlsx"
    suffixes = [".csv"]
    file_title = "CSV 文件"

    def __init__(self):
        super().__init__("CSV 转 Excel", "把 CSV 文件转换为 .xlsx，自动识别 UTF-8/GBK 编码与分隔符")
        self.run_btn.setText("开始转换")

    def add_options(self, lay):
        note_card(lay, [
            "自动识别编码（UTF-8 / GBK）和分隔符（逗号 / 分号 / Tab），无需手动设置。",
        ])

    def make_runner(self):
        def run(job):
            return converters.csv_to_excel(job["src"], job["out_dir"], job.get("conflict", "rename"))
        return run


class ExcelMergePage(ConvertPageBase):
    page_id = "xlsxmerge"
    suffixes = [".xlsx", ".xlsm"]
    file_title = "Excel 工作簿"
    allow_reorder = True

    def __init__(self):
        super().__init__("Excel 合并", "把多个结构相同的表格合并为一个（按第一个文件的表头对齐列）")
        self.run_btn.setText("开始合并")

    def add_options(self, lay):
        c = Card()
        l = c.layout()
        self.header_spin = QSpinBox()
        self.header_spin.setRange(1, 10)
        self.header_spin.setValue(1)
        self.header_spin.setSuffix(" 行")
        l.addLayout(_labeled("表头行数", self.header_spin))
        row = QHBoxLayout()
        lab = QLabel("合并后文件名")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("默认：合并结果.xlsx")
        row.addWidget(self.name_edit, 1)
        l.addLayout(row)
        lay.addWidget(c)

    def _collect_jobs(self) -> list[dict]:
        if not self.drop.paths:
            raise converters.UserError("请先添加需要合并的 Excel 文件")
        out_dir = self.out_picker.get_dir(self.drop.paths[0])
        name = self.name_edit.text().strip() or "合并结果"
        if not name.lower().endswith(".xlsx"):
            name += ".xlsx"
        return [dict(src=list(self.drop.paths), out_dir=out_dir,
                     header_rows=self.header_spin.value(),
                     name=name, conflict=Config.get("output/conflict", "rename"))]

    def make_runner(self):
        def run(job):
            import os
            dst = converters.resolve_conflict(os.path.join(job["out_dir"], job["name"]),
                                              job.get("conflict", "rename"))
            return converters.excel_merge(job["src"], dst, job["header_rows"])
        return run


class ExcelPage(PageTemplate):
    def __init__(self):
        super().__init__("Excel 工具", "Excel 与 CSV 互转、多表合并，离线处理无需安装 Office",
                         max_width=1400, no_scroll=True)
        tabs = QTabWidget()
        self.body.addWidget(tabs, 1)
        pages = [ExcelToCsvPage(), CsvToExcelPage(), ExcelMergePage()]
        for name, page in zip(("Excel → CSV", "CSV → Excel", "Excel 合并"), pages):
            page.set_compact()
            tabs.addTab(page, name)
