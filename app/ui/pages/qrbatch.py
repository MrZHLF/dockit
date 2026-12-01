# -*- coding: utf-8 -*-
"""二维码批量生成：上传 Word / TXT → 解析链接或行文本 → 批量生成 PNG → 打包 ZIP 下载。
基于 qrcode + Pillow（开源），支持自定义命名规则与尺寸。"""
import os
import re
import tempfile
import zipfile

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

from app.core.config import Config
from app.core.qrgen import make_qr
from app.ui.widgets import (BusyBar, Card, PageTemplate, ghost_btn, note_card,
                            primary_btn)


class QrBatchPage(PageTemplate):
    def __init__(self):
        super().__init__("二维码批量生成", "上传 Word/TXT 或粘贴文本，批量生成二维码 PNG 并打包下载",
                         max_width=1400)
        self._items: list[tuple[str, str]] = []   # (名称, 内容)

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---------- 左：导入与选项 ----------
        c1 = Card()
        l1 = c1.layout()
        head = QHBoxLayout()
        t1 = QLabel("① 导入内容")
        t1.setObjectName("CardTitle")
        head.addWidget(t1)
        head.addStretch(1)
        self.import_btn = ghost_btn("导入 Word/TXT", "open")
        self.import_btn.clicked.connect(self._import_file)
        head.addWidget(self.import_btn)
        clear_btn = ghost_btn("清空", "clear")
        clear_btn.clicked.connect(self._clear)
        head.addWidget(clear_btn)
        l1.addLayout(head)

        self.input = QPlainTextEdit()
        self.input.setPlaceholderText(
            "粘贴内容或导入 Word/TXT。每行一个二维码：\n"
            "https://example.com/page1\n"
            "https://example.com/page2\n"
            "或「名称,内容」格式（如：产品1,https://example.com/p1）")
        self.input.setMinimumHeight(180)
        self.input.textChanged.connect(self._parse)
        l1.addWidget(self.input)

        exrow = QHBoxLayout()
        exrow.addWidget(QLabel("示例"))
        self.example_combo = QComboBox()
        self.example_combo.addItem("选择示例…")
        self.example_combo.addItem("3 个网址示例")
        self.example_combo.addItem("5 个产品标签示例")
        use_btn = ghost_btn("加载", "open")
        use_btn.clicked.connect(self._load_example)
        exrow.addWidget(use_btn)
        exrow.addStretch(1)
        self.count_label = QLabel("0 项")
        self.count_label.setObjectName("HintLabel")
        exrow.addWidget(self.count_label)
        l1.addLayout(exrow)
        cols.addWidget(c1, 5)

        # ---------- 中：选项 ----------
        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("② 生成选项")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)

        row1 = QHBoxLayout()
        row1.addWidget(QLabel("命名规则"))
        self.name_combo = QComboBox()
        self.name_combo.addItems(["序号命名（1.png…）", "内容前缀命名", "名称字段命名"])
        self.name_combo.setToolTip(
            "序号：1.png、2.png…\n内容前缀：取内容前 12 字符\n名称字段：使用「名称,内容」格式的名称")
        row1.addWidget(self.name_combo, 1)
        l2.addLayout(row1)

        row2 = QHBoxLayout()
        row2.addWidget(QLabel("尺寸"))
        self.size_combo = QComboBox()
        self.size_combo.addItems(["512×512", "256×256", "1024×1024"])
        row2.addWidget(self.size_combo, 1)
        l2.addLayout(row2)

        row3 = QHBoxLayout()
        self.zip_chk = QCheckBox("打包为 ZIP 下载")
        self.zip_chk.setChecked(True)
        row3.addWidget(self.zip_chk)
        l2.addLayout(row3)

        run_row = QHBoxLayout()
        self.run_btn = primary_btn("开始批量生成", "play")
        self.run_btn.setFixedHeight(40)
        run_row.addWidget(self.run_btn)
        l2.addLayout(run_row)
        self.busy = __import__("app.ui.widgets", fromlist=["BusyBar"]).BusyBar()
        l2.addWidget(self.busy)
        self.status = QLabel("就绪")
        self.status.setObjectName("HintLabel")
        self.status.setWordWrap(True)
        l2.addWidget(self.status)
        cols.addWidget(c2, 4)

        # ---------- 右：结果 ----------
        c3 = Card()
        l3 = c3.layout()
        t3 = QLabel("生成结果")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        self.result_edit = QPlainTextEdit()
        self.result_edit.setPlaceholderText("生成结果列表…")
        self.result_edit.setTextInteractionFlags(Qt.TextSelectableByMouse)
        l3.addWidget(self.result_edit, 1)
        open_row = QHBoxLayout()
        self.open_btn = ghost_btn("打开输出文件夹", "open")
        self.open_btn.setEnabled(False)
        open_row.addWidget(self.open_btn)
        open_row.addStretch(1)
        l3.addLayout(open_row)
        cols.addWidget(c3, 4)

        note_card(self.body, [
            "「名称,内容」格式可自定义每个二维码的文件名（如：产品A,https://example.com/a）。",
            "全部本地生成，不上传任何内容。"])

        # 信号
        self.run_btn.clicked.connect(self._run)
        self.open_btn.clicked.connect(self._open_out)
        self._last_dir = ""

    # ---------------- 解析与导入 ----------------
    def _parse(self):
        text = self.input.toPlainText()
        items = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            if "，" in line or ("," in line and not line.startswith("http")):
                parts = re.split(r"[，,]", line, maxsplit=1)
                if len(parts) == 2 and parts[1].strip():
                    items.append((parts[0].strip()[:40], parts[1].strip()))
                    continue
            items.append((line[:24], line))
        self._items = items
        self.count_label.setText(f"{len(items)} 项")

    def _import_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self.window(), "导入 Word / TXT",
            str(Config.get("output/last_dir", "") or ""),
            "文档 (*.docx *.txt);;Word 文档 (*.docx);;文本文件 (*.txt)")
        if not path:
            return
        try:
            if path.lower().endswith(".docx"):
                from docx import Document
                doc = Document(path)
                lines = [p.text for p in doc.paragraphs if p.text.strip()]
                text = "\n".join(lines)
            else:
                text = open(path, encoding="utf-8", errors="replace").read()
        except Exception as e:
            self.toast(f"导入失败：{e}", "error")
            return
        self.input.setPlainText(text)
        self.toast(f"已导入：{os.path.basename(path)}", "success")

    def _load_example(self):
        idx = self.example_combo.currentIndex()
        if idx == 1:
            self.input.setPlainText(
                "产品手册,https://example.com/manual\n"
                "售后页面,https://example.com/support\n"
                "活动报名,https://example.com/event")
        elif idx == 2:
            self.input.setPlainText(
                "SKU-001,https://example.com/sku/001\n"
                "SKU-002,https://example.com/sku/002\n"
                "SKU-003,https://example.com/sku/003\n"
                "SKU-004,https://example.com/sku/004\n"
                "SKU-005,https://example.com/sku/005")
        self.example_combo.setCurrentIndex(0)

    def _clear(self):
        self.input.clear()
        self.result_edit.clear()
        self._items = []
        self.count_label.setText("0 项")

    # ---------------- 批量生成 ----------------
    def _run(self):
        if self._spinning_guard():
            return
        if not self._items:
            self.toast("请先粘贴内容或导入文件", "warn")
            return
        out_dir = str(Config.get("output/last_dir", "") or
                      os.path.expanduser("~/Documents"))
        size = int(self.size_combo.currentText().split("×")[0])
        use_zip = self.zip_chk.isChecked()
        naming = self.name_combo.currentIndex()
        os.makedirs(out_dir, exist_ok=True)
        self.run_btn.setEnabled(False)
        self.busy.start()
        self.status.setText("正在生成…")

        def job():
            made = []
            tmp_zip = None
            if use_zip:
                tmp_zip = os.path.join(tempfile.gettempdir(), f"qr_batch_{os.getpid()}.zip")
                zf = zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED)
            try:
                used_names = set()
                for i, (name, content) in enumerate(self._items, 1):
                    if naming == 0:
                        base = str(i)
                    elif naming == 2 and name != content[:24]:
                        base = "".join(c for c in name if c not in '\\/:*?"<>|').strip() or str(i)
                    else:
                        base = "".join(c for c in content if c not in '\\/:*?"<>|')[:12] or str(i)
                    fname = base
                    k = 1
                    while fname in used_names:
                        k += 1
                        fname = f"{base}_{k}"
                    used_names.add(fname)
                    img = make_qr(content, px=size)
                    png_path = os.path.join(out_dir, f"二维码_{fname}.png")
                    img.save(png_path)
                    made.append((fname, content, png_path))
                    if use_zip and zf:
                        zf.write(png_path, f"{fname}.png")
                if use_zip and zf:
                    zf.close()
                return made, tmp_zip, out_dir
            except Exception:
                if zf:
                    try:
                        zf.close()
                    except Exception:
                        pass
                raise

        from app.ui.worker import FnWorker

        def done(result):
            self.run_btn.setEnabled(True)
            self.busy.stop()
            if isinstance(result, Exception):
                self.status.setText(f"生成失败：{result}")
                self.toast("批量生成失败", "error")
                return
            made, tmp_zip, out_dir = result
            lines = [f"✓ {name} ← {content[:40]}" for name, content, _ in made]
            if use_zip and tmp_zip and os.path.exists(tmp_zip):
                Config.bump("stat/converted", 1)
                zip_name = "二维码批量.zip"
                zip_path = os.path.join(out_dir, zip_name)
                import shutil
                shutil.move(tmp_zip, zip_path)
                self._last_dir = out_dir
                self.open_btn.setEnabled(True)
                self.result_edit.setPlainText(
                    "\n".join(lines) + f"\n\n📦 ZIP 已保存：{zip_path}")
                self.status.setText(f"完成：{len(made)} 个二维码 + ZIP 包")
                self.toast(f"已生成 {len(made)} 个二维码并打包", "success")
            else:
                self._last_dir = out_dir
                self.open_btn.setEnabled(bool(made))
                self.result_edit.setPlainText("\n".join(lines))
                self.status.setText(f"完成：{len(made)} 个二维码（保存于 {out_dir}）")
                self.toast(f"已生成 {len(made)} 个二维码", "success")
            Config.bump("stat/converted", len(made))

        from app.ui.worker import FnWorker as _F
        self._worker = _F(job)
        self._worker.done.connect(done)
        self._worker.start()

    def _spinning_guard(self):
        return getattr(self, "_worker", None) and self._worker.isRunning()

    def _open_out(self):
        import subprocess
        if self._last_dir and os.path.isdir(self._last_dir):
            subprocess.Popen(["explorer", self._last_dir])

    def _closeEvent_check(self):
        pass
