# -*- coding: utf-8 -*-
"""WebSocket 测试：连接 / 发送 / 接收日志（本地直连目标服务）"""
import queue
import time

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QVBoxLayout)

from app.ui.theme import ThemeManager
from app.ui.widgets import Card, PageTemplate, ghost_btn, primary_btn

MONO = 'font-family:Consolas,monospace;font-size:12.5px;'


class WsWorker(QThread):
    opened = Signal()
    message = Signal(str)        # 收到的文本
    closed = Signal(str)         # 关闭原因
    failed = Signal(str)

    def __init__(self, url: str, headers: dict | None = None):
        super().__init__()
        self.url = url
        self.headers = headers or {}
        self._send_q: queue.Queue = queue.Queue()
        self._stop = False
        self.ws = None

    def send(self, text: str):
        self._send_q.put(text)

    def stop(self):
        self._stop = True
        try:
            if self.ws:
                self.ws.close()
        except Exception:
            pass

    def run(self):
        import websocket
        try:
            self.ws = websocket.create_connection(self.url, timeout=5,
                                                  header=list(self.headers.items()))
        except Exception as e:
            self.failed.emit(f"连接失败：{e}")
            return
        self.opened.emit()
        self.ws.settimeout(0.2)
        try:
            while not self._stop:
                # 发送队列
                try:
                    while True:
                        text = self._send_q.get_nowait()
                        self.ws.send(text)
                        self.message.emit(f"__SEND__{text}")
                except queue.Empty:
                    pass
                # 接收
                try:
                    frame = self.ws.recv()
                    if frame is None:
                        break
                    if isinstance(frame, bytes):
                        frame = frame.decode("utf-8", errors="replace")
                    self.message.emit(f"__RECV__{frame}")
                except websocket.WebSocketTimeoutException:
                    continue
                except Exception as e:
                    if not self._stop:
                        self.closed.emit(f"连接断开：{e}")
                    return
            try:
                self.ws.close()
            except Exception:
                pass
            self.closed.emit("已主动断开")
        finally:
            try:
                self.ws.close()
            except Exception:
                pass


class WsPage(PageTemplate):
    def __init__(self):
        super().__init__("WebSocket 测试", "连接 ws:// 或 wss:// 服务，收发消息调试；请求由你主动发起",
                         max_width=1400)
        self.worker: WsWorker | None = None

        c1 = Card()
        l1 = c1.layout()
        row = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("ws://localhost:8080/chat  或  wss://echo.websocket.org")
        self.url.setStyleSheet(MONO)
        self.url.setFixedHeight(36)
        row.addWidget(self.url, 1)
        self.connect_btn = primary_btn("连接", "play")
        self.connect_btn.setFixedHeight(36)
        self.connect_btn.clicked.connect(self._toggle)
        row.addWidget(self.connect_btn)
        l1.addLayout(row)
        row2 = QHBoxLayout()
        row2.addWidget(QLabel("状态"))
        self.status = QLabel("未连接")
        self.status.setObjectName("Chip")
        self.status.setProperty("tone", "pending")
        row2.addWidget(self.status)
        row2.addStretch(1)
        row2.addWidget(QLabel("请求头（可选，每行 Key: Value）"))
        self.headers_edit = QLineEdit()
        self.headers_edit.setPlaceholderText("Authorization: Bearer xxx")
        self.headers_edit.setStyleSheet(MONO)
        row2.addWidget(self.headers_edit, 1)
        l1.addLayout(row2)
        self.body.addWidget(c1)

        c2 = Card()
        l2 = c2.layout()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setStyleSheet(MONO)
        self.log.setPlaceholderText("连接后，收发消息会记录在这里…")
        l2.addWidget(self.log, 1)
        srow = QHBoxLayout()
        self.send_edit = QLineEdit()
        self.send_edit.setPlaceholderText('输入要发送的消息，如 {"type":"ping"}，回车发送')
        self.send_edit.setStyleSheet(MONO)
        self.send_edit.setFixedHeight(34)
        self.send_edit.returnPressed.connect(self._send)
        srow.addWidget(self.send_edit, 1)
        self.send_btn = primary_btn("发送", "play")
        self.send_btn.setFixedHeight(34)
        self.send_btn.setEnabled(False)
        self.send_btn.clicked.connect(self._send)
        srow.addWidget(self.send_btn)
        clear = ghost_btn("清空日志", "clear")
        clear.clicked.connect(self.log.setPlainText)
        srow.addWidget(clear)
        l2.addLayout(srow)
        self.body.addWidget(c2, 1)

        self.url.returnPressed.connect(self._toggle)

    def _set_status(self, tone: str, text: str):
        self.status.setText(text)
        self.status.setProperty("tone", tone)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    def _log(self, text: str, color: str | None = None):
        ts = time.strftime("%H:%M:%S")
        if color:
            self.log.appendHtml(f'<span style="color:{ThemeManager.instance().pal["text_dim"]};">{ts}</span> '
                                f'<span style="color:{color};">{text}</span>')
        else:
            self.log.appendPlainText(f"{ts}  {text}")

    def _toggle(self):
        if self.worker and self.worker.isRunning():
            self.worker.stop()
            return
        url = self.url.text().strip()
        if not url:
            self.toast("请输入 WebSocket 地址", "warn")
            return
        if not url.startswith(("ws://", "wss://")):
            url = "ws://" + url
            self.url.setText(url)
        headers = {}
        for line in self.headers_edit.text().splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                headers[k.strip()] = v.strip()
        self.log.setPlainText("")
        self._set_status("working", "连接中…")
        self.connect_btn.setText("断开")
        self.worker = WsWorker(url, headers)
        self.worker.opened.connect(self._on_open)
        self.worker.message.connect(self._on_message)
        self.worker.closed.connect(self._on_closed)
        self.worker.failed.connect(self._on_failed)
        self.worker.start()

    def _on_open(self):
        self._set_status("ok", "已连接")
        self.send_btn.setEnabled(True)
        self.send_edit.setFocus()
        self._log("✓ 连接成功", "#16A34A")

    def _on_message(self, framed: str):
        if framed.startswith("__SEND__"):
            self._log("↑ 发送：" + framed[8:], "#2563EB")
        else:
            self._log("↓ 接收：" + framed[8:], "#16A34A")

    def _on_closed(self, reason: str):
        self._reset(reason)
        self._log("○ " + reason, "#D97706")

    def _on_failed(self, reason: str):
        self._reset(reason)
        self._log("✗ " + reason, "#E5484D")

    def _reset(self, note: str):
        self._set_status("pending", note[:24] or "未连接")
        self.connect_btn.setText("连接")
        self.send_btn.setEnabled(False)

    def _send(self):
        text = self.send_edit.text().strip()
        if not text:
            return
        if not (self.worker and self.worker.isRunning()):
            self.toast("请先连接", "warn")
            return
        self.worker.send(text)
        self.send_edit.clear()
