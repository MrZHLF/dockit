# -*- coding: utf-8 -*-
"""文字识别 OCR：图片 / 扫描版 PDF → 文本（开源 RapidOCR，全离线），支持截图识字"""
import os
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QScrollArea,
                               QVBoxLayout)

from app.core.config import Config
from app.core.ocr import OcrError, ocr_any
from app.ui import icons
from app.ui.widgets import (BusyBar, Card, DropList, EmptyState, PageTemplate,
                            copy_btn, ghost_btn, note_card, primary_btn)
from app.ui.worker import FnWorker

IMG_SUFFIXES = [".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"]
ALL_SUFFIXES = IMG_SUFFIXES + [".pdf"]


class OcrPage(PageTemplate):
    def __init__(self):
        super().__init__("文字识别 OCR", "图片 / 扫描版 PDF 提取文字（开源 RapidOCR，全离线不联网）",
                         max_width=1400)
        self.worker = None
        self._results: dict[int, tuple[str, int]] = {}   # i -> (text, pages)
        self._n_ok = 0

        cols = QHBoxLayout()
        cols.setSpacing(14)
        self.body.addLayout(cols, 1)

        # ---- 左：文件与选项 ----
        left_card, l1 = self.card("① 添加图片或扫描 PDF",
                                  "支持 png/jpg/bmp/webp/tif 与 PDF（扫描件），可拖拽多个文件")
        self.drop = DropList(ALL_SUFFIXES, single=False,
                             hint="将图片或 PDF 拖拽到此处（也可拖入整个文件夹）")
        l1.addWidget(self.drop, 1)
        # 原图预览：识别后对照原图检查识别对错（用户明确要求，不能识别完就清空）
        self.preview_btn = ghost_btn("预览原图", "eye")
        self.preview_btn.setToolTip("查看选中文件的原图，对照检查识别结果（PDF 显示前 5 页）")
        self.preview_btn.clicked.connect(self._preview_source)
        l1.addWidget(self.preview_btn)
        cols.addWidget(left_card, 5)

        right = QVBoxLayout()
        right.setSpacing(14)
        cols.addLayout(right, 4)

        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("② 识别选项")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        row = QHBoxLayout()
        lab = QLabel("PDF 页码范围")
        lab.setObjectName("CardDesc")
        row.addWidget(lab)
        self.page_spec = QLineEdit()
        self.page_spec.setPlaceholderText("留空=全部页；也可填 1-3,5（仅对 PDF 生效）")
        row.addWidget(self.page_spec, 1)
        l2.addLayout(row)
        btn_row = QHBoxLayout()
        self.run_btn = primary_btn("开始识别", "play")
        self.run_btn.setFixedHeight(38)
        self.run_btn.setToolTip("识别所有已添加文件（快捷键 Ctrl+Enter）")
        btn_row.addWidget(self.run_btn)
        self.shot_btn = ghost_btn("截图识字", "camera")
        self.shot_btn.setToolTip("框选屏幕任意位置，自动识别其中的文字")
        btn_row.addWidget(self.shot_btn)
        btn_row.addStretch(1)
        l2.addLayout(btn_row)
        self.busy = BusyBar()
        l2.addWidget(self.busy)
        self.status = QLabel("首次识别需加载 OCR 引擎（约 10~15 秒，视电脑而定）；" "每页耗时与内容密度相关，批量识别时下方会显示预计剩余时间")
        self.status.setObjectName("HintLabel")
        self.status.setWordWrap(True)
        l2.addWidget(self.status)
        right.addWidget(c2)

        # ---- 右：结果 ----
        c3 = Card()
        l3 = c3.layout()
        head = QHBoxLayout()
        t3 = QLabel("识别结果")
        t3.setObjectName("CardTitle")
        head.addWidget(t3)
        head.addStretch(1)
        head.addWidget(copy_btn(lambda: self.output.toPlainText(), self.toast, "复制结果"))
        self.save_btn = ghost_btn("保存为 TXT", "save")
        head.addWidget(self.save_btn)
        self.docx_btn = ghost_btn("保存为 Word", "doc")
        self.docx_btn.setToolTip("识别结果转为可编辑的 docx 文档")
        head.addWidget(self.docx_btn)
        self.to_copybook_btn = ghost_btn("做成字帖", "edit")
        self.to_copybook_btn.setToolTip("把识别结果送入字帖生成器")
        head.addWidget(self.to_copybook_btn)
        self.to_wrong_btn = ghost_btn("存入错题本", "add")
        self.to_wrong_btn.setToolTip("把当前页面图片和文字存入错题本")
        head.addWidget(self.to_wrong_btn)
        l3.addLayout(head)
        self.ocr_empty = EmptyState("识别结果会显示在这里", [
            "① 在左侧添加图片或扫描 PDF（也可直接拖拽进来）",
            "② 点「开始识别」（快捷键 Ctrl+Enter），或用「截图识字」",
            "③ 完成后点「预览原图」对照检查识别对错",
        ], icon="🔍")
        l3.addWidget(self.ocr_empty, 1)
        self.output = QPlainTextEdit()
        self.output.setPlaceholderText("识别出的文字会显示在这里，可复制或保存…")
        self.output.setStyleSheet(MONO_CSS)
        self.output.setVisible(False)
        l3.addWidget(self.output, 1)
        right.addWidget(c3, 1)

        note_card(right, ["纯本地识别，内容不会上传；对屏幕截图、扫描件、拍照文档效果好。"])

        self.run_btn.clicked.connect(self._run)
        self.shot_btn.clicked.connect(self._shot_ocr)
        self.save_btn.clicked.connect(self._save_txt)
        self.docx_btn.clicked.connect(self._save_docx)
        self.to_copybook_btn.clicked.connect(self._to_copybook)
        self.to_wrong_btn.clicked.connect(self._to_wrongbook)
        self._bind_run_shortcut()
        self._ocr_progress = {"file": "", "cur": 0, "total": 0}
        self._poll = QTimer(self)
        self._poll.setInterval(200)
        self._poll.timeout.connect(self._poll_progress)

    def _bind_run_shortcut(self):
        """Ctrl+Enter 快捷执行"""
        from PySide6.QtGui import QKeySequence, QShortcut
        sc = QShortcut(QKeySequence("Ctrl+Return"), self)
        sc.setContext(Qt.WidgetWithChildrenShortcut)
        sc.activated.connect(self._shortcut_run)

    def _shortcut_run(self):
        if hasattr(self, "run_btn") and self.run_btn.isEnabled():
            self.run_btn.click()

    # ---------------- 批量识别 ----------------
    def _run(self):
        if not self.drop.paths:
            self.toast("请先添加图片或 PDF", "warn")
            return
        self._results.clear()
        self._n_ok = 0
        self._show_result(False)   # 识别中先回到空态，结束后再切换
        self.run_btn.setEnabled(False)
        self.busy.start()
        spec = self.page_spec.text().strip()
        jobs = [(p, spec) for p in self.drop.paths]
        self._ocr_progress = {"file": "", "cur": 0, "total": 0}
        self._poll.start()
        self.status.setText(f"正在识别 {len(jobs)} 个文件…")
        try:
            self.worker = FnWorker(lambda: self._run_all(jobs))
            self.worker.done.connect(self._on_all_done)
            self.worker.start()
        except Exception as e:
            self._finish_ui()
            self.status.setText(f"任务启动失败：{e}")

    def _run_all(self, jobs):
        """线程内顺序执行，返回 [(name, text_or_error, ok)]"""
        out = []
        for p, spec in jobs:
            def cb(cur, total, _p=os.path.basename(p)):
                self._ocr_progress.update(file=_p, cur=cur, total=total)
            try:
                text, n = ocr_any(p, spec, progress=cb)
                out.append((os.path.basename(p), text, True, n))
            except OcrError as e:
                out.append((os.path.basename(p), str(e), False, 0))
            except Exception as e:
                out.append((os.path.basename(p), f"{type(e).__name__}: {e}", False, 0))
        return out

    def _poll_progress(self):
        d = self._ocr_progress
        if not d.get("total"):
            return
        now = time.perf_counter()
        if not hasattr(self, "_page_t0"):
            self._page_t0 = now
            self._page_durs: list[float] = []
            self._last_cur = 0
        if d.get("cur", 0) != self._last_cur:
            self._page_durs.append(now - self._page_t0)
            self._page_durs = self._page_durs[-3:]
            self._page_t0 = now
            self._last_cur = d["cur"]
        eta = ""
        remain = d["total"] - d["cur"]
        if remain > 0 and self._page_durs:
            avg = sum(self._page_durs) / len(self._page_durs)
            eta = f" · 预计剩余 ~{max(1, int(avg * remain + 0.5))} 秒"
        self.status.setText(
            f"正在识别 {d['file']}：第 {d['cur']}/{d['total']} 页{eta}…")

    def _on_all_done(self, result):
        self._finish_ui()
        self._poll.stop()
        if isinstance(result, Exception):
            self.status.setText(f"识别失败：{result}")
            self.toast("识别失败", "error")
            return
        parts, fails = [], 0
        for j, (name, text, ok, _n) in enumerate(result):
            if ok:
                parts.append(f"──────── {name} ────────\n{text}" if len(result) > 1 else text)
                self._n_ok += 1
            else:
                fails += 1
                parts.append(f"──────── {name} ────────\n✗ {text}")
        # 文件保留在列表中不清空：用户需要点「预览原图」对照检查识别对错
        self.output.setPlainText("\n\n".join(parts))
        summary = (f"完成：成功 {self._n_ok} 个" + (f"，失败 {fails} 个" if fails else "")
                   + " · 可点「预览原图」对照检查")
        self.status.setText(summary)
        from app.ui.widgets import beep_done
        beep_done()
        if self._n_ok:
            Config.bump("stat/converted", self._n_ok)
            self.toast(f"识别完成：成功 {self._n_ok} 个", "success" if not fails else "info")
        elif fails:
            self.toast("识别失败，请查看错误信息", "error")

    def _finish_ui(self):
        self.run_btn.setEnabled(True)
        self.busy.stop()

    def _show_result(self, has: bool):
        """空态引导 ⇄ 结果文本框 切换"""
        self.ocr_empty.setVisible(not has)
        self.output.setVisible(has)

    # ---------------- 原图预览（对照识别结果） ----------------
    def _selected_path(self) -> str:
        it = self.drop.list.currentItem()
        if it is not None:
            return self.drop.paths[it.data(Qt.UserRole)]
        if len(self.drop.paths) == 1:
            return self.drop.paths[0]
        return ""

    def _preview_source(self):
        """弹窗显示选中文件的原图/扫描页，便于对照检查识别结果"""
        path = self._selected_path()
        if not path:
            self.toast("先在列表中点选一个文件再预览", "warn")
            return
        if os.path.exists(path):
            st = os.path.getsize(path) / 1e6
            if st > 80:
                self.toast(f"文件过大（{st:.0f}MB），跳过预览", "warn")
                return
        pages = self._preview_pages(path)
        if not pages:
            self.toast("无法预览该文件", "error")
            return
        dlg = QDialog(self.window())
        dlg.setWindowTitle(f"原图预览 — {os.path.basename(path)}")
        dlg.resize(780, 860)
        v = QVBoxLayout(dlg)
        v.setContentsMargins(10, 10, 10, 10)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QScrollArea.NoFrame)
        holder = QWidget()
        hv = QVBoxLayout(holder)
        hv.setContentsMargins(0, 0, 0, 0)
        hv.setSpacing(12)
        for pm, tag in pages:
            lab = QLabel()
            lab.setAlignment(Qt.AlignCenter)
            lab.setPixmap(pm.scaledToWidth(700, Qt.SmoothTransformation))
            if tag:
                cap = QLabel(f"第 {tag} 页")
                cap.setAlignment(Qt.AlignCenter)
                cap.setObjectName("HintLabel")
                hv.addWidget(cap)
            hv.addWidget(lab)
        hv.addStretch(1)
        sc.setWidget(holder)
        v.addWidget(sc)
        dlg.exec()

    def _preview_pages(self, path: str) -> list:
        """返回 [(pixmap, 页码或0)]；图片单页，PDF 渲染前 5 页"""
        if path.lower().endswith(".pdf"):
            try:
                import pymupdf
                doc = pymupdf.open(path)
            except Exception:
                return []
            out = []
            try:
                for i in range(min(len(doc), 5)):
                    pix = doc[i].get_pixmap(dpi=100)
                    img = QImage(pix.samples, pix.width, pix.height,
                                 pix.stride, QImage.Format_RGB888).copy()
                    out.append((QPixmap.fromImage(img), i + 1))
            finally:
                doc.close()
            return out
        pm = QPixmap(path)
        if pm.isNull():
            return []
        return [(pm, 0)]

    # ---------------- 截图识字 ----------------
    def _shot_ocr(self):
        w = self.window()
        if not hasattr(w, "start_screenshot"):
            self.toast("当前窗口不支持截图", "warn")
            return
        self.shot_btn.setEnabled(False)
        w.start_screenshot(self._on_shot_done)

    def _on_shot_done(self, msg: str):
        try:
            if not msg:
                return   # 用户取消
            pm = None
            if msg.startswith("已保存："):
                d = str(Config.get("output/last_dir", "") or "")
                path = os.path.join(d, msg[len("已保存："):])
                pm = _pixmap_from(path)
            elif "剪贴板" in msg:
                pm = QApplication.clipboard().pixmap()
            if pm is None or pm.isNull():
                self.toast("未获取到截图画面", "warn")
                return
            self.status.setText("正在识别截图…")
            self.busy.start()
            img = _pixmap_to_pil(pm)
            self.worker = FnWorker(lambda: self._run_shot(img))
            self.worker.done.connect(self._on_shot_ocr_done)
            self.worker.start()
        finally:
            self.shot_btn.setEnabled(True)

    def _run_shot(self, img):
        from app.core.ocr import ocr_pil
        try:
            return ocr_pil(img)
        except Exception as e:
            return (f"识别失败：{e}", 0)

    def _on_shot_ocr_done(self, result):
        self._finish_ui()
        if isinstance(result, Exception):
            self.status.setText(f"截图识别失败：{result}")
            return
        text, n = result
        self._show_result(True)
        self.output.setPlainText(text)
        self.status.setText(f"截图识别完成：{n} 行")
        self.toast("截图识字完成，结果已填入", "success")

    # ---------------- 保存 ----------------
    def _save_txt(self):
        from PySide6.QtWidgets import QFileDialog
        text = self.output.toPlainText().strip()
        if not text:
            self.toast("暂无识别结果", "warn")
            return
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        path, _ = QFileDialog.getSaveFileName(self.window(), "保存识别结果",
                                              os.path.join(d, "识别结果.txt"),
                                              "文本文件 (*.txt)")
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
        except OSError as e:
            self.toast(f"保存失败：{e}", "error")
            return
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        from app.core import history as _hist
        _hist.record("文字识别 OCR", self.drop.paths[0] if self.drop.paths else "", path)
        self.toast(f"已保存：{os.path.basename(path)}", "success")

    def _to_copybook(self):
        """把识别结果送入字帖生成器"""
        text = self.output.toPlainText().strip()
        if not text:
            self.toast("暂无识别结果", "warn"); return
        w = self.window()
        w.navigate("copybook")
        pg = w._page_widgets.get("copybook")
        if pg:
            pg.input.setPlainText(text)
            pg._regen()
            self.toast("识别结果已送入字帖生成器", "success")

    def _to_wrongbook(self):
        """把第一张图片存入错题本，文字作为笔记"""
        text = self.output.toPlainText().strip()
        if not self.drop.paths:
            self.toast("请先添加图片", "warn"); return
        w = self.window()
        w.navigate("wrongbook")
        pg = w._page_widgets.get("wrongbook")
        if not pg:
            self.toast("错题本页面未就绪", "warn"); return
        from PySide6.QtGui import QPixmap
        pm = QPixmap(self.drop.paths[0])
        if pm.isNull():
            self.toast("图片无法读取", "warn"); return
        pg._add_pixmap(pm)
        if text:
            pg.entries[-1]["note"] = text[:200]
            pg._persist()
        pg._reload_list()
        self.toast("已存入错题本（含识别文字笔记）", "success")

    def _save_docx(self):
        from PySide6.QtWidgets import QFileDialog
        text = self.output.toPlainText().strip()
        if not text:
            self.toast("暂无识别结果", "warn")
            return
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        path, _ = QFileDialog.getSaveFileName(self.window(), "保存为 Word 文档",
                                              os.path.join(d, "识别结果.docx"),
                                              "Word 文档 (*.docx)")
        if not path:
            return
        try:
            from docx import Document
            from docx.shared import Pt as _Pt
            from docx.oxml.ns import qn as _qn
            doc = Document()
            for line in text.splitlines():
                para = doc.add_paragraph("")
                run = para.add_run(line)
                run.font.size = _Pt(11)
                run.font.name = "Microsoft YaHei"
                run._element.rPr.rFonts.set(_qn("w:eastAsia"), "微软雅黑")
            doc.save(path)
        except Exception as e:
            self.toast(f"保存失败：{e}", "error")
            return
        Config.set("output/last_dir", os.path.dirname(path))
        Config.bump("stat/converted", 1)
        from app.core import history as _hist
        _hist.record("文字识别 OCR", self.drop.paths[0] if self.drop.paths else "", path)
        self.toast(f"已保存：{os.path.basename(path)}", "success")


MONO_CSS = "font-family:Microsoft YaHei,Consolas,monospace;font-size:13px;"


def _pixmap_from(path: str):
    from PySide6.QtGui import QPixmap
    return QPixmap(path) if os.path.exists(path) else None


def _pixmap_to_pil(pm):
    from PIL import Image
    img = pm.toImage().convertToFormat(QImage.Format_RGBA8888)
    w, h = img.width(), img.height()
    ptr = img.constBits()
    arr = bytes(ptr) if hasattr(ptr, "__bytes__") else bytes(ptr.asarray())
    from PIL import ImageOps
    pil = Image.frombytes("RGBA", (w, h), arr).convert("RGB")
    return ImageOps.exif_transpose(pil)
