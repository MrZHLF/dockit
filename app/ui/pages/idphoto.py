# -*- coding: utf-8 -*-
"""证件照工具：纯色底照片换底色（蓝/白/红/自定义）→ 标准尺寸裁剪 → 6寸照纸排版 + 打印 PDF
全离线开源实现（OpenCV 连通域限定换底 + Pillow 排版）。"""
import os

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPixmap
from PySide6.QtWidgets import (QColorDialog, QComboBox, QDoubleSpinBox, QFileDialog,
                               QHBoxLayout, QLabel, QSpinBox, QVBoxLayout)

from app.core import converters
from app.core.config import Config
from app.core.converters.idphoto import PHOTO_SIZES
from app.ui.widgets import (BusyBar, Card, DropList, OutputDirPicker, PageTemplate,
                            ghost_btn, note_card, primary_btn)
from app.ui.worker import FnWorker

PRESET_COLORS = {"蓝色": "#438EDB", "白色": "#FFFFFF", "红色": "#E02020"}


class IdPhotoPage(PageTemplate):
    def __init__(self):
        super().__init__("证件照工具", "换底色（蓝/白/红）+ 标准尺寸裁剪 + 6寸照纸排版打印，全离线",
                         max_width=1400)
        self.worker = None
        self.last_output = ""

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---- 左：原图（预览占主体，先看到传的是哪张） ----
        left_card, l1 = self.card("① 添加照片", "支持普通背景照片：AI 自动抠出发人像再换底色")
        self.orig_preview = QLabel("拖入照片后\n此处大图预览原图")
        self.orig_preview.setMinimumHeight(300)
        self.orig_preview.setAlignment(Qt.AlignCenter)
        self.orig_preview.setStyleSheet(self._placeholder_style(14))
        l1.addWidget(self.orig_preview, 1)
        self.drop = DropList([".png", ".jpg", ".jpeg", ".webp", ".bmp"], single=True,
                             hint="拖入一张证件照 / 半身照")
        self.drop.setMaximumHeight(150)
        l1.addWidget(self.drop)
        self.drop.changed.connect(self._show_orig)
        cols.addWidget(left_card, 5)

        # ---- 右：选项 + 预览 ----
        right = QVBoxLayout()
        right.setSpacing(14)
        cols.addLayout(right, 4)

        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("② 换底与尺寸")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        row0 = QHBoxLayout()
        row0.addWidget(QLabel("抠图方式"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["智能抠图（AI·推荐）", "颜色识别（纯色底·快速）"])
        self.mode_combo.setToolTip("AI 抠图：自动识别人物发丝边缘，任何背景都可用；\n"
                                   "颜色识别：仅替换与边框相连的近似色，适合纯色底")
        row0.addWidget(self.mode_combo, 1)
        l2.addLayout(row0)
        row1 = QHBoxLayout()
        row1.addWidget(QLabel("目标背景"))
        self.color_combo = QComboBox()
        self.color_combo.addItems(list(PRESET_COLORS.keys()))
        row1.addWidget(self.color_combo)
        self.custom_btn = ghost_btn("自定义…")
        row1.addWidget(self.custom_btn)
        self.custom_color = ""
        l2.addLayout(row1)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("尺寸"))
        self.size_combo = QComboBox()
        self.size_combo.addItems(list(PHOTO_SIZES.keys()))
        row1.addStretch(1)
        row2.addWidget(self.size_combo, 1)
        row2.addWidget(QLabel("容差"))
        self.tol = QSpinBox()
        self.tol.setRange(10, 120)
        self.tol.setValue(42)
        self.tol.setToolTip("背景颜色波动大时调大；发丝边缘出现杂色时调小")
        row2.addWidget(self.tol)
        row2.addWidget(QLabel("羽化"))
        self.feather = QDoubleSpinBox()
        self.feather.setRange(0.0, 8.0)
        self.feather.setDecimals(1)
        self.feather.setValue(2.0)
        self.feather.setSingleStep(0.5)
        row2.addWidget(self.feather)
        row2.addWidget(QLabel("边缘清理"))
        self.edge_combo = QComboBox()
        self.edge_combo.addItems(["标准", "强力", "轻柔"])
        self.edge_combo.setToolTip("AI 模式下清理发丝边缘残留的原背景色；\n"
                                   "仍有残色选「强力」，头发被裁太多选「轻柔」")
        row2.addWidget(self.edge_combo)
        l2.addLayout(row2)
        row3 = QHBoxLayout()
        from PySide6.QtWidgets import QCheckBox
        self.sheet_chk = QCheckBox("同时生成 6 寸照纸排版 + 打印 PDF")
        self.sheet_chk.setChecked(True)
        row3.addWidget(self.sheet_chk)
        row3.addStretch(1)
        l2.addLayout(row3)
        self.out_picker = OutputDirPicker()
        l2.addWidget(self.out_picker)

        run_row = QHBoxLayout()
        self.run_btn = primary_btn("生成证件照", "play")
        self.run_btn.setFixedHeight(38)
        self.run_btn.setToolTip("生成单张高清 PNG + 6 寸排版图 + 打印 PDF（快捷键 Ctrl+Enter）")
        run_row.addWidget(self.run_btn)
        self.clear_btn = ghost_btn("清空重填", "clear")
        self.clear_btn.setToolTip("清空照片与预览，重新开始")
        self.clear_btn.clicked.connect(self._reset_all)
        run_row.addWidget(self.clear_btn)
        run_row.addStretch(1)
        self.open_btn = ghost_btn("打开输出文件夹", "open")
        self.open_btn.setEnabled(False)
        run_row.addWidget(self.open_btn)
        l2.addLayout(run_row)
        self.busy = BusyBar()
        l2.addWidget(self.busy)
        self.status = QLabel("就绪 · 换底只处理与边框相连的背景，衣服同色也不受影响")
        self.status.setObjectName("HintLabel")
        self.status.setWordWrap(True)
        l2.addWidget(self.status)
        right.addWidget(c2)

        c3 = Card()
        l3 = c3.layout()
        t3 = QLabel("预览")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        self.preview = QLabel("生成后显示效果")
        self.preview.setMinimumHeight(260)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet(self._placeholder_style(12))
        l3.addWidget(self.preview, 1)
        right.addWidget(c3, 1)

        note_card(right, ["生成内容：单张高清 PNG + 6 寸照纸排版 PNG（含裁剪线）+ 打印 PDF，"
                          "照相馆冲印 6 寸照片后沿裁剪线剪开即可。"])

        from app.ui.theme import ThemeManager
        ThemeManager.instance().changed.connect(lambda *_a: self._apply_theme_styles())
        self.custom_btn.clicked.connect(self._pick_color)
        self.run_btn.clicked.connect(self._run)
        self.open_btn.clicked.connect(self._open_out)
        from PySide6.QtGui import QKeySequence, QShortcut
        sc = QShortcut(QKeySequence("Ctrl+Return"), self)
        sc.setContext(Qt.WidgetWithChildrenShortcut)
        sc.activated.connect(self._shortcut_run)

    def _reset_all(self):
        """清空重填：照片列表、原图预览、结果预览、状态全部复位"""
        self.drop.paths = []
        self.drop._refresh()
        self.drop.changed.emit()
        self.preview.clear()
        self.preview.setText("生成后显示效果")
        self.status.setText("就绪 · 换底只处理与边框相连的背景，衣服同色也不受影响")
        self.open_btn.setEnabled(False)
        self.last_output = ""

    def _placeholder_style(self, font_px: int = 13) -> str:
        from app.ui.theme import ThemeManager
        pal = ThemeManager.instance().pal
        return (f"background:{pal['chip_bg']};color:{pal['text_dim']};"
                f"border:1px solid {pal['border']};border-radius:10px;"
                f"font-size:{font_px}px;")

    def _apply_theme_styles(self):
        self.orig_preview.setStyleSheet(self._placeholder_style(14))
        self.preview.setStyleSheet(self._placeholder_style(12))

    def _show_orig(self):
        """添加照片后立即显示原图预览（生成前就能确认传的是哪张）"""
        if not self.drop.paths:
            self.orig_preview.clear()
            self.orig_preview.setText("添加照片后此处显示原图预览")
            return
        pm = QPixmap(self.drop.paths[0])
        if pm.isNull():
            return
        w = max(240, self.orig_preview.width())
        self.orig_preview.setPixmap(pm.scaled(w, 240, Qt.KeepAspectRatio,
                                              Qt.SmoothTransformation))

    def _shortcut_run(self):
        if self.run_btn.isEnabled():
            self.run_btn.click()

    def _pick_color(self):
        c = QColorDialog.getColor(QColor(self.custom_color or "#5B8FF0"), self.window(),
                                  "选择自定义背景色")
        if c.isValid():
            self.custom_color = c.name()
            self.color_combo.setCurrentIndex(-1)
            self.color_combo.setCurrentText(f"自定义 {self.custom_color}")
            if self.color_combo.currentIndex() < 0:
                self.color_combo.addItem(f"自定义 {self.custom_color}")
                self.color_combo.setCurrentIndex(self.color_combo.count() - 1)

    def _target_color(self) -> str:
        txt = self.color_combo.currentText()
        if txt.startswith("自定义"):
            return self.custom_color or "#5B8FF0"
        return PRESET_COLORS.get(txt, "#FFFFFF")

    def _open_out(self):
        import subprocess
        if self.last_output and os.path.exists(self.last_output):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(self.last_output)])

    def _run(self):
        if not self.drop.paths:
            self.toast("请先添加一张照片", "warn")
            return
        try:
            out_dir = self.out_picker.get_dir(self.drop.paths[0])
        except converters.UserError as e:
            self.toast(str(e), "warn")
            return
        self.out_picker.persist()
        self.run_btn.setEnabled(False)
        self.busy.start()
        self.status.setText("正在换底与排版…")
        src = self.drop.paths[0]
        color = self._target_color()
        size_name = self.size_combo.currentText()
        tol = int(self.tol.value())
        feather = float(self.feather.value())
        with_sheet = self.sheet_chk.isChecked()
        mode = "ai" if self.mode_combo.currentIndex() == 0 else "color"
        edge = [0.10, 0.22, 0.04][self.edge_combo.currentIndex()]

        def job():
            return converters.make_id_photo(src, out_dir, color, size_name, tol,
                                            feather, with_sheet,
                                            Config.get("output/conflict", "rename"),
                                            mode, edge)
        try:
            self.worker = FnWorker(job)
            self.worker.done.connect(self._on_done)
            self.worker.start()
        except Exception as e:
            self._finish()
            self.status.setText(f"任务启动失败：{e}")

    def _finish(self):
        self.run_btn.setEnabled(True)
        self.busy.stop()

    def _on_done(self, result):
        self._finish()
        if isinstance(result, Exception):
            self.status.setText("生成失败：" + str(result))
            self.toast("生成失败，请查看提示", "error")
            return
        main, msg = result
        self.last_output = main
        self.status.setText("生成完成：" + msg)
        self.open_btn.setEnabled(True)
        pm = QPixmap(main)
        if not pm.isNull():
            self.preview.setPixmap(pm.scaled(
                self.preview.width(), self.preview.height(),
                Qt.KeepAspectRatio, Qt.SmoothTransformation))
        Config.bump("stat/converted", 1)
        from app.ui.widgets import beep_done
        beep_done()
        self.drop.paths = []
        self.drop._refresh()
        self.drop.changed.emit()
        self.toast("证件照已生成，列表已清空", "success")
