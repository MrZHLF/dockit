# -*- coding: utf-8 -*-
"""PDF 工具箱：合并、拆分"""
import os

from PySide6.QtCore import Qt
from PySide6.QtCore import QSize as _QSize
from PySide6.QtGui import QIcon as _QIcon
from PySide6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QSpinBox,
                               QTabWidget, QVBoxLayout, QWidget)

from app.core import converters
from app.core.config import Config
from app.ui.pages.convert_base import ConvertPageBase
from app.ui.widgets import (Card, DropList, OutputDirPicker, PageTemplate, BusyBar,
                            ghost_btn, note_card, primary_btn)
from app.ui.worker import JobWorker


class PdfMergePage(PageTemplate):
    def __init__(self):
        super().__init__("PDF 合并", "把多个 PDF 按顺序合并成一个文件，可拖拽调整先后次序",
                         max_width=1400)
        self.worker = None
        self.last_output = ""
        self._ok = 0
        self._failed = False

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        left_card, l1 = self.card("① 添加 PDF（按从上到下的顺序合并）")
        self.drop = DropList([".pdf"], allow_reorder=True, single=False,
                             hint="将多个 PDF 拖拽到此处（也可拖入整个文件夹）")
        l1.addWidget(self.drop, 1)
        cols.addWidget(left_card, 5)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(14)
        cols.addWidget(right, 4)

        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("② 保存位置")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        d2 = QLabel("结果保存到指定文件夹")
        d2.setObjectName("CardDesc")
        l2.addWidget(d2)
        self.out_picker = OutputDirPicker()
        l2.addWidget(self.out_picker)
        row = QHBoxLayout()
        lab = QLabel("合并后文件名")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText("默认：合并结果.pdf")
        row.addWidget(self.name_edit, 1)
        l2.addLayout(row)
        rl.addWidget(c2)

        c3 = Card()
        l3 = c3.layout()
        run_row = QHBoxLayout()
        self.run_btn = primary_btn("开始合并", "play")
        self.run_btn.setFixedHeight(38)
        self.run_btn.clicked.connect(self._run)
        run_row.addWidget(self.run_btn)
        run_row.addStretch(1)
        self.open_btn = ghost_btn("打开输出文件夹", "open")
        self.open_btn.setEnabled(False)
        self.open_btn.clicked.connect(self._open_out)
        run_row.addWidget(self.open_btn)
        l3.addLayout(run_row)
        self.busy = BusyBar()
        l3.addWidget(self.busy)
        self.status = QLabel("就绪")
        self.status.setObjectName("HintLabel")
        l3.addWidget(self.status)
        rl.addWidget(c3)
        rl.addStretch(1)

    def _open_out(self):
        import subprocess
        if self.last_output:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self.last_output)])

    def _run(self):
        if len(self.drop.paths) < 2:
            self.toast("请至少添加 2 个 PDF 文件", "warn")
            return
        try:
            out_dir = self.out_picker.get_dir(self.drop.paths[0])
        except converters.UserError as e:
            self.toast(str(e), "warn")
            return
        self.out_picker.persist()
        name = self.name_edit.text().strip() or "合并结果"
        if not name.lower().endswith(".pdf"):
            name += ".pdf"
        dst = converters.resolve_conflict(os.path.join(out_dir, name),
                                          Config.get("output/conflict", "rename"))
        self.run_btn.setEnabled(False)
        self.busy.start()
        self.status.setText(f"正在合并 {len(self.drop.paths)} 个文件…")
        jobs = list(self.drop.paths)

        def runner(job_paths):
            return converters.pdf_merge(job_paths, dst)

        try:
            self.worker = JobWorker([jobs], runner, self)
            self.worker.sig_result.connect(self._on_result)
            self.worker.sig_done.connect(self._done)
            self.worker.start()
        except Exception as e:
            self.busy.stop()
            self.run_btn.setEnabled(True)
            self.status.setText(f"任务启动失败：{e}")

    def _on_result(self, i: int, status: str, msg: str, engine: str):
        if status == "ok":
            self.last_output = msg
            self.status.setText("合并完成")
        else:
            self.status.setText(f"合并失败：{msg}")
            self._failed = True

    def _done(self):
        self.run_btn.setEnabled(True)
        self.busy.stop()
        if getattr(self, "_failed", False):
            self.toast("合并失败，请检查文件是否加密或损坏", "error")
            self._failed = False
            return
        Config.bump("stat/converted", 1)
        self.open_btn.setEnabled(True)
        self.drop.clear()   # 合并产物是一个新 PDF，源列表整体消费完毕
        self.toast("合并完成，文件列表已清空", "success")


class PdfSplitPage(ConvertPageBase):
    page_id = "pdfsplit"
    suffixes = [".pdf"]
    file_title = "PDF 文档"
    single = True

    def __init__(self):
        super().__init__("PDF 拆分", "按页码范围或固定页数把一个 PDF 拆成多个文件")
        self.run_btn.setText("开始拆分")

    def add_options(self, lay):
        c = Card()
        l = c.layout_()
        row = QHBoxLayout()
        lab = QLabel("拆分方式")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.mode = QComboBox()
        self.mode.addItems(["按页码范围（如 1-3,5 → 2 个文件）", "每 N 页拆分为一个文件"])
        row.addWidget(self.mode, 1)
        l.addLayout(row)
        row2 = QHBoxLayout()
        lab2 = QLabel("参数")
        lab2.setObjectName("CardDesc")
        row2.addWidget(lab2)
        self.spec = QLineEdit()
        self.spec.setPlaceholderText("页码范围，例如：1-3,4,7-9")
        row2.addWidget(self.spec, 1)
        self.n_spin = QSpinBox()
        self.n_spin.setRange(1, 5000)
        self.n_spin.setValue(1)
        self.n_spin.setSuffix(" 页/份")
        self.n_spin.setVisible(False)
        row2.addWidget(self.n_spin)
        l.addLayout(row2)
        lay.addWidget(c)
        self.mode.currentIndexChanged.connect(self._sync_mode)

    def _sync_mode(self, i):
        self.spec.setVisible(i == 0)
        self.n_spin.setVisible(i == 1)

    def extra_jobs_kwargs(self) -> dict:
        mode = "ranges" if self.mode.currentIndex() == 0 else "every"
        spec = self.spec.text() if mode == "ranges" else str(self.n_spin.value())
        return {"mode": mode, "spec": spec}

    def make_runner(self):
        def run(job):
            outs, _ = converters.pdf_split(job["src"], job["out_dir"], job["mode"],
                                           job["spec"], job.get("conflict", "rename"))
            return outs[0], f"共 {len(outs)} 个文件"
        return run


# ================================================================ 页面编辑 / 加密解密 / 压缩

class PdfEditPage(ConvertPageBase):
    page_id = "pdfedit"
    suffixes = [".pdf"]
    file_title = "PDF 文档"
    single = True

    def __init__(self):
        super().__init__("PDF 页面编辑", "删除不需要的页面，或把指定页面旋转摆正")
        self.run_btn.setText("执行操作")

    def add_options(self, lay):
        c = Card()
        l = c.layout()
        row = QHBoxLayout()
        lab = QLabel("操作")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.op = QComboBox()
        self.op.addItems(["删除指定页", "顺时针旋转指定页 90°", "顺时针旋转指定页 180°", "顺时针旋转指定页 270°"])
        row.addWidget(self.op, 1)
        l.addLayout(row)
        row2 = QHBoxLayout()
        lab2 = QLabel("页码范围")
        lab2.setObjectName("CardDesc")
        row2.addWidget(lab2)
        self.spec = QLineEdit()
        self.spec.setPlaceholderText("例如：2,5-7（删除或旋转这些页）")
        row2.addWidget(self.spec, 1)
        browse = ghost_btn("浏览页面", "eye")
        browse.setToolTip("缩略图预览每一页，勾选后自动填入页码范围")
        browse.clicked.connect(self._browse_pages)
        row2.addWidget(browse)
        l.addLayout(row2)
        lay.addWidget(c)
        note_card(lay, ["提示：页码为文档中显示的页码；操作会生成新文件，不修改原文件。"])

    def _browse_pages(self):
        """缩略图浏览 PDF 页面，勾选页自动填入页码范围"""
        paths = self.drop.paths
        if not paths:
            self.toast("请先添加 PDF 文件", "warn")
            return
        try:
            import pymupdf as fitz
        except ImportError:
            import fitz
        doc = fitz.open(paths[0])
        from PySide6.QtGui import QPixmap, QImage
        from PySide6.QtWidgets import (QDialog, QListWidget, QListWidgetItem,
                                       QDialogButtonBox, QVBoxLayout)
        dlg = QDialog(self.window())
        dlg.setWindowTitle(f"选择页面（共 {len(doc)} 页）")
        dlg.resize(760, 560)
        lay = QVBoxLayout(dlg)
        listw = QListWidget()
        listw.setViewMode(QListWidget.IconMode)
        listw.setIconSize(_QSize(120, 160))
        listw.setResizeMode(QListWidget.Adjust)
        listw.setSelectionMode(QListWidget.MultiSelection)
        zoom = 120 / 595
        for i, page in enumerate(doc):
            pix = page.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
            img = QImage(pix.samples, pix.width, pix.height,
                         pix.stride, QImage.Format_RGB888)
            it = QListWidgetItem(f"第 {i + 1} 页")
            it.setIcon(_QIcon(QPixmap.fromImage(img)))
            it.setSelected((i == 0))
            listw.addItem(it)
        doc.close()
        lay.addWidget(listw, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(dlg.accept)
        bb.rejected.connect(dlg.reject)
        lay.addWidget(bb)
        if dlg.exec() != QDialog.Accepted:
            return
        pages = sorted(it.row + 1 for it in listw.selectedItems())
        self.spec.setText(",".join(str(x) for x in pages))

    def extra_jobs_kwargs(self) -> dict:
        angles = [90, 180, 270]
        mode = "delete" if self.op.currentIndex() == 0 else "rotate"
        angle = angles[self.op.currentIndex() - 1] if mode == "rotate" else 0
        return {"mode": mode, "spec": self.spec.text(), "angle": angle}

    def make_runner(self):
        def run(job):
            if job["mode"] == "delete":
                return converters.pdf_delete_pages(job["src"], job["out_dir"],
                                                   job["spec"], job.get("conflict", "rename"))
            return converters.pdf_rotate(job["src"], job["out_dir"], job["spec"],
                                         job["angle"], job.get("conflict", "rename"))
        return run


class PdfSecurityPage(ConvertPageBase):
    page_id = "pdfsec"
    suffixes = [".pdf"]
    file_title = "PDF 文档"
    single = True

    def __init__(self):
        super().__init__("PDF 加密与解密", "给 PDF 设置打开密码（AES-256），或移除已知密码")
        self.run_btn.setText("执行操作")

    def add_options(self, lay):
        c = Card()
        l = c.layout()
        row = QHBoxLayout()
        lab = QLabel("操作")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.op = QComboBox()
        self.op.addItems(["加密（设置打开密码）", "解密（移除密码）"])
        row.addWidget(self.op, 1)
        l.addLayout(row)
        row2 = QHBoxLayout()
        lab2 = QLabel("密码")
        lab2.setObjectName("CardDesc")
        row2.addWidget(lab2)
        self.pwd = QLineEdit()
        self.pwd.setPlaceholderText("加密时输入要设置的密码；解密时输入原密码")
        row2.addWidget(self.pwd, 1)
        l.addLayout(row2)
        lay.addWidget(c)
        note_card(lay, ["安全说明：密码仅用于本地处理，不会被保存或上传。加密采用 AES-256。"])

    def extra_jobs_kwargs(self) -> dict:
        return {"mode": "encrypt" if self.op.currentIndex() == 0 else "decrypt",
                "password": self.pwd.text()}

    def make_runner(self):
        def run(job):
            if job["mode"] == "encrypt":
                return converters.pdf_encrypt(job["src"], job["out_dir"], job["password"],
                                              job.get("conflict", "rename"))
            return converters.pdf_decrypt(job["src"], job["out_dir"], job["password"],
                                          job.get("conflict", "rename"))
        return run


class PdfCompressPage(ConvertPageBase):
    page_id = "pdfcompress"
    suffixes = [".pdf"]
    file_title = "PDF 文档"
    single = True

    def __init__(self):
        super().__init__("PDF 压缩", "清理冗余数据、压缩图片与字体，减小 PDF 体积")
        self.run_btn.setText("开始压缩")

    def add_options(self, lay):
        note_card(lay, ["说明：无损压缩优化文档结构，不会降低文字清晰度；已充分优化的文件可能不再变小。"])

    def make_runner(self):
        def run(job):
            return converters.pdf_compress(job["src"], job["out_dir"], job.get("conflict", "rename"))
        return run


class PdfWatermarkPage(ConvertPageBase):
    page_id = "pdfwm"
    suffixes = [".pdf"]
    file_title = "PDF 文档"
    single = False

    def __init__(self):
        super().__init__("PDF 加水印", "平铺文字水印（如「内部资料」「公司名」），角度/透明度可调")
        self.run_btn.setText("添加水印")

    def add_options(self, lay):
        c = Card()
        l = c.layout()
        row = QHBoxLayout()
        lab = QLabel("水印文字")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.text = QLineEdit()
        self.text.setPlaceholderText("例如：内部资料 · 禁止外传")
        row.addWidget(self.text, 1)
        l.addLayout(row)
        row2 = QHBoxLayout()
        lab2 = QLabel("字号")
        lab2.setObjectName("CardDesc")
        row2.addWidget(lab2)
        self.size = QSpinBox()
        self.size.setRange(12, 96)
        self.size.setValue(40)
        row2.addWidget(self.size)
        lab3 = QLabel("透明度 %")
        lab3.setObjectName("CardDesc")
        row2.addWidget(lab3)
        self.opacity = QSpinBox()
        self.opacity.setRange(3, 60)
        self.opacity.setValue(12)
        row2.addWidget(self.opacity)
        lab4 = QLabel("角度")
        lab4.setObjectName("CardDesc")
        row2.addWidget(lab4)
        self.angle = QComboBox()
        self.angle.addItems(["45°", "30°", "60°", "0°"])
        row2.addWidget(self.angle)
        l.addLayout(row2)
        lay.addWidget(c)
        note_card(lay, ["水印以斜角平铺每一页，浅灰蓝色、可调透明度；支持中文。"])

    def make_runner(self):
        text = self.text.text().strip()
        size = int(self.size.value())
        op = int(self.opacity.value())
        angle = int(self.angle.currentText().rstrip("°"))
        def run(job):
            return converters.pdf_watermark(job["src"], job["out_dir"], text,
                                            size, op, angle, job.get("conflict", "rename"))
        return run


class PdfPageNumPage(ConvertPageBase):
    page_id = "pdfnum"
    suffixes = [".pdf"]
    file_title = "PDF 文档"
    single = False

    def __init__(self):
        super().__init__("PDF 加页码", "批量添加页码，多种样式与位置，支持「第 x 页 / 共 N 页」")
        self.run_btn.setText("添加页码")

    def add_options(self, lay):
        c = Card()
        l = c.layout()
        row = QHBoxLayout()
        lab = QLabel("样式")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.page_style = QComboBox()   # 旧名 self.style 遮蔽 QWidget.style() 方法，运行时切主题会炸
        self.page_style.addItems(["{n} / {N}", "第 {n} 页 / 共 {N} 页", "第 {n} 页", "- {n} -", "{n}"])
        row.addWidget(self.page_style, 1)
        l.addLayout(row)
        row2 = QHBoxLayout()
        lab2 = QLabel("位置")
        lab2.setObjectName("CardDesc")
        row2.addWidget(lab2)
        self.pos = QComboBox()
        self.pos.addItems(["底部居中", "底部居右", "底部居左", "顶部居中", "顶部居右"])
        row2.addWidget(self.pos, 1)
        lab3 = QLabel("起始页码")
        lab3.setObjectName("CardDesc")
        row2.addWidget(lab3)
        self.start = QSpinBox()
        self.start.setRange(0, 9999)
        self.start.setValue(1)
        row2.addWidget(self.start)
        l.addLayout(row2)
        lay.addWidget(c)
        note_card(lay, ["{n} 代表当前页码，{N} 代表总页数；适合报告、合同、试卷排版。"])

    def make_runner(self):
        style = self.page_style.currentText()
        pos = self.pos.currentText()
        start = int(self.start.value())
        def run(job):
            return converters.pdf_page_numbers(job["src"], job["out_dir"], style, pos,
                                               start, 9, job.get("conflict", "rename"))
        return run


class PdfNupPage(ConvertPageBase):
    page_id = "pdfnup"
    suffixes = [".pdf"]
    file_title = "PDF 文档"
    single = False

    def __init__(self):
        super().__init__("多页合一打印", "2/4/6/9 页合并到一张 A4，矢量拼接无损画质，省纸省墨")
        self.run_btn.setText("开始合并")

    def add_options(self, lay):
        c = Card()
        l = c.layout()
        row = QHBoxLayout()
        lab = QLabel("合并模式")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.mode = QComboBox()
        self.mode.addItems(["4合1", "2合1", "6合1", "9合1"])
        row.addWidget(self.mode, 1)
        self.border = QComboBox()
        self.border.addItems(["显示分格线", "不加线"])
        row.addWidget(self.border, 1)
        l.addLayout(row)
        lay.addWidget(c)
        note_card(lay, ["矢量拼接（非截图），放大不糊；适合讲义、试卷、绘本省纸打印。"])

    def make_runner(self):
        mode = self.mode.currentText()
        border = self.border.currentIndex() == 0
        def run(job):
            return converters.pdf_nup(job["src"], job["out_dir"], mode, 8.0, border,
                                      job.get("conflict", "rename"))
        return run


class PdfSearchablePage(ConvertPageBase):
    page_id = "pdfsearch"
    suffixes = [".pdf"]
    file_title = "PDF 文档"
    single = True

    def __init__(self):
        super().__init__("OCR 可搜索化", "给扫描版 PDF 添加不可见文字层，使其可搜索/可复制")
        self.run_btn.setText("开始处理")

    def add_options(self, lay):
        c = Card()
        l = c.layout()
        note_card(l, ["使用 OCR 识别扫描页上的文字，以不可见方式叠加到原始页面上。"
                      "处理后可全文搜索和复制文字，原始画面不变。"])
        lay.addWidget(c)

    def make_runner(self):
        def run(job):
            from app.core.ocr import make_searchable_pdf
            import os
            from app.core.converters.common import resolve_conflict
            src = job["src"]
            stem = os.path.splitext(os.path.basename(src))[0]
            dst = resolve_conflict(os.path.join(job["out_dir"], f"{stem}_可搜索.pdf"),
                                   job.get("conflict", "rename"))
            n = make_searchable_pdf(src, dst)
            return dst, f"{n} 页已可搜索"
        return run


class PdfKitPage(PageTemplate):
    """PDF 工具箱容器：8 个子功能标签页"""

    def __init__(self):
        super().__init__("PDF 工具箱", "合并、拆分、页面编辑、加密解密、压缩、水印、页码、多页合一",
                         max_width=1400, no_scroll=True)
        tabs = QTabWidget()
        self.body.addWidget(tabs, 1)
        pages = [PdfMergePage(), PdfSplitPage(), PdfEditPage(),
                 PdfSecurityPage(), PdfCompressPage(), PdfWatermarkPage(), PdfPageNumPage(),
                 PdfNupPage(), PdfSearchablePage()]
        for name, page in zip(("合并", "拆分", "页面编辑", "加密解密", "压缩", "水印", "页码",
                               "多页合一", "OCR 可搜索"), pages):
            page.set_compact()
            tabs.addTab(page, name)
