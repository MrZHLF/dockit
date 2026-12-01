# -*- coding: utf-8 -*-
"""接口调试（Apifox 风格）：Params/Headers 表格编辑、多类型 Body、Auth 认证、
cURL 导入导出、请求保存与持久化历史、响应美化与 Cookie 查看。全部本地发起。"""
import json
import os
import shlex
import time

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtWidgets import (QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QSpinBox, QStackedWidget,
                               QTabWidget, QVBoxLayout, QWidget)

from app.core import favorites  # noqa: F401
from app.core.config import Config
from app.core.converters import human_size
from app.ui.kveditor import KVEditor
from app.ui.widgets import (Card, FlowLayout, PageTemplate, copy_btn, ghost_btn,
                            note_card, primary_btn, flow_host, sample_btn)

SEP = "｜"
MONO = 'font-family:Consolas,monospace;font-size:12.5px;'
METHODS = ["GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "OPTIONS"]
BODY_TYPES = ["无", "JSON", "form-data（可含文件）", "x-www-form-urlencoded", "纯文本"]
AUTH_TYPES = ["无认证", "Bearer Token", "Basic Auth"]
HISTORY_KEY = "api/history"
SAVED_KEY = "api/saved"


# ================================================================ 请求构建（纯函数，可测）

def build_query_params(url: str, extra_pairs: list) -> str:
    """把 KV 参数合并进 URL 的 query（参数优先于 URL 中已有同名项）"""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
    if not extra_pairs:
        return url
    try:
        sp = urlsplit(url)
        existing = parse_qsl(sp.query, keep_blank_values=True)
        merged = dict(existing)
        for k, v in extra_pairs:
            merged[k] = v
        query = urlencode(merged)
        return urlunsplit((sp.scheme, sp.netloc, sp.path, query, sp.fragment))
    except Exception:
        return url


def build_curl(method: str, url: str, headers: dict, body: str = "",
               body_type: str = "无", files: list | None = None) -> str:
    parts = [f"curl -X {method} '{url}'"]
    for k, v in headers.items():
        parts.append(f"  -H '{k}: {v}'")
    if files:
        for k, fname in files:
            parts.append(f"  -F '{k}=@{fname}'")
    elif body:
        if body_type == "x-www-form-urlencoded":
            for pair in body.split("&"):
                parts.append(f"  --data-urlencode '{pair}'")
        else:
            parts.append(f"  --data-raw '{body}'")
    return " \\\n  ".join(parts)


def parse_curl(cmd: str) -> dict:
    """解析 cURL 命令 → {method, url, headers, body, body_type, verify}"""
    import re
    cmd = cmd.strip()
    cmd = re.sub(r"^curl\s+", "", cmd, flags=re.I)
    cmd = cmd.replace("\\\n", " ")
    try:
        tokens = shlex.split(cmd)
    except ValueError as e:
        raise ValueError(f"命令格式无法解析：{e}")
    method, url = "GET", ""
    headers: list = []
    data = None
    verify = True
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t == "-X" and i + 1 < len(tokens):
            method = tokens[i + 1].upper(); i += 2
        elif t in ("-H", "--header") and i + 1 < len(tokens):
            k, _, v = tokens[i + 1].partition(":")
            headers.append((k.strip(), v.strip())); i += 2
        elif t in ("-d", "--data", "--data-raw", "--data-ascii", "--data-urlencode") \
                and i + 1 < len(tokens):
            data = tokens[i + 1]
            if t == "--data-urlencode":
                data = data.replace("%3D", "=")
            if method == "GET":
                method = "POST"
            i += 2
        elif t in ("-k", "--insecure"):
            verify = False; i += 1
        elif t in ("-L", "--location"):
            i += 1
        elif t in ("-u", "--user") and i + 1 < len(tokens):
            headers.append(("Authorization", "Basic " + __import__("base64")
                            .b64encode(tokens[i + 1].encode()).decode())); i += 2
        elif t.startswith("-") and i + 1 < len(tokens) and not tokens[i + 1].startswith("-"):
            i += 2   # 跳过其他未知选项及其参数
        elif t.startswith("-"):
            i += 1
        elif not url:
            url = t; i += 1
        else:
            i += 1
    if not url:
        raise ValueError("未找到请求 URL")
    body_type = "无"
    if data is not None:
        body_type = "纯文本"
        s = data.strip()
        if s.startswith("{") or s.startswith("["):
            try:
                json.loads(s)
                body_type = "JSON"
            except Exception:
                pass
        elif "=" in data:
            body_type = "x-www-form-urlencoded"
    return {"method": method, "url": url, "headers": headers,
            "body": data, "body_type": body_type, "verify": verify}


class HttpWorker(QThread):
    done = Signal(bool, str, str, str, str, str)  # ok, summary, body, headers, cookies, ctype

    def __init__(self, method, url, headers: dict, params: list,
                 data, files: list, timeout: float, verify: bool):
        super().__init__()
        self.method, self.url, self.headers = method, url, headers
        self.params, self.data, self.files = params, data, files
        self.timeout, self.verify = timeout, verify
        self._cancelled = False

    def cancel(self):
        self._cancelled = True

    def run(self):
        import requests
        t0 = time.time()
        try:
            resp = requests.request(
                self.method, self.url, headers=self.headers or None,
                params=self.params or None,
                data=self.data if isinstance(self.data, dict) and self.data else
                     (self.data.encode("utf-8") if self.data else None),
                files=self.files or None,
                timeout=self.timeout, verify=self.verify, allow_redirects=True)
            if self._cancelled:
                return
            ms = (time.time() - t0) * 1000
            summary = f"{resp.status_code} {resp.reason} · {ms:.0f} ms · {human_size(len(resp.content))}"
            hdrs = "\n".join(f"{k}: {v}" for k, v in resp.headers.items())
            cookies = "\n".join(f"{k}={v}" for k, v in resp.cookies.items())
            self.done.emit(True, summary, resp.text, hdrs, cookies,
                           resp.headers.get("Content-Type", ""))
        except Exception as e:
            if self._cancelled:
                return
            msg = str(e)
            if "SSLError" in msg:
                msg += "（可尝试勾选「忽略证书校验」）"
            elif "ConnectTimeout" in msg or "ReadTimeout" in msg:
                msg += "（可尝试增大超时时间）"
            self.done.emit(False, f"请求失败：{msg}", "", "", "")


# ================================================================ 页面

class ApiPage(PageTemplate):
    def __init__(self):
        super().__init__("接口调试", "Apifox 式请求调试：Params / Headers 表格、多类型 Body、Auth 认证、"
                                      "cURL 导入导出、历史与收藏请求——请求由你主动发起",
                         max_width=None)
        self._worker: HttpWorker | None = None
        self._history: list[dict] = []
        self._saved: list[dict] = []
        self._loading_state = False
        self._last_resp_text = ""

        # ---------------- 请求行 ----------------
        c0 = Card()
        l0 = c0.layout()
        row = QHBoxLayout()
        self.method = QComboBox()
        self.method.addItems(METHODS)
        self.method.setFixedWidth(96)
        self.method.setStyleSheet("QComboBox{font-weight:700;}")
        row.addWidget(self.method)
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://api.example.com/v1/users?page=1")
        self.url.setStyleSheet(MONO)
        self.url.setFixedHeight(36)
        row.addWidget(self.url, 1)
        row.addWidget(sample_btn(self._load_example))
        self.send_btn = primary_btn("发送", "play")
        self.send_btn.setFixedHeight(36)
        self.send_btn.clicked.connect(self._send)
        row.addWidget(self.send_btn)
        l0.addLayout(row)

        row2 = FlowLayout(hspace=6, vspace=6)   # 控件多，窄窗口自动换行
        self.save_btn = ghost_btn("保存请求", "save")
        self.save_btn.clicked.connect(self._save_request)
        row2.addWidget(self.save_btn)
        self.saved_combo = QComboBox()
        self.saved_combo.setPlaceholderText("已保存的请求")
        self.saved_combo.setMinimumWidth(170)
        self.saved_combo.setMaxVisibleItems(12)
        self.saved_combo.activated.connect(self._load_saved)
        row2.addWidget(self.saved_combo)
        del_saved = ghost_btn("删除", "remove")
        del_saved.setToolTip("删除当前选中的已保存请求")
        del_saved.clicked.connect(self._delete_saved)
        row2.addWidget(del_saved)
        row2.addWidget(QLabel(SEP))
        self.history_combo = QComboBox()
        self.history_combo.setPlaceholderText("历史请求（持久化保存最近 20 条）")
        self.history_combo.setMinimumWidth(190)
        self.history_combo.setMaxVisibleItems(12)
        self.history_combo.activated.connect(self._use_history)
        row2.addWidget(self.history_combo)
        row2.addWidget(QLabel(SEP))
        curl_import_btn = ghost_btn("cURL 导入", "download")
        curl_import_btn.clicked.connect(self._import_curl)
        row2.addWidget(curl_import_btn)
        row2.addWidget(copy_btn(self._build_curl, self.toast, "复制为 cURL"))
        row2.addWidget(QLabel("超时"))
        self.timeout = QSpinBox()
        self.timeout.setRange(1, 300)
        self.timeout.setValue(15)
        row2.addWidget(self.timeout)
        self.no_verify = ghost_btn("忽略SSL")
        self.no_verify.setCheckable(True)
        row2.addWidget(self.no_verify)
        l0.addWidget(flow_host(row2))
        self.body.addWidget(c0)

        # ---------------- 请求配置 Tabs ----------------
        c1 = Card()
        l1 = c1.layout()
        self.req_tabs = QTabWidget()
        l1.addWidget(self.req_tabs)
        self.req_tabs.addTab(self._tab_params(), "Params")
        self.req_tabs.addTab(self._tab_headers(), "Headers (3)")
        self.req_tabs.addTab(self._tab_body(), "Body")
        self.req_tabs.addTab(self._tab_auth(), "Auth")
        self.body.addWidget(c1)

        # ---------------- 响应区 ----------------
        c2 = Card()
        l2 = c2.layout()
        rowr = QHBoxLayout()
        t2 = QLabel("响应")
        t2.setObjectName("CardTitle")
        rowr.addWidget(t2)
        self.status_chip = QLabel("待发送")
        self.status_chip.setObjectName("Chip")
        self.status_chip.setProperty("tone", "pending")
        rowr.addWidget(self.status_chip)
        rowr.addStretch(1)
        save_resp_btn = ghost_btn("保存响应", "save")
        save_resp_btn.clicked.connect(self._save_response)
        rowr.addWidget(save_resp_btn)
        rowr.addWidget(copy_btn(lambda: self.resp_body.toPlainText(), self.toast, "复制响应体"))
        l2.addLayout(rowr)
        self.resp_tabs = QTabWidget()
        self.resp_body = QPlainTextEdit()
        self.resp_body.setReadOnly(True)
        self.resp_body.setStyleSheet(MONO)
        self.resp_tabs.addTab(self.resp_body, "美化")
        self.resp_raw = QPlainTextEdit()
        self.resp_raw.setReadOnly(True)
        self.resp_raw.setStyleSheet(MONO)
        self.resp_tabs.addTab(self.resp_raw, "原始")
        self.resp_headers = QPlainTextEdit()
        self.resp_headers.setReadOnly(True)
        self.resp_headers.setStyleSheet(MONO)
        self.resp_tabs.addTab(self.resp_headers, "响应头")
        self.resp_cookies = QPlainTextEdit()
        self.resp_cookies.setReadOnly(True)
        self.resp_cookies.setStyleSheet(MONO)
        self.resp_tabs.addTab(self.resp_cookies, "Cookie")
        l2.addWidget(self.resp_tabs, 1)
        self.body.addWidget(c2, 1)

        self._load_persisted()
        self.url.returnPressed.connect(self._send)

    # ---------------- Params / Headers ----------------
    def _tab_params(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 8, 4, 4)
        self.params_editor = KVEditor(key_hint="参数名", value_hint="参数值")
        lay.addWidget(self.params_editor)
        hint = QLabel("发送时自动拼接到 URL 的 query string（同名参数以此处为准）")
        hint.setObjectName("HintLabel")
        lay.addWidget(hint)
        return w

    def _tab_headers(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 8, 4, 4)
        presets_row = QHBoxLayout()
        presets_row.addWidget(QLabel("快捷添加："))
        presets_row.setSpacing(6)
        for name, k, v in (("JSON", "Content-Type", "application/json"),
                           ("XML", "Content-Type", "application/xml"),
                           ("UA", "User-Agent", "DocKit/1.7"),
                           ("Bearer", "Authorization", "Bearer <token>"),
                           ("Basic", "Authorization", "Basic <base64>"),
                           ("Cookie", "Cookie", "key=value")):
            b = ghost_btn(name)
            b.clicked.connect(lambda _=False, kk=k, vv=v: self.headers_editor.add_preset(kk, vv))
            presets_row.addWidget(b)
        presets_row.addStretch(1)
        lay.addLayout(presets_row)
        self.headers_editor = KVEditor(key_hint="Header 名", value_hint="Header 值")
        self.headers_editor.add_preset("Content-Type", "application/json")
        lay.addWidget(self.headers_editor, 1)
        return w

    # ---------------- Body ----------------
    def _tab_body(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 8, 4, 4)
        row = QHBoxLayout()
        row.addWidget(QLabel("类型"))
        self.body_type = QComboBox()
        self.body_type.addItems(BODY_TYPES)
        self.body_type.currentIndexChanged.connect(self._sync_body)
        row.addWidget(self.body_type)
        fmt_json = ghost_btn("格式化 JSON")
        fmt_json.clicked.connect(self._fmt_json_body)
        row.addWidget(fmt_json)
        row.addStretch(1)
        row.addWidget(copy_btn(lambda: self.body_edit.toPlainText(), self.toast, "复制请求体"))
        lay.addLayout(row)

        from PySide6.QtWidgets import QStackedWidget
        self.body_stack = QStackedWidget()
        # 页0：无
        self.body_stack.addWidget(QLabel("该类型不发送请求体"))
        # 页1：JSON/文本 共用编辑器
        self.body_edit = QPlainTextEdit()
        self.body_edit.setPlaceholderText('{"name": "张三", "page": 1}')
        self.body_edit.setStyleSheet(MONO)
        self.body_stack.addWidget(self.body_edit)
        # 页2：form-data（文本字段 + 文件字段）
        fd = QWidget()
        fl = QVBoxLayout(fd)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(6)
        ft = QLabel("文本字段")
        ft.setObjectName("CardTitle")
        fl.addWidget(ft)
        self.fd_text = KVEditor(key_hint="字段名", value_hint="字段值")
        fl.addWidget(self.fd_text)
        ft2 = QLabel("文件字段")
        ft2.setObjectName("CardTitle")
        fl.addWidget(ft2)
        self.fd_files = KVEditor(key_hint="字段名", value_hint="文件路径", file_mode=True)
        fl.addWidget(self.fd_files)
        self.body_stack.addWidget(fd)
        # 页3：urlencoded
        ue = QWidget()
        ul = QVBoxLayout(ue)
        ul.setContentsMargins(0, 0, 0, 0)
        self.ue_editor = KVEditor(key_hint="字段名", value_hint="字段值")
        ul.addWidget(self.ue_editor)
        self.body_stack.addWidget(ue)
        self.body_stack.setCurrentIndex(1)
        lay.addWidget(self.body_stack, 1)
        return w

    def _sync_body(self, i: int):
        self.body_stack.setCurrentIndex(0 if i == 0 else 1)

    def _fmt_json_body(self):
        text = self.body_edit.toPlainText().strip()
        try:
            self.body_edit.setPlainText(json.dumps(json.loads(text), ensure_ascii=False, indent=2))
            self.toast("JSON 已格式化", "success")
        except Exception as e:
            self.toast(f"JSON 解析失败：{e}", "error")

    # ---------------- Auth ----------------
    def _tab_auth(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 8, 4, 4)
        row = QHBoxLayout()
        row.addWidget(QLabel("认证类型"))
        self.auth_type = QComboBox()
        self.auth_type.addItems(AUTH_TYPES)
        row.addWidget(self.auth_type, 1)
        lay.addLayout(row)
        self.bearer_row = QWidget()
        self.bearer_lay = QHBoxLayout(self.bearer_row)
        self.bearer_lay.setContentsMargins(0, 0, 0, 0)
        self.bearer_lay.addWidget(QLabel("Token"))
        self.bearer_edit = QLineEdit()
        self.bearer_edit.setPlaceholderText("粘贴 Bearer Token")
        self.bearer_edit.setStyleSheet(MONO)
        self.bearer_lay.addWidget(self.bearer_edit, 1)
        lay.addWidget(self.bearer_row)
        self.basic_row = QWidget()
        self.basic_lay = QHBoxLayout(self.basic_row)
        self.basic_lay.setContentsMargins(0, 0, 0, 0)
        self.basic_lay.addWidget(QLabel("用户名"))
        self.basic_user = QLineEdit()
        self.basic_user.setStyleSheet(MONO)
        self.basic_lay.addWidget(self.basic_user, 1)
        self.basic_lay.addWidget(QLabel("密码"))
        self.basic_pass = QLineEdit()
        self.basic_pass.setEchoMode(QLineEdit.Password)
        self.basic_pass.setStyleSheet(MONO)
        self.basic_lay.addWidget(self.basic_pass, 2)
        lay.addWidget(self.basic_row)
        self.auth_type.currentIndexChanged.connect(self._sync_auth)
        self._sync_auth(0)
        note_card(lay, ["认证信息仅在本次请求中使用，不会被保存或上传。"])
        return w

    def _sync_auth(self, i: int):
        self.bearer_row.setVisible(i == 1)
        self.basic_row.setVisible(i == 2)

    def _auth_headers(self) -> dict:
        i = self.auth_type.currentIndex()
        if i == 1 and self.bearer_edit.text().strip():
            return {"Authorization": f"Bearer {self.bearer_edit.text().strip()}"}
        if i == 2 and self.basic_user.text() and self.basic_pass.text() is not None:
            import base64
            raw = f"{self.basic_user.text()}:{self.basic_pass.text()}"
            return {"Authorization": "Basic " + base64.b64encode(raw.encode()).decode()}
        return {}

    # ---------------- 历史 / 已保存 ----------------
    def _load_persisted(self):
        try:
            self._history = json.loads(Config.get(HISTORY_KEY, "[]"))
        except Exception:
            self._history = []
        try:
            self._saved = json.loads(Config.get(SAVED_KEY, "[]"))
        except Exception:
            self._saved = []
        self._refresh_saved_combo()

    def _refresh_saved_combo(self):
        self.saved_combo.clear()
        self.saved_combo.addItems([s["name"] for s in self._saved])

    def _snapshot(self) -> dict:
        return {"method": self.method.currentText(), "url": self.url.text().strip(),
                "headers": self.headers_editor.enabled_rows(),
                "params": self.params_editor.enabled_rows(),
                "body_type": self.body_type.currentIndex(),
                "body_text": self.body_edit.toPlainText(),
                "fd_text": self.fd_text.enabled_rows(),
                "fd_files": [(k, v) for k, v, is_file in self.fd_files.enabled_rows() if is_file],
                "auth_type": self.auth_type.currentIndex(),
                "bearer": self.bearer_edit.text(),
                "basic_user": self.basic_user.text(), "basic_pass": self.basic_pass.text()}

    def _apply_snapshot(self, snap: dict):
        self.method.setCurrentText(snap.get("method", "GET"))
        self.url.setText(snap.get("url", ""))
        self.headers_editor.set_rows(snap.get("headers", []))
        self.params_editor.set_rows(snap.get("params", []))
        self.body_type.setCurrentIndex(snap.get("body_type", 0))
        self.body_edit.setPlainText(snap.get("body_text", ""))
        self.fd_text.set_rows(snap.get("fd_text", []))
        self.fd_files.set_rows([(k, v, True) for k, v in snap.get("fd_files", [])])
        self.auth_type.setCurrentIndex(snap.get("auth_type", 0))
        self.bearer_edit.setText(snap.get("bearer", ""))
        self.basic_user.setText(snap.get("basic_user", ""))
        self.basic_pass.setText(snap.get("basic_pass", ""))

    def _save_request(self):
        url = self.url.text().strip()
        if not url:
            self.toast("请先填写 URL", "warn")
            return
        name, ok = QInputDialog.getText(self.window(), "保存请求",
                                        "请求名称：", QLineEdit.Normal,
                                        f"{self.method.currentText()} {url}")
        if not ok or not name.strip():
            return
        snap = self._snapshot()
        snap["name"] = name.strip()
        self._saved.insert(0, snap)
        self._saved = self._saved[:30]
        Config.set(SAVED_KEY, json.dumps(self._saved, ensure_ascii=False))
        self._refresh_saved_combo()
        self.toast(f"已保存请求「{name.strip()}」", "success")

    def _load_saved(self, idx: int):
        if 0 <= idx < len(self._saved):
            self._apply_snapshot(self._saved[idx])

    def _delete_saved(self):
        idx = self.saved_combo.currentIndex()
        if idx < 0 or idx >= len(self._saved):
            self.toast("请先在下拉框中选择要删除的请求", "warn")
            return
        del self._saved[idx]
        Config.set(SAVED_KEY, json.dumps(self._saved, ensure_ascii=False))
        self._refresh_saved_combo()
        self.toast("已删除", "info")

    def _use_history(self, idx: int):
        if 0 <= idx < len(self._history):
            snap = self._history[idx]
            self.method.setCurrentText(snap.get("method", "GET"))
            self.url.setText(snap.get("url", ""))
            self.headers_editor.set_rows(snap.get("headers", []))
            self.body_type.setCurrentIndex({"无": 0, "JSON": 1,
                                            "form-data（可含文件）": 2,
                                            "x-www-form-urlencoded": 3,
                                            "纯文本": 4}.get(snap.get("body_type", "无"), 0))
            self.body_edit.setPlainText(snap.get("body", ""))

    def _push_history(self, snap: dict):
        entry = {"method": snap["method"], "url": snap["url"],
                 "headers": snap["headers"], "body": snap.get("body", ""),
                 "body_type": ["无", "JSON", "form-data（可含文件）",
                               "x-www-form-urlencoded", "纯文本"][snap.get("body_type", 0)],
                 "time": time.strftime("%m-%d %H:%M")}
        if entry not in self._history:
            self._history.insert(0, entry)
            self._history = self._history[:20]
            Config.set(HISTORY_KEY, json.dumps(self._history, ensure_ascii=False))
            self.history_combo.clear()
            self.history_combo.addItems([f"[{h['method']}] {h['url']}" for h in self._history])

    # ---------------- 发送 ----------------
    def _effective_headers(self) -> dict:
        headers = {k: v for k, v, _is_file in self.headers_editor.enabled_rows()}
        headers.update(self._auth_headers())
        return headers

    def _effective_url(self) -> str:
        url = self.url.text().strip()
        if not url:
            return url
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        pairs = [(k, v) for k, v, is_file in self.params_editor.enabled_rows() if not is_file]
        return build_query_params(url, pairs)

    def _build_request(self) -> dict:
        """纯函数式组装（便于测试）：返回 method/url/headers/data/files/body_type"""
        url = self._effective_url()
        headers = self._effective_headers()
        params = [(k, v) for k, v, is_file in self.params_editor.enabled_rows() if not is_file]
        data, files = None, []
        bt = self.body_type.currentIndex()
        if bt == 1:   # JSON
            data = self.body_edit.toPlainText()
            if "Content-Type" not in headers and "content-type" not in {k.lower() for k in headers}:
                headers["Content-Type"] = "application/json"
        elif bt == 2:  # form-data
            for k, v in self.fd_text.enabled_rows():
                data = data or {}
                data[k] = v
            for k, v, is_file in self.fd_files.enabled_rows():
                if is_file and os.path.exists(v):
                    files.append((k, (os.path.basename(v), open(v, "rb"))))
        elif bt == 3:  # urlencoded
            data = {k: v for k, v, is_file in self.ue_editor.enabled_rows()}
        elif bt == 4:  # 纯文本
            data = self.body_edit.toPlainText()
            if "Content-Type" not in headers and "content-type" not in {k.lower() for k in headers}:
                headers["Content-Type"] = "text/plain"
        return {"method": self.method.currentText(), "url": url, "headers": headers,
                "params": params, "data": data, "files": files,
                "body": self.body_edit.toPlainText() if bt in (1, 4) else "",
                "body_type": BODY_TYPES[bt]}

    def _load_example(self):
        """接口调试示例：公共只读 API（不自动发送，点「发送」才请求）"""
        self.method.setCurrentText("GET")
        self.url.setText("https://api.github.com/zen")

    def _send(self):
        if self._worker and self._worker.isRunning():
            self.toast("已有请求在进行中", "warn")
            return
        snap = self._snapshot()
        if not snap["url"].strip():
            self.toast("请先填写请求 URL", "warn")
            return
        req = self._build_request()
        self._push_history(snap)
        self.send_btn.setEnabled(False)
        self.send_btn.setText("请求中…")
        self.status_chip.setText("发送中…")
        self._set_chip("working")
        self.resp_body.setPlainText("")
        self._worker = HttpWorker(req["method"], req["url"], req["headers"],
                                  req["params"], req["data"], req["files"],
                                  float(self.timeout.value()),
                                  not self.no_verify.isChecked())
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _set_chip(self, tone: str):
        self.status_chip.setProperty("tone", tone)
        self.status_chip.style().unpolish(self.status_chip)
        self.status_chip.style().polish(self.status_chip)

    def _on_done(self, ok: bool, summary: str, body: str, headers: str, cookies: str, ctype: str):
        self.send_btn.setEnabled(True)
        self.send_btn.setText("发送")
        self.status_chip.setText(summary)
        self._set_chip("ok" if ok else "fail")
        self.resp_headers.setPlainText(headers)
        self.resp_cookies.setPlainText(cookies or "（无 Cookie）")
        self._last_resp_text = body
        self.resp_raw.setPlainText(body)
        pretty = body
        if ok and body:
            if "json" in ctype.lower():
                try:
                    pretty = json.dumps(json.loads(body), ensure_ascii=False, indent=2)
                except Exception:
                    pass
            self.resp_body.setPlainText(pretty)
        elif ok:
            self.resp_body.setPlainText("(空响应)")
        else:
            self.resp_body.setPlainText(summary)

    # ---------------- cURL / 保存响应 ----------------
    def _build_curl(self) -> str:
        req = self._build_request()
        return build_curl(req["method"], req["url"], req["headers"],
                          req["body"], req["body_type"], req["files"])

    def _import_curl(self):
        from PySide6.QtWidgets import QInputDialog
        cmd, ok = QInputDialog.getMultiLineText(self.window(), "cURL 导入",
                                                "粘贴 cURL 命令（支持 -X / -H / --data-raw / -k）：")
        if not ok or not cmd.strip():
            return
        try:
            parsed = parse_curl(cmd)
        except ValueError as e:
            self.toast(str(e), "error")
            return
        self._apply_snapshot({"method": parsed["method"], "url": parsed["url"],
                              "headers": parsed["headers"],
                              "body_type": BODY_TYPES.index(parsed["body_type"]),
                              "body_text": parsed["body"] or ""})
        if not parsed["verify"]:
            self.no_verify.setChecked(True)
        self.toast("cURL 已导入并回填", "success")

    def _save_response(self):
        if not self._last_resp_text:
            self.toast("暂无响应可保存", "warn")
            return
        d = str(Config.get("output/last_dir", "") or os.path.expanduser("~/Documents"))
        path, _ = QFileDialog.getSaveFileName(self.window(), "保存响应",
                                              os.path.join(d, "响应.json"), "文本 (*.json *.txt)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write(self._last_resp_text)
        Config.set("output/last_dir", os.path.dirname(path))
        self.toast(f"已保存：{os.path.basename(path)}", "success")
