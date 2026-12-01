# -*- coding: utf-8 -*-
"""错题本：截图/拍照/导入图片收集错题，科目标签管理，勾选组卷打印（家长学生刚需）"""
import os
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtPrintSupport import QPrintPreviewDialog, QPrinter
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog,
                               QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QPlainTextEdit,
                               QPushButton, QVBoxLayout, QWidget)

from app.core import wrongbook
from app.core.config import Config, data_dir
from app.ui.widgets import (Card, PageTemplate, ghost_btn, note_card, primary_btn,
                            soft_btn)


class WrongBookPage(PageTemplate):
    def __init__(self):
        super().__init__("错题本", "截图/拍照收集错题，按科目整理，一键组卷打印复习卷",
                         max_width=1400)
        self.entries: list[dict] = wrongbook.load_entries()
        self._shot_pending = False

        root = QVBoxLayout()
        root.setSpacing(10)
        self.body.addLayout(root, 1)

        # ---- 工具行 ----
        c0 = Card()
        l0 = c0.layout()
        l0.setContentsMargins(12, 8, 12, 8)
        r0 = QHBoxLayout()
        r0.setSpacing(6)
        self.shot_btn = primary_btn("＋ 截图收集", "camera")
        self.shot_btn.setToolTip("框选屏幕上的题目，自动收入错题本（也可用全局热键后在此粘贴）")
        r0.addWidget(self.shot_btn)
        b_img = ghost_btn("＋ 导入图片", "add")
        r0.addWidget(b_img)
        self.paste_btn = ghost_btn("粘贴截图", "clear")
        self.paste_btn.setToolTip("把剪贴板中的截图收入错题本（Ctrl+V）")
        r0.addWidget(self.paste_btn)
        r0.addWidget(QLabel("　科目"))
        self.subject = QComboBox()
        self.subject.setEditable(True)
        self.subject.addItems(["数学", "语文", "英语", "物理", "化学", "生物", "历史", "地理", "其他"])
        r0.addWidget(self.subject)
        self.filter = QComboBox()
        self.filter.addItem("全部科目")
        self.filter.currentTextChanged.connect(self._reload_list)
        r0.addWidget(self.filter)
        r0.addStretch(1)
        self.bak_btn = ghost_btn("备份数据", "save")
        self.bak_btn.setToolTip("把全部错题打包为 zip，换电脑/重装前先备份")
        r0.addWidget(self.bak_btn)
        self.rst_btn = ghost_btn("从备份恢复", "open")
        r0.addWidget(self.rst_btn)
        l0.addLayout(r0)
        self.data_hint = QLabel(f"数据保存在本机：{wrongbook.data_path()}")
        self.data_hint.setObjectName("HintLabel")
        self.tag_filter = None
        self.data_hint.setTextInteractionFlags(Qt.TextSelectableByMouse)
        l0.addWidget(self.data_hint)
        root.addWidget(c0)

        # ---- 新手引导（空列表时显示，讲清楚这个页面是干什么的）----
        self.guide_card = Card()
        gl = self.guide_card.layout()
        gt = QLabel("错题本是干什么的？")
        gt.setObjectName("CardTitle")
        gl.addWidget(gt)
        note_card(gl, [
            "给孩子整理错题用的：把试卷/练习册上的错题拍照或截图收进来，按科目归档；"
            "考试前勾选错题，一键排成一份「错题复习卷」打印重做，不用再手抄错题。",
            "三步上手：① 点「＋ 截图收集」框选屏幕上的题目（或「＋ 导入图片」选照片文件）→ "
            "② 在右侧选科目、记录错因/知识点 → ③ 勾选要复习的题，点「组卷打印」或「导出 PDF」。",
            "所有数据只存在本机；换电脑前点「备份数据」打包，新机器点「从备份恢复」。"
            "截图后可直接 Ctrl+V 粘贴进来。",
        ])
        self.guide_card.setVisible(not self.entries)
        root.addWidget(self.guide_card)

        # ---- 错题统计卡（有题时显示）：科目分布条形可点击联动筛选 ----
        self.stats_card = Card()
        sl = self.stats_card.layout()
        st = QLabel("错题统计")
        st.setObjectName("CardTitle")
        sl.addWidget(st)
        self.stats_summary = QLabel("")
        self.stats_summary.setObjectName("HintLabel")
        sl.addWidget(self.stats_summary)
        self.stats_body = QVBoxLayout()
        self.stats_body.setSpacing(5)
        sl.addLayout(self.stats_body)
        self.stats_card.setVisible(False)
        root.addWidget(self.stats_card)

        # ---- 主体双栏 ----
        cols = QHBoxLayout()
        cols.setSpacing(14)
        root.addLayout(cols, 1)

        left = QVBoxLayout()
        left.setSpacing(6)
        c1 = Card()
        l1 = c1.layout()
        head = QHBoxLayout()
        t1 = QLabel("题目列表（勾选组卷）")
        t1.setObjectName("CardTitle")
        head.addWidget(t1)
        head.addStretch(1)
        self.count_label = QLabel("")
        self.count_label.setObjectName("HintLabel")
        head.addWidget(self.count_label)
        l1.addLayout(head)
        self.listw = QListWidget()
        self.listw.setSelectionMode(QListWidget.ExtendedSelection)
        self.listw.setIconSize(_icon_size())
        self.listw.itemSelectionChanged.connect(self._show_detail)
        self.listw.setUniformItemSizes(False)
        l1.addWidget(self.listw, 1)
        row = QHBoxLayout()
        b_up = ghost_btn("组卷打印", "play")
        row.addWidget(b_up)
        self.pdf_btn = ghost_btn("导出 PDF", "save")
        row.addWidget(self.pdf_btn)
        self.chk_all = QCheckBox("全选")
        row.addWidget(self.chk_all)
        b_del = ghost_btn("删除所选", "remove")
        row.addWidget(b_del)
        row.addStretch(1)
        l1.addLayout(row)
        left.addWidget(c1, 1)
        cols.addLayout(left, 5)

        # ---- 详情栏 ----
        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("题目详情")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        self.detail_img = _DetailLabel("左侧选择题目查看")
        self.detail_img.setMinimumHeight(300)
        self.detail_img.setAlignment(Qt.AlignCenter)
        self._sync_detail_style()
        self.detail_img.on_double_click = self._open_full_image
        l2.addWidget(self.detail_img, 1)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("科目"))
        self.edit_subject = QComboBox()
        self.edit_subject.setEditable(True)
        self.edit_subject.addItems(["数学", "语文", "英语", "物理", "化学", "生物", "历史", "地理", "其他"])
        row2.addWidget(self.edit_subject, 1)
        self.ocr_btn = ghost_btn("提取文字", "eye")
        self.ocr_btn.setToolTip("OCR 识别题目文字（便于搜索与录入）")
        row2.addWidget(self.ocr_btn)
        l2.addLayout(row2)
        self.note_edit = QPlainTextEdit()
        self.note_edit.setPlaceholderText("笔记 / 错因 / 涉及知识点（会印在错题卷上）…")
        self.note_edit.setMaximumHeight(110)
        l2.addWidget(self.note_edit)
        tags_row = QHBoxLayout()
        tags_row.addWidget(QLabel("标签"))
        self.tags_edit = QLineEdit()
        self.tags_edit.setPlaceholderText("逗号分隔，如：一元二次方程, 计算失误（统计卡按标签汇总）")
        tags_row.addWidget(self.tags_edit, 1)
        l2.addLayout(tags_row)
        row3 = QHBoxLayout()
        self.save_btn = soft_btn("保存修改")
        row3.addWidget(self.save_btn)
        row3.addStretch(1)
        l2.addLayout(row3)
        cols.addWidget(c2, 4)

        # ---- 信号 ----
        self.shot_btn.clicked.connect(self._shot_collect)
        b_img.clicked.connect(self._import_images)
        self.paste_btn.clicked.connect(self._paste_clipboard)
        b_up.clicked.connect(self._make_paper)
        self.pdf_btn.clicked.connect(lambda: self._make_paper(to_pdf=True))
        b_del.clicked.connect(self._delete_selected)
        self.chk_all.toggled.connect(self._toggle_all)
        self.save_btn.clicked.connect(self._save_detail)
        self.ocr_btn.clicked.connect(self._ocr_current)
        from app.ui.theme import ThemeManager
        ThemeManager.instance().changed.connect(lambda *_a: self._sync_detail_style())
        self.bak_btn.clicked.connect(self._backup)
        self.rst_btn.clicked.connect(self._restore)
        self._reload_list()
        self._sync_filter_items()

        sc_paste = QShortcut(QKeySequence("Ctrl+V"), self)
        sc_paste.setContext(Qt.WidgetWithChildrenShortcut)
        sc_paste.activated.connect(self._paste_clipboard)

    # ---------------- 列表 ----------------
    def _sync_filter_items(self):
        cur = self.filter.currentText()
        subjects = ["全部科目"] + sorted({e.get("subject", "") for e in self.entries
                                          if e.get("subject")})
        self.filter.blockSignals(True)
        self.filter.clear()
        self.filter.addItems(subjects)
        if cur in subjects:
            self.filter.setCurrentText(cur)
        self.filter.blockSignals(False)

    def showEvent(self, e):
        # 页面可能被后台预构建：其它页面（如 OCR「存入错题本」）新增了题目时
        # 需要重新加载；条目数没变则不动，避免丢失用户当前选中与未保存的笔记
        super().showEvent(e)
        fresh = wrongbook.load_entries()
        if len(fresh) != len(self.entries):
            self.entries = fresh
            self.tag_filter = None
            self._reload_list()
            self._sync_filter_items()

    def _reload_list(self):
        f = self.filter.currentText()
        self.listw.clear()
        n = 0
        for e in self.entries:
            if f != "全部科目" and e.get("subject") != f:
                continue
            if self.tag_filter and self.tag_filter not in e.get("tags", []):
                continue
            it = QListWidgetItem(_entry_title(e))
            it.setData(Qt.UserRole, e["id"])
            it.setToolTip(e.get("note", "") or e["image"])
            pm = QPixmap(e["image"])
            if not pm.isNull():
                it.setIcon(pm.scaled(_icon_size(), Qt.KeepAspectRatio,
                                     Qt.SmoothTransformation))
            self.listw.addItem(it)
            n += 1
        self.count_label.setText(f"共 {n} 题")
        # 有题了就收起新手引导
        if hasattr(self, "guide_card"):
            self.guide_card.setVisible(n == 0)
        self._refresh_stats()

    def _refresh_stats(self):
        """错题统计：科目分布条形（点击联动筛选）+ 近期新增摘要"""
        if not hasattr(self, "stats_body"):
            return
        while self.stats_body.count():
            it = self.stats_body.takeAt(0)
            w = it.widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        entries = self.entries or []
        if not entries:
            self.stats_card.setVisible(False)
            return
        self.stats_card.setVisible(True)
        import time as _t
        now = _t.time()
        d7 = sum(1 for e in entries if now - e.get("created", 0) < 7 * 86400)
        d30 = sum(1 for e in entries if now - e.get("created", 0) < 30 * 86400)
        self.stats_summary.setText(
            f"累计 {len(entries)} 题 · 近 7 天新增 {d7} · 近 30 天新增 {d30}"
            + (f" · 高频科目见下（点击条形只看该科）" if len(entries) >= 3 else ""))
        from collections import Counter
        from app.ui.theme import ThemeManager
        pal = ThemeManager.instance().pal
        acc = pal["accent"]
        by_sub = Counter((e.get("subject") or "未分类") for e in entries)
        top = by_sub.most_common(6)
        maxc = top[0][1]
        # 高频知识点 chips（来自条目标签，≥2 次进入榜单）
        tag_counter = Counter(t for e in entries for t in e.get("tags", []))
        hot_tags = [t for t, n in tag_counter.most_common(8) if n >= 2]
        if hot_tags:
            chips_row = QHBoxLayout()
            chips_row.setSpacing(6)
            cap = QLabel("高频知识点")
            cap.setObjectName("CardTitle")
            chips_row.addWidget(cap)
            chips_row.addSpacing(4)
            for t in hot_tags:
                chip = QPushButton(f"{t} ×{tag_counter[t]}")
                chip.setObjectName("Ghost")
                chip.setCursor(Qt.PointingHandCursor)
                chip.setToolTip(f"点击只看标签「{t}」的错题")
                chip.clicked.connect(lambda _=False, tg=t: self._filter_tag(tg))
                chips_row.addWidget(chip)
            chips_row.addStretch(1)
            holder_chips = QWidget()
            holder_chips.setLayout(chips_row)
            self.stats_body.addWidget(holder_chips)
        for sub, cnt in top:
            row = QHBoxLayout()
            row.setSpacing(10)
            name = QPushButton(sub)
            name.setObjectName("Ghost")
            name.setCursor(Qt.PointingHandCursor)
            name.setFixedWidth(120)
            name.setStyleSheet("QPushButton{text-align:left;padding:0 4px;}")
            name.setToolTip(f"点击只看「{sub}」的 {cnt} 道错题")
            name.clicked.connect(lambda _=False, s=sub: self._filter_subject(s))
            row.addWidget(name)
            bar = QLabel()
            bar.setFixedHeight(10)
            bar.setFixedWidth(max(8, int(300 * cnt / maxc)))
            bar.setStyleSheet(f"background:{acc};border-radius:5px;")
            row.addWidget(bar)
            row.addWidget(QLabel(f"{cnt} 题"))
            row.addStretch(1)
            holder = QWidget()
            holder.setLayout(row)
            self.stats_body.addWidget(holder)

    def _filter_tag(self, tag: str):
        """只看带某知识点的错题（统计卡 chips 点击）"""
        self.tag_filter = tag
        self._reload_list()
        self.toast(f"已筛选：标签「{tag}」（切科目或重新进入本页可清除）", "info")

    def _filter_subject(self, sub: str):
        self.tag_filter = None
        idx = self.filter.findText(sub)
        if idx >= 0:
            self.filter.setCurrentIndex(idx)
            self._reload_list()
            self._sync_filter_items()

    def _current_entry(self):
        it = self.listw.currentItem()
        if not it:
            return None
        eid = it.data(Qt.UserRole)
        for e in self.entries:
            if e["id"] == eid:
                return e
        return None

    def _show_detail(self):
        e = self._current_entry()
        if not e:
            return
        pm = QPixmap(e["image"])
        if not pm.isNull():
            self.detail_img.setPixmap(pm.scaled(
                max(200, self.detail_img.width()), max(200, self.detail_img.height()),
                Qt.KeepAspectRatio, Qt.SmoothTransformation))
        self.edit_subject.setCurrentText(e.get("subject", "") or "")
        self.note_edit.setPlainText(e.get("note", ""))
        self.tags_edit.setText(", ".join(e.get("tags", [])))

    def _persist(self):
        wrongbook.save_entries(self.entries)

    # ---------------- 收集 ----------------
    def _shot_collect(self):
        w = self.window()
        if not hasattr(w, "start_screenshot"):
            self.toast("当前窗口不支持截图", "warn")
            return
        self.shot_btn.setEnabled(False)
        w.start_screenshot(self._on_shot_done)

    def _on_shot_done(self, msg: str):
        try:
            if not msg:
                return
            pm = None
            if msg.startswith("已保存："):
                d = str(Config.get("output/last_dir", "") or "")
                from PySide6.QtGui import QPixmap as _QP
                path = os.path.join(d, msg[len("已保存："):])
                pm = _QP(path) if os.path.exists(path) else None
            elif "剪贴板" in msg:
                pm = QApplication.clipboard().pixmap()
            if pm is None or pm.isNull():
                self.toast("未获取到截图", "warn")
                return
            self._add_pixmap(pm)
        finally:
            self.shot_btn.setEnabled(True)

    def _add_pixmap(self, pm: QPixmap):
        from PIL import Image
        img = pm.toImage().convertToFormat(QImage.Format_RGBA8888)
        import numpy as _np
        arr = bytes(img.constBits())
        pil = Image.frombytes("RGBA", (img.width(), img.height()), arr).convert("RGB")
        subject = self.subject.currentText().strip()
        path = wrongbook.save_pil_image(pil)
        e = wrongbook.add_entry_with_image(path, subject)
        self.entries.append(e)
        self._persist()
        self._sync_filter_items()
        self._reload_list()
        self._select_entry(e["id"])
        self.toast(f"已收入错题本（{subject or '未分类'}），当前 {len(self.entries)} 题", "success")

    def _import_images(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self.window(), "导入错题图片", "",
            "图片 (*.png *.jpg *.jpeg *.webp *.bmp)")
        paths = [p for p in (paths or []) if p]
        if not paths:
            return
        subject = self.subject.currentText().strip()
        for p in paths:
            e = wrongbook.add_entry(p, subject)
            self.entries.append(e)
        self._persist()
        self._sync_filter_items()
        self._reload_list()
        self.toast(f"已导入 {len(paths)} 题", "success")

    def _paste_clipboard(self):
        pm = QApplication.clipboard().pixmap()
        if pm.isNull():
            self.toast("剪贴板中没有图片（先用 Ctrl+Alt+A 截图）", "warn")
            return
        self._add_pixmap(pm)

    def _select_entry(self, eid: str):
        for i in range(self.listw.count()):
            if self.listw.item(i).data(Qt.UserRole) == eid:
                self.listw.setCurrentRow(i)
                return

    # ---------------- 详情 ----------------
    def _sync_detail_style(self):
        from app.ui.theme import ThemeManager
        pal = ThemeManager.instance().pal
        self.detail_img.setStyleSheet(
            f"background:{pal['chip_bg']};color:{pal['text_dim']};border-radius:10px;")

    def _open_full_image(self):
        """双击详情图：全屏查看（点击任意处 / Esc 关闭）"""
        e = self._current_entry()
        if not e:
            return
        pm = QPixmap(e["image"])
        if pm.isNull():
            self.toast("图片无法显示", "warn")
            return
        self._full_dlg = _FullImageDialog(e["image"], self.window())
        self._full_dlg.show()

    def _save_detail(self):
        e = self._current_entry()
        if not e:
            self.toast("请先选择题目", "warn")
            return
        wrongbook.update_entry(e["id"], subject=self.edit_subject.currentText(),
                               note=self.note_edit.toPlainText(),
                               tags=[t.strip() for t in self.tags_edit.text().split(",") if t.strip()],
                               entries=self.entries)
        self._persist()
        self._reload_list()
        self.toast("已保存修改", "success")

    def _backup(self):
        from PySide6.QtWidgets import QFileDialog
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        default = os.path.join(d, time.strftime("错题本备份_%Y%m%d.zip"))
        path, _ = QFileDialog.getSaveFileName(self.window(), "备份错题本",
                                              default, "zip 备份 (*.zip)")
        if not path:
            return
        try:
            wrongbook.backup(path)
        except wrongbook.WrongBookError as e:
            self.toast(str(e), "warn")
            return
        except Exception as e:
            self.toast(f"备份失败：{e}", "error")
            return
        self.toast(f"已备份 {len(self.entries)} 题到 {os.path.basename(path)}", "success")

    def _restore(self):
        from PySide6.QtWidgets import QFileDialog, QMessageBox
        path, _ = QFileDialog.getOpenFileName(self.window(), "从备份恢复",
                                              "", "zip 备份 (*.zip)")
        if not path:
            return
        try:
            n = wrongbook.restore(path)
        except wrongbook.WrongBookError as e:
            self.toast(str(e), "warn")
            return
        except Exception as e:
            self.toast(f"恢复失败：{e}", "error")
            return
        self.entries = wrongbook.load_entries()
        self._sync_filter_items()
        self._reload_list()
        self.toast(f"恢复完成，共 {n} 题", "success")

    def _ocr_current(self):
        e = self._current_entry()
        if not e:
            self.toast("请先选择题目", "warn")
            return
        from app.core.ocr import ocr_image
        try:
            text, _n = ocr_image(e["image"])
        except Exception as ex:
            self.toast(f"识别失败：{ex}", "error")
            return
        cur = self.note_edit.toPlainText().strip()
        self.note_edit.setPlainText((cur + "\n" if cur else "") + text)
        self.toast("题目文字已提取到笔记（可编辑后保存）", "success")

    # ---------------- 组卷 ----------------
    def _selected_entries(self) -> list:
        want = {self.listw.item(i).data(Qt.UserRole)
                for i in range(self.listw.count())
                if self.listw.item(i).isSelected()} \
            if not self.chk_all.isChecked() else {e["id"] for e in self.entries}
        return [e for e in self.entries if e["id"] in want]

    def _toggle_all(self, on):
        if on:
            self.listw.selectAll()

    def _make_paper(self, to_pdf: bool = False):
        picked = self._selected_entries()
        if not picked:
            self.toast("请先在列表中勾选/选择要组卷的题目", "warn")
            return
        from PySide6.QtGui import QTextDocument, QFont
        from app.core.wrongbook import build_paper_html
        title = "错题复习卷"
        doc = QTextDocument()
        doc.setDefaultFont(QFont("Microsoft YaHei", 11))
        doc.setHtml(build_paper_html(picked, title))
        if to_pdf:
            d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
            path, _ = QFileDialog.getSaveFileName(self.window(), "导出错题卷 PDF",
                                                  os.path.join(d, title + ".pdf"),
                                                  "PDF 文件 (*.pdf)")
            if not path:
                return
            printer = QPrinter(QPrinter.HighResolution)
            printer.setOutputFormat(QPrinter.PdfFormat)
            printer.setOutputFileName(path)
            doc.print_(printer)
            Config.set("output/last_dir", os.path.dirname(path))
            Config.bump("stat/converted", 1)
            self.toast(f"错题卷已导出：{os.path.basename(path)}", "success")
        else:
            printer = QPrinter(QPrinter.HighResolution)
            preview = QPrintPreviewDialog(printer, self.window())
            preview.paintRequested.connect(lambda p: doc.print_(p))
            preview.exec()

    def _delete_selected(self):
        sel = [self.listw.item(i).data(Qt.UserRole) for i in range(self.listw.count())
               if self.listw.item(i).isSelected()]
        if not sel:
            self.toast("请先选择要删除的题目", "warn")
            return
        from PySide6.QtWidgets import QMessageBox
        r = QMessageBox.question(
            self.window(), "删除题目",
            f"确定删除所选的 {len(sel)} 道题目？删除后不可恢复。")
        if r != QMessageBox.StandardButton.Yes:
            return
        for eid in sel:
            wrongbook.delete_entry(eid, self.entries)
        self._persist()
        self._reload_list()
        self._sync_filter_items()
        self.detail_img.setText("左侧选择题目查看")
        self.toast("已删除", "info")


class _DetailLabel(QLabel):
    """详情图：支持双击全屏查看"""

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self.on_double_click = None
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("双击全屏查看")

    def mouseDoubleClickEvent(self, e):
        if self.on_double_click:
            self.on_double_click()
        e.accept()


class _FullImageDialog(QDialog):
    """全屏图片查看：铺满窗口、黑底，点击或 Esc 关闭"""

    def __init__(self, image_path: str, parent=None):
        super().__init__(parent, Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setStyleSheet("background:#101418;")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lab = QLabel(self)
        lab.setAlignment(Qt.AlignCenter)
        pm = QPixmap(image_path)
        scr = QApplication.primaryScreen().availableGeometry()
        lab.setPixmap(pm.scaled(scr.width(), scr.height(), Qt.KeepAspectRatio,
                                Qt.SmoothTransformation))
        lay.addWidget(lab)
        hint = QLabel("点击任意处关闭", self)
        hint.setStyleSheet("color:#7A8699;font-size:12px;background:transparent;")
        hint.setAlignment(Qt.AlignCenter)
        lay.addWidget(hint)
        self.resize(scr.width(), scr.height())

    def mousePressEvent(self, e):
        self.close()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)


def _icon_size():
    from PySide6.QtCore import QSize
    return QSize(96, 72)


def _entry_title(e: dict) -> str:
    import time
    ts = time.strftime("%m-%d %H:%M", time.localtime(e.get("created", 0)))
    sub = e.get("subject") or "未分类"
    note = (e.get("note") or "").strip().splitlines()
    hint = f"　{note[0][:16]}…" if note else ""
    return f"[{sub}] {ts}{hint}"
