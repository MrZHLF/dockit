# -*- coding: utf-8 -*-
"""设置页：主题、主题色、输出偏好、数据管理"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QHBoxLayout,
                               QLabel, QLineEdit, QMessageBox, QPushButton,
                               QRadioButton, QVBoxLayout)

from app.core.config import Config, config_path, data_dir, log_dir
from app.ui.theme import ACCENT_COLORS, ACCENT_NAMES, ThemeManager
from app.ui.widgets import Card, PageTemplate, ghost_btn


class SettingsPage(PageTemplate):
    def __init__(self):
        super().__init__("设置", "个性化外观与转换偏好，所有设置保存在本机", max_width=1400)

        # ---------- 外观 ----------
        c1 = Card()
        l1 = c1.layout()
        t = QLabel("外观")
        t.setObjectName("CardTitle")
        l1.addWidget(t)

        row = QHBoxLayout()
        lab = QLabel("主题模式")
        lab.setObjectName("CardDesc")
        lab.setMinimumWidth(110)
        row.addWidget(lab)
        self.theme_group = QButtonGroup(self)
        for i, (mode, name) in enumerate([("auto", "跟随系统"), ("light", "浅色"), ("dark", "深色")]):
            b = QRadioButton(name)
            self.theme_group.addButton(b, i)
            row.addWidget(b)
        self.theme_group.idClicked.connect(self._set_theme)
        row.addStretch(1)
        l1.addLayout(row)

        row2 = QHBoxLayout()
        lab2 = QLabel("主题色")
        lab2.setObjectName("CardDesc")
        lab2.setMinimumWidth(110)
        row2.addWidget(lab2)
        self.accent_group = QButtonGroup(self)
        for accent_id, name in ACCENT_NAMES.items():
            b = QPushButton(name)
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            color = ACCENT_COLORS[accent_id]
            b.setStyleSheet(
                f"QPushButton{{border-radius:8px;padding:6px 14px;}}"
                f"QPushButton:checked{{background:{color};color:white;border:none;}}")
            self.accent_group.addButton(b)
            b.setProperty("accent_id", accent_id)
            b.clicked.connect(lambda _=False, aid=accent_id: self._set_accent(aid))
            row2.addWidget(b)
        row2.addStretch(1)
        l1.addLayout(row2)
        hint = QLabel("主题立即生效；「跟随系统」会在 Windows 深色模式下自动使用深色主题。")
        hint.setObjectName("HintLabel")
        l1.addWidget(hint)
        self.body.addWidget(c1)

        # ---------- 转换输出 ----------
        c2 = Card()
        l2 = c2.layout()
        t2 = QLabel("转换输出")
        t2.setObjectName("CardTitle")
        l2.addWidget(t2)
        r3 = QHBoxLayout()
        lab3 = QLabel("同名文件")
        lab3.setObjectName("CardDesc")
        lab3.setMinimumWidth(110)
        r3.addWidget(lab3)
        self.conflict = QComboBox()
        self.conflict.addItems(["自动重命名（推荐）", "直接覆盖", "跳过该文件"])
        r3.addWidget(self.conflict, 1)
        l2.addLayout(r3)
        r4 = QHBoxLayout()
        lab4 = QLabel("默认位置")
        lab4.setObjectName("CardDesc")
        lab4.setMinimumWidth(110)
        r4.addWidget(lab4)
        self.default_out = QComboBox()
        self.default_out.addItems(["与源文件相同目录（推荐）", "上次使用的目录"])
        r4.addWidget(self.default_out, 1)
        l2.addLayout(r4)
        self.open_after = QCheckBox("转换完成后自动打开输出文件夹")
        l2.addWidget(self.open_after)
        self.sound_done = QCheckBox("任务完成提示音（批量转换 / 视频导出 / OCR 结束时）")
        l2.addWidget(self.sound_done)
        self.weather_show = QCheckBox("首页显示天气（联网获取，Open-Meteo 开放接口）")
        l2.addWidget(self.weather_show)
        self.conflict.currentIndexChanged.connect(self._persist_output)
        self.default_out.currentIndexChanged.connect(self._persist_output)
        self.open_after.toggled.connect(self._persist_output)
        self.sound_done.toggled.connect(self._persist_output)
        self.weather_show.toggled.connect(self._persist_output)
        r5 = QHBoxLayout()
        lab5 = QLabel("更新源")
        lab5.setObjectName("CardDesc")
        lab5.setMinimumWidth(110)
        r5.addWidget(lab5)
        self.update_url = QLineEdit()
        self.update_url.setPlaceholderText(
            "填 GitHub 仓库地址（https://github.com/用户名/仓库名）即可自动读取 Release；"
            "也可填 JSON 清单：{\"version\":\"1.72.0\",\"download_url\":\"https://…/Setup.exe\"}")
        r5.addWidget(self.update_url, 1)
        l2.addLayout(r5)
        self.update_url.textChanged.connect(self._persist_output)
        self.body.addWidget(c2)

        # ---------- 数据 ----------
        c3 = Card()
        l3 = c3.layout()
        t3 = QLabel("数据与隐私")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        info = QLabel(
            "本程序的文件处理功能完全离线运行，不上传任何文件；仅当你主动使用"
            "「接口调试 / 网络工具 / 截图 / 天气」等功能时，才会按你的操作发起网络请求或访问屏幕画面。\n"
            f"设置与统计保存在：{config_path()}\n"
            f"运行日志保存在：{log_dir()}")
        info.setObjectName("HintLabel")
        info.setWordWrap(True)
        l3.addWidget(info)
        brow = QHBoxLayout()
        clear = ghost_btn("清除全部设置与统计", None)
        clear.clicked.connect(self._clear)
        brow.addWidget(clear)
        reset = ghost_btn("恢复默认设置", "refresh")
        reset.setToolTip("把转换输出/主题等偏好恢复为默认值（不清除激活状态与统计）")
        reset.clicked.connect(self._reset_defaults)
        brow.addWidget(reset)
        brow.addStretch(1)
        l3.addLayout(brow)

        # ---- 数据迁移：换电脑 / 重装前的一键备份与恢复 ----
        mig = QHBoxLayout()
        bak = ghost_btn("备份全部数据", "save")
        bak.setToolTip("把设置、输出历史、收藏、错题本、诗词收藏等全部本机数据打包为一个 zip")
        bak.clicked.connect(self._backup_all)
        mig.addWidget(bak)
        rst = ghost_btn("从备份恢复", "open")
        rst.setToolTip("选择之前备份的 zip，恢复全部数据（恢复后建议重启软件）")
        rst.clicked.connect(self._restore_all)
        mig.addWidget(rst)
        mig.addStretch(1)
        l3.addLayout(mig)
        self.body.addWidget(c3)
        self.body.addStretch(1)

        self._loading = True
        self._load()
        self._loading = False

    def _load(self):
        mode = str(Config.get("ui/theme", "auto"))
        idx = {"auto": 0, "light": 1, "dark": 2}.get(mode, 0)
        self.theme_group.button(idx).setChecked(True)
        accent = str(Config.get("ui/accent", "blue"))
        for b in self.accent_group.buttons():
            if b.property("accent_id") == accent:
                b.setChecked(True)
                break
        conflict = str(Config.get("output/conflict", "rename"))
        self.conflict.setCurrentIndex({"rename": 0, "overwrite": 1, "skip": 2}.get(conflict, 0))
        self.default_out.setCurrentIndex(0 if int(Config.get_int("output/mode", 0)) == 0 else 1)
        self.open_after.setChecked(Config.get_bool("output/open_after", False))
        self.sound_done.setChecked(Config.get_bool("output/sound_done", True))
        self.weather_show.setChecked(Config.get_bool("weather/enabled", True))
        self.update_url.setText(str(Config.get("app/update_url", "") or ""))

    def _set_theme(self, idx: int):
        tm = ThemeManager.instance()
        tm.set_mode(["auto", "light", "dark"][idx])
        w = self.window()
        if hasattr(w, "_apply_theme"):
            w._apply_theme()

    def _set_accent(self, accent_id: str):
        tm = ThemeManager.instance()
        tm.set_accent(accent_id)
        w = self.window()
        if hasattr(w, "_apply_theme"):
            w._apply_theme()
        self.toast(f"主题色已切换为「{ACCENT_NAMES[accent_id]}」", "success")

    def _persist_output(self, *_):
        if self._loading:
            return
        Config.set("output/conflict", ["rename", "overwrite", "skip"][self.conflict.currentIndex()])
        Config.set("output/mode", 0 if self.default_out.currentIndex() == 0 else 1)
        Config.set("output/open_after", self.open_after.isChecked())
        Config.set("output/sound_done", self.sound_done.isChecked())
        Config.set("app/update_url", self.update_url.text().strip())
        Config.set("weather/enabled", self.weather_show.isChecked())

    def _reset_defaults(self):
        r = QMessageBox.question(self.window(), "恢复默认设置",
                                 "把输出位置、同名策略、主题等偏好恢复为默认值？"
                                 "（不影响激活状态与统计数据）")
        if r != QMessageBox.StandardButton.Yes:
            return
        Config.s().remove("output/conflict")
        Config.s().remove("output/mode")
        Config.s().remove("output/open_after")
        Config.s().remove("output/sound_done")
        Config.s().remove("ui/theme")
        Config.s().remove("ui/accent")
        Config.s().remove("app/update_url")
        self._loading = True
        self._load()
        self._loading = False
        self.toast("已恢复默认设置", "success")

    def _clear(self):
        r = QMessageBox.question(self.window(), "确认清除",
                                 "将清除全部设置、统计与最近使用记录，确定继续？")
        if r == QMessageBox.StandardButton.Yes:
            Config.clear_all()
            self.toast("已清除，重启程序后生效", "success")

    # ---------------- 数据迁移：备份 / 恢复 ----------------
    def _backup_all(self):
        """把整个数据目录（设置/历史/收藏/错题本/诗词缓存等）打包为 zip"""
        import datetime as _dt
        import os as _os
        import zipfile as _zf
        src = data_dir()
        if not _os.path.isdir(src):
            self.toast("没有可备份的数据", "warn")
            return
        try:
            Config.s().sync()   # QSettings 有写缓冲，先落盘再打包
        except Exception:
            pass
        from PySide6.QtWidgets import QFileDialog
        default = _os.path.join(
            _os.path.expanduser("~"), "Documents",
            f"DocKit-备份-{_dt.date.today().strftime('%Y%m%d')}.zip")
        path, _ = QFileDialog.getSaveFileName(self.window(), "备份全部数据",
                                              default, "备份文件 (*.zip)")
        if not path:
            return
        try:
            with _zf.ZipFile(path, "w", _zf.ZIP_DEFLATED) as z:
                for root, _dirs, files in _os.walk(src):
                    for fn in files:
                        fp = _os.path.join(root, fn)
                        arc = _os.path.relpath(fp, src)
                        try:
                            z.write(fp, arc)
                        except OSError:
                            pass   # 个别被占用的日志文件跳过
        except Exception as e:
            self.toast(f"备份失败：{e}", "error")
            return
        self.toast(f"已备份：{_os.path.basename(path)}", "success")

    def _restore_all(self):
        """从备份 zip 恢复数据目录（覆盖现有同名文件）"""
        import os as _os
        import zipfile as _zf
        from PySide6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(self.window(), "从备份恢复",
                                              _os.path.expanduser("~"),
                                              "备份文件 (*.zip)")
        if not path:
            return
        r = QMessageBox.question(
            self.window(), "确认恢复",
            "将从备份恢复全部数据，并覆盖现有的设置、历史、错题本等。\n"
            "恢复后建议重启软件。确定继续？")
        if r != QMessageBox.StandardButton.Yes:
            return
        dst = data_dir()
        try:
            with _zf.ZipFile(path) as z:
                names = z.namelist()
                bad = [n for n in names if n.startswith(("/", "\\")) or ".." in _os.path.normpath(n).split(_os.sep)]
                if bad:
                    raise ValueError("备份文件包含异常路径")
                _os.makedirs(dst, exist_ok=True)
                for n in names:
                    if n.endswith("/"):
                        continue
                    z.extract(n, dst)
        except Exception as e:
            self.toast(f"恢复失败：{e}", "error")
            return
        self.toast("恢复完成，重启软件后全部生效", "success")
