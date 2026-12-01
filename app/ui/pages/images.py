# -*- coding: utf-8 -*-
"""图片工具：格式转换与压缩 / 裁剪 / 图片合成 PDF / PDF 转图片 / 水印 / Base64"""
import os

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QSlider, QTabWidget,
                               QVBoxLayout, QWidget)

from app.core import converters, imagefx
from app.core.config import Config
from app.ui.theme import ThemeManager
from app.ui.pages.convert_base import ConvertPageBase
from app.ui.worker import FnWorker
from app.ui.widgets import (BusyBar,
                            Card,
                            DropList,
                            OutputDirPicker,
                            PageTemplate,
                            copy_btn,
                            ghost_btn,
                            note_card,
                            primary_btn,
                            soft_btn)
from app.ui.worker import JobWorker

IMG_SUFFIXES = [".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff", ".ico"]


class CropCanvas(QWidget):
    """图片裁剪画布：等比缩放显示图片，鼠标拖拽框选裁剪区域（支持比例约束）"""
    selection_changed = Signal(bool)   # 是否存在有效选区

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(300)
        self.setAcceptDrops(True)
        self.setCursor(Qt.CrossCursor)
        self._img: QImage | None = None
        self._path: str = ""
        self._scale = 1.0
        self._dx = self._dy = 0.0     # 图片在画布内的绘制偏移（居中留白）
        self._rect = QRectF()         # 选区（画布坐标）
        self._dragging = False
        self._start = QPointF()
        self._ratio: tuple | None = None   # (w, h) 或 None=自由

    # ---- 数据 ----
    def load_path(self, path: str) -> bool:
        img = QImage(path)
        if img.isNull():
            return False
        self._img = img
        self._path = path
        self._rect = QRectF()
        self._fit()
        self.selection_changed.emit(False)
        self.update()
        return True

    def set_result(self, img: QImage, path: str = ""):
        """裁剪后把结果作为当前图片继续编辑"""
        self._img = img
        self._path = path or self._path
        self._rect = QRectF()
        self._fit()
        self.selection_changed.emit(False)
        self.update()

    def clear(self):
        self._img = None
        self._path = ""
        self._rect = QRectF()
        self.selection_changed.emit(False)
        self.update()

    def set_ratio(self, ratio):
        self._ratio = ratio
        self._rect = QRectF()
        self.selection_changed.emit(False)
        self.update()

    def has_selection(self) -> bool:
        return self._rect.isValid() and self._rect.width() > 4 and self._rect.height() > 4

    def image_size(self):
        return (self._img.width(), self._img.height()) if self._img else None

    def selection_size(self):
        if not self.has_selection():
            return None
        return (round(self._rect.width() / self._scale),
                round(self._rect.height() / self._scale))

    def crop(self) -> QImage | None:
        """按选区裁剪，返回裁剪后的 QImage"""
        if not (self._img and self.has_selection()):
            return None
        x = (self._rect.x() - self._dx) / self._scale
        y = (self._rect.y() - self._dy) / self._scale
        w = self._rect.width() / self._scale
        h = self._rect.height() / self._scale
        target = QRectF(0, 0, self._img.width(), self._img.height()).intersected(
            QRectF(x, y, w, h).normalized())
        if target.isEmpty():
            return None
        return self._img.copy(target.toRect())

    # ---- 布局 ----
    def _fit(self):
        if not self._img:
            return
        aw = max(40, self.width() - 24)
        ah = max(40, self.height() - 24)
        self._scale = min(aw / self._img.width(), ah / self._img.height(), 1.0)
        self._dx = (self.width() - self._img.width() * self._scale) / 2
        self._dy = (self.height() - self._img.height() * self._scale) / 2

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._rect = QRectF()   # 尺寸变化后旧选区坐标失真，复位
        self._fit()
        self.selection_changed.emit(False)

    # ---- 拖放打开 ----
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for url in e.mimeData().urls():
            p = url.toLocalFile()
            if os.path.splitext(p)[1].lower() in IMG_SUFFIXES and self.load_path(p):
                break

    # ---- 鼠标框选 ----
    def mousePressEvent(self, e):
        if not self._img:
            return
        self._dragging = True
        self._start = e.position()
        self._rect = QRectF()
        self.selection_changed.emit(False)
        self.update()

    def mouseMoveEvent(self, e):
        if not (self._dragging and self._img):
            return
        self._rect = self._constrain(self._build_rect(self._start, e.position()))
        self.selection_changed.emit(self.has_selection())
        self.update()

    def mouseReleaseEvent(self, e):
        self._dragging = False
        self.selection_changed.emit(self.has_selection())
        self.update()

    def _build_rect(self, a: QPointF, b: QPointF) -> QRectF:
        if not self._ratio:
            return QRectF(a, b).normalized()
        rw, rh = self._ratio
        w = abs(b.x() - a.x())
        h = w * rh / rw
        # 以拖动方向决定锚点，保证比例
        rect = QRectF(a.x(), a.y(), w if b.x() >= a.x() else -w,
                      h if b.y() >= a.y() else -h).normalized()
        # 高度不够时按高度反推宽度
        max_h = abs(b.y() - a.y())
        if abs(rect.height()) > 0 and max_h < rect.height():
            hh = max_h
            ww = hh * rw / rh
            rect = QRectF(a.x(), a.y(), ww if b.x() >= a.x() else -ww,
                          hh if b.y() >= a.y() else -hh).normalized()
        return rect

    def _constrain(self, r: QRectF) -> QRectF:
        """把选区限制在图片绘制范围内"""
        img_rect = QRectF(self._dx, self._dy,
                          self._img.width() * self._scale,
                          self._img.height() * self._scale)
        r = r.intersected(img_rect)
        if self._ratio and r.width() > 1 and r.height() > 1:
            rw, rh = self._ratio
            if abs(r.width() / r.height() - rw / rh) > 0.01:
                h = r.width() * rh / rw
                if self._dy + self._img.height() * self._scale >= r.y() + h:
                    r.setHeight(h)
                else:
                    r.setHeight(img_rect.bottom() - r.y())
                    r.setWidth(r.height() * rw / rh)
        return r

    # ---- 绘制 ----
    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        pal = ThemeManager.instance().pal
        p.fillRect(self.rect(), QColor(pal["chip_bg"]))
        if not self._img:
            p.setPen(QColor(pal["text_dim"]))
            f = p.font()
            f.setPointSize(11)
            p.setFont(f)
            p.drawText(self.rect(), Qt.AlignCenter,
                       "把图片拖到这里，或点击上方「选择图片」\n\n在图上按住鼠标左键拖拽，框选要保留的区域")
            p.end()
            return
        target = QRectF(self._dx, self._dy,
                        self._img.width() * self._scale,
                        self._img.height() * self._scale)
        p.drawImage(target, self._img)
        # 选区外压暗（四条矩形带，选区内保持原图亮度）
        if self.has_selection():
            dark = QColor(0, 0, 0, 110)
            p.setPen(Qt.NoPen)
            p.setBrush(dark)
            sel = self._rect.intersected(target)
            p.drawRect(QRectF(target.x(), target.y(), target.width(), sel.y() - target.y()))
            p.drawRect(QRectF(target.x(), sel.bottom(), target.width(),
                              target.bottom() - sel.bottom()))
            p.drawRect(QRectF(target.x(), sel.y(), sel.x() - target.x(), sel.height()))
            p.drawRect(QRectF(sel.right(), sel.y(), target.right() - sel.right(), sel.height()))
            p.setBrush(Qt.NoBrush)
            pen = QPen(QColor(pal["accent"]), 2, Qt.DashLine)
            p.setPen(pen)
            p.drawRect(self._rect)
            # 三等分参考线
            p.setPen(QPen(QColor(255, 255, 255, 60), 1, Qt.DotLine))
            for i in (1, 2):
                p.drawLine(QPointF(self._rect.x() + self._rect.width() * i / 3, self._rect.y()),
                           QPointF(self._rect.x() + self._rect.width() * i / 3, self._rect.bottom()))
                p.drawLine(QPointF(self._rect.x(), self._rect.y() + self._rect.height() * i / 3),
                           QPointF(self._rect.right(), self._rect.y() + self._rect.height() * i / 3))
        else:
            pen = QPen(QColor(pal["border_strong"]), 1)
            p.setPen(pen)
            p.drawRect(target)
        p.end()


def _labeled_row(label: str, widget, sub: str = "") -> QHBoxLayout:
    row = QHBoxLayout()
    lab = QLabel(label)
    lab.setObjectName("CardDesc")
    lab.setMinimumWidth(88)
    row.addWidget(lab)
    row.addWidget(widget, 1)
    if sub:
        sl = QLabel(sub)
        sl.setObjectName("HintLabel")
        row.addWidget(sl)
    return row


class ImagesPage(PageTemplate):
    def __init__(self):
        super().__init__("图片工具", "格式转换、压缩、裁剪、水印、图片与 PDF 互转，全部本地处理", max_width=1400,
                         no_scroll=True)
        self.worker = None
        self.last_output = ""
        self._ok = self._fail = 0

        self.tabs = QTabWidget()
        self.body.addWidget(self.tabs, 1)
        self.tabs.addTab(self._wrap_scroll(self._tab_convert()), "格式转换 / 压缩")
        self.tabs.addTab(self._wrap_scroll(self._tab_to_pdf()), "图片合成 PDF")
        self.tabs.addTab(self._wrap_scroll(self._tab_pdf_to_img()), "PDF 转图片")
        self.tabs.addTab(self._wrap_scroll(self._tab_watermark()), "图片加水印")
        self.tabs.addTab(self._wrap_scroll(self._tab_exif()), "EXIF 信息")
        self.tabs.addTab(self._wrap_scroll(self._tab_crop()), "图片裁剪")
        self.tabs.addTab(self._wrap_scroll(self._tab_b64()), "图片 ⇄ Base64")
        self.tabs.currentChanged.connect(self._sync_run)

        bottom = QHBoxLayout()
        bottom.setSpacing(14)
        c2 = Card()
        l2 = c2.layout_()
        t2 = QLabel("保存位置")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        d2 = QLabel("所有结果保存到指定文件夹")
        d2.setObjectName("CardDesc")
        l2.addWidget(d2)
        self.out_picker = OutputDirPicker()
        l2.addWidget(self.out_picker)
        bottom.addWidget(c2, 5)

        c3 = Card()
        l3 = c3.layout_()
        t3 = QLabel("执行")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        run_row = QHBoxLayout()
        self.run_btn = primary_btn("开始处理", "play")
        self.run_btn.setFixedHeight(38)
        self.run_btn.clicked.connect(self._run)
        run_row.addWidget(self.run_btn)
        self.open_btn = soft_btn("打开输出文件夹", "open")
        self.open_btn.setToolTip("处理完成后可点击，定位到最近输出的文件")
        self.open_btn.setEnabled(False)
        self.open_btn.clicked.connect(self._open_out)
        run_row.addWidget(self.open_btn)
        run_row.addStretch(1)
        l3.addLayout(run_row)
        self.busy = BusyBar()
        l3.addWidget(self.busy)
        self.status = QLabel("就绪 · 等待任务")
        self.status.setObjectName("HintLabel")
        l3.addWidget(self.status)
        bottom.addWidget(c3, 4)
        self.body.addLayout(bottom)
        self._sync_run(0)

    def _sync_run(self, tab_index: int):
        """Base64 / 裁剪页为交互式，无批量执行按钮"""
        self.run_btn.setVisible(tab_index not in (4, 5))

    # ---------- Tab 1：格式转换/压缩 ----------
    def _tab_convert(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        self.img_drop = DropList(IMG_SUFFIXES, hint="将图片拖拽到此处，支持 PNG / JPG / WebP / BMP 等格式")
        lay.addWidget(self.img_drop)
        c = Card()
        l = c.layout_()
        self.target_fmt = QComboBox()
        self.target_fmt.addItems(["PNG（无损）", "JPG（体积小）", "WebP（更小）", "BMP", "TIFF"])
        l.addLayout(_labeled_row("目标格式", self.target_fmt))
        qrow = QHBoxLayout()
        qlab = QLabel("压缩质量")
        qlab.setObjectName("CardDesc")
        qrow.addWidget(qlab)
        self.quality = QSlider(Qt.Horizontal)
        self.quality.setRange(10, 100)
        self.quality.setValue(88)
        self.quality_lab = QLabel("88")
        self.quality.valueChanged.connect(lambda v: self.quality_lab.setText(str(v)))
        qrow.addWidget(self.quality, 1)
        qrow.addWidget(self.quality_lab)
        l.addLayout(qrow)
        self.max_width = QComboBox()
        self.max_width.addItems(["保持原始尺寸", "限制最长边 4K（3840）", "1920", "1280", "800"])
        self.max_width.setCurrentIndex(0)
        l.addLayout(_labeled_row("尺寸调整", self.max_width))
        lay.addWidget(c)
        return w

    # ---------- Tab 2：图片合成 PDF ----------
    def _tab_to_pdf(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        self.topdf_drop = DropList(IMG_SUFFIXES, allow_reorder=True,
                                   hint="把多张图片按顺序合并为一个 PDF（可拖动调整顺序）")
        lay.addWidget(self.topdf_drop)
        c = Card()
        l = c.layout_()
        self.pdf_pagesize = QComboBox()
        self.pdf_pagesize.addItems(["页面跟随图片尺寸", "标准 A4 纸（居中缩放）"])
        l.addLayout(_labeled_row("页面大小", self.pdf_pagesize))
        row = QHBoxLayout()
        lab = QLabel("PDF 文件名")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.pdf_name = QLineEdit()
        self.pdf_name.setPlaceholderText("默认：图片合集.pdf")
        row.addWidget(self.pdf_name, 1)
        l.addLayout(row)
        lay.addWidget(c)
        return w

    # ---------- Tab 3：PDF 转图片 ----------
    def _tab_pdf_to_img(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        self.frompdf_drop = DropList([".pdf"], single=True, hint="将 PDF 拖拽到此处，导出为逐页图片")
        lay.addWidget(self.frompdf_drop)
        c = Card()
        l = c.layout_()
        self.dpi = QComboBox()
        self.dpi.addItems(["150 DPI（推荐）", "96 DPI（屏幕预览）", "300 DPI（高清打印）"])
        l.addLayout(_labeled_row("清晰度", self.dpi))
        self.img_fmt = QComboBox()
        self.img_fmt.addItems(["PNG（无损）", "JPG（体积小）"])
        l.addLayout(_labeled_row("图片格式", self.img_fmt))
        lay.addWidget(c)
        return w

    # ---------- Tab 4：图片加水印 ----------
    def _tab_watermark(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        self.wm_drop = DropList(IMG_SUFFIXES, hint="将图片拖拽到此处，为每张图片添加水印（支持批量）")
        lay.addWidget(self.wm_drop)
        c = Card()
        l = c.layout_()
        self.wm_type = QComboBox()
        self.wm_type.addItems(["文字水印", "图片水印（Logo）"])
        self.wm_type.currentIndexChanged.connect(self._wm_sync)
        l.addLayout(_labeled_row("水印类型", self.wm_type))

        self.wm_text_row = QWidget()
        tr = QHBoxLayout(self.wm_text_row)
        tr.setContentsMargins(0, 0, 0, 0)
        tr.addWidget(QLabel("水印文字"))
        self.wm_text = QLineEdit()
        self.wm_text.setPlaceholderText("如：仅供 XXX 公司内部使用")
        tr.addWidget(self.wm_text, 1)
        l.addLayout(_labeled_row("文字内容", self.wm_text_row))

        self.wm_file_row = QWidget()
        fr = QHBoxLayout(self.wm_file_row)
        fr.setContentsMargins(0, 0, 0, 0)
        self.wm_file = QLineEdit()
        self.wm_file.setReadOnly(True)
        self.wm_file.setPlaceholderText("选择 Logo 图片（建议 PNG 透明底）")
        fr.addWidget(self.wm_file, 1)
        pick = ghost_btn("选择", "open")
        pick.clicked.connect(self._pick_wm_file)
        fr.addWidget(pick)
        l.addLayout(_labeled_row("Logo 图片", self.wm_file_row))
        self._wm_sync(0)

        self.wm_pos = QComboBox()
        self.wm_pos.addItems(["平铺（斜向）", "右下", "左下", "右上", "左上", "正中"])
        l.addLayout(_labeled_row("位置", self.wm_pos))
        self.wm_size = QComboBox()
        self.wm_size.addItems(["中等（推荐）", "小", "大", "特大"])
        l.addLayout(_labeled_row("大小", self.wm_size))
        qrow = QHBoxLayout()
        qlab = QLabel("不透明度")
        qlab.setObjectName("CardDesc")
        qrow.addWidget(qlab)
        self.wm_opacity = QSlider(Qt.Horizontal)
        self.wm_opacity.setRange(5, 100)
        self.wm_opacity.setValue(35)
        self.wm_opacity_lab = QLabel("35%")
        self.wm_opacity.valueChanged.connect(lambda v: self.wm_opacity_lab.setText(f"{v}%"))
        qrow.addWidget(self.wm_opacity, 1)
        qrow.addWidget(self.wm_opacity_lab)
        l.addLayout(qrow)

        # 实时预览（取第一张图，防抖 + 后台合成）
        self.wm_preview = QLabel("添加图片后此处实时预览水印效果")
        self.wm_preview.setMinimumHeight(180)
        self.wm_preview.setAlignment(Qt.AlignCenter)
        self._wm_preview_placeholder()
        l.addWidget(self.wm_preview)
        self._wm_token = 0
        self._wm_worker = None
        self._wm_debounce = QTimer(self)
        self._wm_debounce.setSingleShot(True)
        self._wm_debounce.setInterval(280)
        self._wm_debounce.timeout.connect(self._wm_preview_update)
        from app.ui.theme import ThemeManager
        ThemeManager.instance().changed.connect(lambda *_a: self._wm_preview_placeholder())
        for sig in (self.wm_drop.changed, self.wm_type.currentIndexChanged,
                    self.wm_pos.currentIndexChanged, self.wm_size.currentIndexChanged,
                    self.wm_text.textChanged, self.wm_file.textChanged,
                    self.wm_opacity.valueChanged):
            sig.connect(lambda *_a: self._wm_debounce.start())
        lay.addWidget(c)
        return w

    def _wm_preview_placeholder(self):
        pal = ThemeManager.instance().pal
        self.wm_preview.setStyleSheet(
            f"background:{pal['chip_bg']};color:{pal['text_dim']};"
            f"border:1px solid {pal['border']};border-radius:10px;font-size:13px;")

    def _wm_preview_update(self):
        """按当前参数合成水印预览（后台线程，过期结果丢弃）"""
        paths = self.wm_drop.paths
        if not paths:
            self.wm_preview.clear()
            self.wm_preview.setText("添加图片后此处实时预览水印效果")
            return
        src = paths[0]
        self._wm_token += 1
        token = self._wm_token
        try:
            if self.wm_type.currentIndex() == 0:
                if not self.wm_text.text().strip():
                    self.wm_preview.setText("输入水印文字后显示预览")
                    return
                text = self.wm_text.text()
                logo = ""
            else:
                logo = self.wm_file.text().strip()
                if not os.path.exists(logo):
                    self.wm_preview.setText("选择 Logo 图片后显示预览")
                    return
                text = ""
            pos = self.wm_pos.currentText()
            size_idx = self.wm_size.currentIndex()
            opacity = self.wm_opacity.value()
        except RuntimeError:
            return

        def job():
            from PIL import Image as _PIL
            from app.core import imagefx
            img = _PIL.open(src)
            if img.width > 1600:
                img = img.resize((1600, round(img.height * 1600 / img.width)),
                                 _PIL.LANCZOS)
            if text:
                return imagefx.compose_text_watermark(
                    img, text, [28, 20, 40, 56][size_idx], "#808080", opacity, pos)
            mark = _PIL.open(logo).convert("RGBA")
            return imagefx.compose_image_watermark(
                img, mark, [20, 12, 30, 45][size_idx], opacity,
                "右下" if pos == "平铺（斜向）" else pos)
        try:
            self._wm_worker = FnWorker(job)
            self._wm_worker.done.connect(
                lambda r, _t=token: self._wm_preview_done(r, _t))
            self._wm_worker.start()
        except Exception:
            pass

    def _wm_preview_done(self, result, token: int):
        from PIL import Image as _PIL
        if token != self._wm_token or not isinstance(result, _PIL.Image):
            return   # 过期结果或合成失败
        from PySide6.QtGui import QPixmap
        import io as _io
        buf = _io.BytesIO()
        result.convert("RGB").save(buf, "PNG")
        pix = QPixmap()
        pix.loadFromData(buf.getvalue())
        if not pix.isNull():
            self.wm_preview.setPixmap(pix.scaled(
                max(200, self.wm_preview.width()), max(140, self.wm_preview.height()),
                Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def _tab_exif(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)
        self.exif_drop = DropList([".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"],
                                   single=True, hint="拖入一张图片查看/清除 EXIF 元数据")
        lay.addWidget(self.exif_drop)
        c = Card()
        cl = c.layout()
        btn_row = QHBoxLayout()
        self.exif_read_btn = primary_btn("读取 EXIF", "eye")
        btn_row.addWidget(self.exif_read_btn)
        self.exif_strip_btn = primary_btn("清除 EXIF 并保存", "save")
        btn_row.addWidget(self.exif_strip_btn)
        btn_row.addStretch(1)
        cl.addLayout(btn_row)
        self.exif_output = QPlainTextEdit()
        self.exif_output.setPlaceholderText("EXIF 元数据显示在这里…\n包含拍摄时间、相机型号、GPS 位置等")
        self.exif_output.setMinimumHeight(200)
        self.exif_output.setTextInteractionFlags(Qt.TextSelectableByMouse)
        cl.addWidget(self.exif_output, 1)
        lay.addWidget(c, 1)
        note_card(lay, ["EXIF 元数据可能包含 GPS 位置、拍摄设备等敏感信息，"
                        "发照片前建议清除以保护隐私。"])
        self.exif_read_btn.clicked.connect(self._read_exif)
        self.exif_strip_btn.clicked.connect(self._strip_exif)
        return w

    def _read_exif(self):
        if not self.exif_drop.paths:
            self.toast("请先添加图片", "warn"); return
        from app.core.imagefx import read_exif
        try:
            data = read_exif(self.exif_drop.paths[0])
        except Exception as e:
            self.toast(f"读取失败：{e}", "error"); return
        if not data:
            self.exif_output.setPlainText("该图片没有 EXIF 元数据。")
            return
        lines = [f"{k}: {v}" for k, v in sorted(data.items())]
        self.exif_output.setPlainText("\n".join(lines))
        self.toast(f"读取到 {len(data)} 条 EXIF 元数据", "success")

    def _strip_exif(self):
        if not self.exif_drop.paths:
            self.toast("请先添加图片", "warn"); return
        from app.core import converters
        try:
            out_dir = self.out_picker.get_dir(self.exif_drop.paths[0])
        except converters.UserError as e:
            self.toast(str(e), "warn"); return
        self.out_picker.persist()
        try:
            dst, msg = converters.strip_exif(self.exif_drop.paths[0], out_dir)
        except Exception as e:
            self.toast(f"清除失败：{e}", "error"); return
        Config.bump("stat/converted", 1)
        self.toast(f"已保存：{os.path.basename(dst)}", "success")

    def _pick_wm_file(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self.window(), "选择水印图片", "",
                                              "图片 (*.png *.jpg *.jpeg *.webp)")
        if path:
            self.wm_file.setText(path)

    def _wm_sync(self, i):
        self.wm_text_row.setVisible(i == 0)
        self.wm_file_row.setVisible(i == 1)

    # ---------- Tab 5：图片裁剪 ----------
    def _tab_crop(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)

        c = Card()
        l = c.layout_()
        # 选图行
        pick_row = QHBoxLayout()
        pick = soft_btn("选择图片", "open")
        pick.clicked.connect(self._pick_crop_file)
        pick_row.addWidget(pick)
        self.crop_file = QLineEdit()
        self.crop_file.setReadOnly(True)
        self.crop_file.setPlaceholderText("未选择图片（也可以直接把图片拖到下方画布）")
        pick_row.addWidget(self.crop_file, 1)
        clr = ghost_btn("清除", "clear")
        clr.clicked.connect(self._crop_clear)
        pick_row.addWidget(clr)
        l.addLayout(pick_row)

        # 画布
        self.crop_canvas = CropCanvas()
        self.crop_canvas.selection_changed.connect(self._crop_sel_changed)
        l.addWidget(self.crop_canvas, 1)

        # 比例 + 操作行
        ctl_row = QHBoxLayout()
        ctl_row.setSpacing(10)
        lab = QLabel("裁剪比例")
        lab.setObjectName("CardDesc")
        ctl_row.addWidget(lab)
        self.crop_ratio = QComboBox()
        self.crop_ratio.addItems(["自由（任意框选）", "1 : 1 方形", "4 : 3 横向", "3 : 4 纵向",
                                  "16 : 9 横屏", "9 : 16 竖屏（手机）"])
        self.crop_ratio.currentIndexChanged.connect(self._crop_ratio_changed)
        ctl_row.addWidget(self.crop_ratio)
        self.crop_sel_lab = QLabel("")
        self.crop_sel_lab.setObjectName("HintLabel")
        ctl_row.addWidget(self.crop_sel_lab, 1)
        self.crop_apply = primary_btn("应用裁剪", "check")
        self.crop_apply.setEnabled(False)
        self.crop_apply.clicked.connect(self._crop_apply)
        ctl_row.addWidget(self.crop_apply)
        self.crop_save = soft_btn("保存裁剪结果", "save")
        self.crop_save.setEnabled(False)
        self.crop_save.clicked.connect(self._crop_save)
        ctl_row.addWidget(self.crop_save)
        l.addLayout(ctl_row)

        note_card(l, [
            "在图上按住鼠标左键拖拽即可框选保留区域；选好比例后拖拽会自动按比例约束。",
            "「应用裁剪」立即按选区裁剪并更新画布，可连续多次裁剪；满意后点「保存裁剪结果」。"])
        lay.addWidget(c)
        self._crop_result: QImage | None = None
        self._crop_src = ""    # 最近一次加载的原图路径（用于默认保存名）
        return w

    CROP_RATIOS = [None, (1, 1), (4, 3), (3, 4), (16, 9), (9, 16)]

    def _pick_crop_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self.window(), "选择要裁剪的图片", str(Config.get("output/last_dir", "") or ""),
            "图片 (*.png *.jpg *.jpeg *.webp *.bmp *.gif *.tiff *.ico)")
        if path and self.crop_canvas.load_path(path):
            self.crop_file.setText(path)
            self._crop_src = path
            self._crop_sel_changed(False)
        elif path:
            self.toast("无法读取该图片", "error")

    def _crop_clear(self):
        self.crop_canvas.clear()
        self.crop_file.clear()
        self._crop_src = ""
        self._crop_result = None
        self._crop_sel_changed(False)

    def _crop_ratio_changed(self, i):
        self.crop_canvas.set_ratio(self.CROP_RATIOS[i])

    def _crop_sel_changed(self, has_sel):
        size = self.crop_canvas.selection_size()
        if size:
            self.crop_sel_lab.setText(f"选区：{size[0]} × {size[1]} 像素")
        else:
            img = self.crop_canvas.image_size()
            self.crop_sel_lab.setText(f"原图：{img[0]} × {img[1]} 像素" if img else "")
        self.crop_apply.setEnabled(bool(has_sel))

    def _crop_apply(self):
        img = self.crop_canvas.crop()
        if img is None:
            self.toast("请先在图上框选要保留的区域", "warn")
            return
        self._crop_result = img
        self.crop_canvas.set_result(img)
        self._crop_sel_changed(False)
        self.crop_save.setEnabled(True)
        self.toast(f"已裁剪为 {img.width()} × {img.height()} 像素，可继续调整或保存", "success")

    def _crop_save(self):
        if self._crop_result is None:
            return
        base = os.path.splitext(os.path.basename(self._crop_src or "裁剪图片"))[0]
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Pictures"))
        path, _ = QFileDialog.getSaveFileName(
            self.window(), "保存裁剪结果", os.path.join(d, f"{base}_裁剪.png"),
            "PNG (*.png);;JPG (*.jpg);;WebP (*.webp)")
        if not path:
            return
        fmt = "PNG" if path.lower().endswith(".png") else (
            "JPG" if path.lower().endswith((".jpg", ".jpeg")) else "WEBP")
        if self._crop_result.save(path, fmt, 95):
            Config.set("output/last_dir", os.path.dirname(path))
            self.last_output = path
            self.open_btn.setEnabled(True)
            Config.bump("stat/converted", 1)
            self.toast(f"已保存：{os.path.basename(path)}", "success")
        else:
            self.toast("保存失败，请检查路径与格式", "error")

    # ---------- Tab 5：图片 ⇄ Base64 ----------
    def _tab_b64(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(10)

        c1 = Card()
        l1 = c1.layout_()
        t1 = QLabel("图片 → Base64（前端 data URI / 内嵌样式常用）")
        t1.setObjectName("CardTitle")
        l1.addWidget(t1)
        b1row = QHBoxLayout()
        self.b64_pick = QLineEdit()
        self.b64_pick.setReadOnly(True)
        self.b64_pick.setPlaceholderText("选择图片文件…")
        b1row.addWidget(self.b64_pick, 1)
        pick = ghost_btn("选择图片", "open")
        pick.clicked.connect(self._pick_b64_file)
        b1row.addWidget(pick)
        l1.addLayout(b1row)
        self.b64_out = QPlainTextEdit()
        self.b64_out.setReadOnly(True)
        self.b64_out.setStyleSheet('font-family:Consolas,monospace;font-size:11.5px;')
        self.b64_out.setFixedHeight(110)
        self.b64_out.setPlaceholderText("Base64 / data URI 将显示在这里…")
        l1.addWidget(self.b64_out)
        b1btn = QHBoxLayout()
        self.b64_uri = QComboBox()
        self.b64_uri.addItems(["带 data:image 前缀", "纯 Base64"])
        b1btn.addWidget(self.b64_uri)
        enc = primary_btn("编码", "check")
        enc.clicked.connect(self._b64_encode)
        b1btn.addWidget(enc)
        b1btn.addWidget(copy_btn(lambda: self.b64_out.toPlainText(), self.toast, "复制 Base64"))
        b1btn.addStretch(1)
        l1.addLayout(b1btn)
        lay.addWidget(c1)

        c2 = Card()
        l2 = c2.layout_()
        t2 = QLabel("Base64 → 图片")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        self.b64_in = QPlainTextEdit()
        self.b64_in.setPlaceholderText('粘贴 Base64 或 data URI（如 data:image/png;base64,iVBOR…）')
        self.b64_in.setStyleSheet('font-family:Consolas,monospace;font-size:11.5px;')
        self.b64_in.setFixedHeight(110)
        l2.addWidget(self.b64_in)
        b2row = QHBoxLayout()
        dec = primary_btn("解码并预览", "eye")
        dec.clicked.connect(self._b64_decode)
        b2row.addWidget(dec)
        self.b64_save = ghost_btn("保存为图片", "save")
        self.b64_save.setEnabled(False)
        self.b64_save.clicked.connect(self._b64_save)
        b2row.addWidget(self.b64_save)
        self.b64_info = QLabel("")
        self.b64_info.setObjectName("HintLabel")
        b2row.addWidget(self.b64_info, 1)
        l2.addLayout(b2row)
        self.b64_preview = QLabel("解码后在此预览")
        self.b64_preview.setAlignment(Qt.AlignCenter)
        self.b64_preview.setFixedHeight(150)
        self.b64_preview.setStyleSheet(
            f"background:{ThemeManager.instance().pal['chip_bg']};border-radius:10px;")
        l2.addWidget(self.b64_preview)
        lay.addWidget(c2)
        lay.addStretch(1)
        self._b64_img = None
        return w

    def _pick_b64_file(self):
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self.window(), "选择图片", "",
                                              "图片 (*.png *.jpg *.jpeg *.webp *.gif *.bmp *.ico)")
        if not path:
            return
        self.b64_pick.setText(path)
        try:
            text, _ = imagefx.image_to_base64(path, self.b64_uri.currentIndex() == 0)
            self.b64_out.setPlainText(text)
            size = os.path.getsize(path)
            self.toast(f"已编码（原始 {converters.human_size(size)}）", "success")
        except imagefx.UserError as e:
            self.toast(str(e), "error")

    def _b64_encode(self):
        path = self.b64_pick.text().strip()
        if not path or not os.path.exists(path):
            self.toast("请先选择图片", "warn")
            return
        try:
            text, _ = imagefx.image_to_base64(path, self.b64_uri.currentIndex() == 0)
            self.b64_out.setPlainText(text)
            self.toast("已编码", "success")
        except imagefx.UserError as e:
            self.toast(str(e), "error")

    def _b64_decode(self):
        from PySide6.QtGui import QPixmap
        text = self.b64_in.toPlainText().strip()
        if not text:
            self.toast("请先粘贴 Base64", "warn")
            return
        try:
            import tempfile
            tmp = os.path.join(tempfile.gettempdir(), "dockit_b64_preview")
            if os.path.exists(tmp):
                os.remove(tmp)
            saved = imagefx.base64_to_image(text, tmp)
            self._b64_img = saved
            pm = QPixmap(saved)
            if pm.isNull():
                self.toast("解码成功但不是有效图片", "error")
                return
            self.b64_preview.setPixmap(pm.scaled(self.b64_preview.width() - 12,
                                                 self.b64_preview.height() - 12,
                                                 Qt.KeepAspectRatio, Qt.SmoothTransformation))
            self.b64_info.setText(f"✓ 解码成功（{converters.human_size(os.path.getsize(saved))}）")
            self.b64_save.setEnabled(True)
        except Exception as e:
            self.toast(str(e), "error")

    def _b64_save(self):
        if not self._b64_img:
            return
        from PySide6.QtWidgets import QFileDialog
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Pictures"))
        path, _ = QFileDialog.getSaveFileName(self.window(), "保存图片",
                                              os.path.join(d, "解码图片.png"),
                                              "图片 (*.png *.jpg *.webp)")
        if not path:
            return
        try:
            import shutil
            shutil.copy2(self._b64_img, path)
            Config.set("output/last_dir", os.path.dirname(path))
            self.toast(f"已保存：{os.path.basename(path)}", "success")
        except Exception as e:
            self.toast(f"保存失败：{e}", "error")

    def _wrap_scroll(self, w: QWidget) -> QWidget:
        from PySide6.QtWidgets import QScrollArea
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.NoFrame)
        sa.setWidget(w)
        return sa

    # ---------- 运行 ----------
    def _open_out(self):
        import subprocess
        if self.last_output and os.path.exists(self.last_output):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self.last_output)])

    def _collect(self):
        tab = self.tabs.currentIndex()
        conflict = Config.get("output/conflict", "rename")
        if tab == 0:
            if not self.img_drop.paths:
                raise converters.UserError("请先添加需要处理的图片")
            out_dir = self.out_picker.get_dir(self.img_drop.paths[0])
            fmt = ["png", "jpg", "webp", "bmp", "tiff"][self.target_fmt.currentIndex()]
            mw = [0, 3840, 1920, 1280, 800][self.max_width.currentIndex()]
            jobs = [dict(src=p, out_dir=out_dir, target=fmt, quality=self.quality.value(),
                         max_width=mw, conflict=conflict) for p in self.img_drop.paths]
            def runner(job):
                return converters.convert_image(job["src"], job["out_dir"], job["target"],
                                                job["quality"], job["max_width"], job["conflict"])
            total = len(jobs)
        elif tab == 3:
            if not self.wm_drop.paths:
                raise converters.UserError("请先添加需要加水印的图片")
            if self.wm_type.currentIndex() == 0 and not self.wm_text.text().strip():
                raise converters.UserError("请输入水印文字")
            if self.wm_type.currentIndex() == 1 and not os.path.exists(self.wm_file.text().strip()):
                raise converters.UserError("请选择水印 Logo 图片")
            out_dir = self.out_picker.get_dir(self.wm_drop.paths[0])
            pos = self.wm_pos.currentText()
            wm = dict(type=self.wm_type.currentIndex(),
                      text=self.wm_text.text(),
                      logo=self.wm_file.text().strip(),
                      size=[28, 20, 40, 56][self.wm_size.currentIndex()],
                      logo_scale=[20, 12, 30, 45][self.wm_size.currentIndex()],
                      opacity=self.wm_opacity.value(),
                      pos="右下" if pos == "平铺（斜向）" and self.wm_type.currentIndex() == 1 else pos)
            jobs = [dict(src=p, out_dir=out_dir, conflict=conflict, wm=wm)
                    for p in self.wm_drop.paths]
            def runner(job):
                wm = job["wm"]
                if wm["type"] == 0:
                    return imagefx.add_text_watermark(job["src"], job["out_dir"], wm["text"],
                                                      wm["size"], "#808080", wm["opacity"],
                                                      wm["pos"], job["conflict"])
                return imagefx.add_image_watermark(job["src"], job["out_dir"], wm["logo"],
                                                   wm["logo_scale"], wm["opacity"],
                                                   wm["pos"], job["conflict"])
            total = len(jobs)
        elif tab == 1:
            if not self.topdf_drop.paths:
                raise converters.UserError("请先添加图片")
            out_dir = self.out_picker.get_dir(self.topdf_drop.paths[0])
            name = self.pdf_name.text().strip() or "图片合集"
            if not name.lower().endswith(".pdf"):
                name += ".pdf"
            size = "auto" if self.pdf_pagesize.currentIndex() == 0 else "a4"
            dst = converters.resolve_conflict(os.path.join(out_dir, name), conflict)
            jobs = [dict(src=self.topdf_drop.paths, dst=dst, size=size)]
            def runner(job):
                return converters.images_to_pdf(job["src"], job["dst"], job["size"], 200, "rename")
            total = 1
        else:
            if tab >= 4:   # 裁剪 / Base64 为交互式页面
                raise converters.UserError("本页为交互式操作，请直接使用页内按钮")
            if not self.frompdf_drop.paths:
                raise converters.UserError("请先添加 PDF 文件")
            src = self.frompdf_drop.paths[0]
            out_dir = self.out_picker.get_dir(src)
            dpi = [150, 96, 300][self.dpi.currentIndex()]
            fmt = "png" if self.img_fmt.currentIndex() == 0 else "jpg"
            jobs = [dict(src=src, out_dir=out_dir, dpi=dpi, fmt=fmt)]
            def runner(job):
                return converters.pdf_to_images(job["src"], job["out_dir"], job["dpi"], job["fmt"])
            total = 1
        return jobs, runner, tab

    def _run(self):
        try:
            jobs, runner, tab = self._collect()
        except converters.UserError as e:
            self.toast(str(e), "warn")
            return
        self.out_picker.persist()
        self._ok = self._fail = 0
        self.run_btn.setEnabled(False)
        self.busy.start()
        self.open_btn.setEnabled(False)
        drops = [self.img_drop, self.topdf_drop, self.frompdf_drop, self.wm_drop, self.img_drop]
        drop = drops[tab]
        drop.reset_status()
        self.status.setText(f"正在处理 {len(jobs)} 个任务…")

        self._current_runner = runner
        self._tab_results = {tab: {}}   # 记录本批次每项结果，完成后清理列表
        self._worker = JobWorker(jobs, self._dispatch, self)
        self._worker.sig_start.connect(lambda i: self.status.setText(f"正在处理第 {i + 1}/{len(jobs)} 个任务…"))
        self._worker.sig_result.connect(self._on_result(tab))
        self._worker.sig_done.connect(self._done(len(jobs), tab))
        self._worker.start()

    def _finish_ui(self):
        """统一恢复执行状态（任何异常路径都必须调用）"""
        self.run_btn.setEnabled(True)
        self.busy.stop()

    def _dispatch(self, job):
        return self._current_runner(job)

    def _on_result(self, tab):
        drop = [self.img_drop, self.topdf_drop, self.frompdf_drop, self.wm_drop, self.img_drop][tab]
        def handler(i, status, msg, engine):
            self._tab_results.setdefault(tab, {})[i] = (status, msg)
            if status == "ok":
                self.last_output = msg
                self._ok += 1
                drop.set_status(i, "ok") if hasattr(drop, "set_status") else None
                from app.core import history as _hist
                src = drop.paths[i] if i < len(drop.paths) else ""
                _hist.record(f"图片工具·{self.tabs.tabText(tab)}", src, msg)
            else:
                self._fail += 1
                drop.set_status(i, "fail", msg) if hasattr(drop, "set_status") else None
        return handler

    def _done(self, total, tab):
        def handler():
            self.run_btn.setEnabled(True)
            self.busy.stop()
            self.status.setText(f"完成：成功 {self._ok} 个，失败 {self._fail} 个，共 {total} 个")
            self.status.setTextInteractionFlags(Qt.TextSelectableByMouse)
            if self._ok:
                Config.bump("stat/converted", self._ok)
                self.open_btn.setEnabled(True)
                if Config.get_bool("output/open_after", False):
                    self._open_out()
                self.toast("处理完成", "success" if not self._fail else "info")
            elif self._fail:
                self.toast("处理失败，请查看错误信息", "error")
            self._cleanup_drop(tab)
        return handler

    def _cleanup_drop(self, tab):
        """处理完成后清理文件列表：成功的移除，失败的保留供重试；
        合成 PDF（tab 1）为整体任务，成功即清空整个列表"""
        drop = [self.img_drop, self.topdf_drop, self.frompdf_drop, self.wm_drop, self.img_drop][tab]
        res = self._tab_results.get(tab, {})
        if tab == 1:
            if res.get(0, ("", ""))[0] == "ok":
                drop.clear()
            return
        kept = []   # (path, status, msg)
        removed = 0
        for i, p in enumerate(drop.paths):
            st, msg = res.get(i, ("fail", ""))
            if st == "ok":
                removed += 1
            else:
                kept.append((p, st, msg))
        if removed:
            drop.paths = [p for p, _, _ in kept]
            drop._refresh()
            drop.changed.emit()
            for j, (_p, st, msg) in enumerate(kept):
                drop.set_status(j, st, msg)
