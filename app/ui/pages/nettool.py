# -*- coding: utf-8 -*-
"""网络工具：本机信息、Ping 测试、端口连通性检查"""
import re
import socket
import subprocess
import sys
import time
import uuid

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QSpinBox,
                               QVBoxLayout)

from app.ui.theme import ThemeManager
from app.ui.widgets import (Card, PageTemplate, copy_btn, primary_btn,
                            sample_btn)
from app.ui.worker import FnWorker

MONO = 'font-family:Consolas,monospace;font-size:12.5px;'


def local_info() -> list[tuple[str, str]]:
    host = socket.gethostname()
    out = [("计算机名", host)]
    try:
        infos = socket.getaddrinfo(host, None, socket.AF_INET)
        ips = sorted({i[4][0] for i in infos})
        for i, ip in enumerate(ips, 1):
            name = f"本机 IPv4（{i}）" if len(ips) > 1 else "本机 IPv4"
            out.append((name, ip))
    except Exception:
        pass
    mac = uuid.getnode()
    out.append(("MAC 地址", ":".join(f"{(mac >> i) & 0xFF:02X}" for i in (40, 32, 24, 16, 8, 0))))
    return out


class PingWorker(QThread):
    line = Signal(str)
    finished_ok = Signal(str)

    def __init__(self, host: str, count: int):
        super().__init__()
        self.host, self.count = host, count

    def run(self):
        try:
            if sys.platform == "win32":
                cmd = ["ping", "-n", str(self.count), self.host]
            else:
                cmd = ["ping", "-c", str(self.count), self.host]
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    stdin=subprocess.DEVNULL)
            raw = proc.stdout.read()
            try:
                text = raw.decode("gbk", errors="replace")
            except Exception:
                text = raw.decode("utf-8", errors="replace")
            for line in text.splitlines():
                if line.strip():
                    self.line.emit(line.rstrip())
            m = re.search(r"(平均|Average)\s*=?\s*(\d+)\s*ms", text)
            if m:
                tail = f"平均 {m.group(2)} ms"
            elif "100%" in text:
                tail = "全部丢包"
            else:
                tail = "完成"
            self.finished_ok.emit(tail)
        except FileNotFoundError:
            self.line.emit("系统未找到 ping 命令")
            self.finished_ok.emit("不可用")
        except Exception as e:
            self.line.emit(f"出错：{e}")
            self.finished_ok.emit("出错")


class NetPage(PageTemplate):
    def __init__(self):
        super().__init__("网络工具", "查看本机 IP、Ping 测试、端口连通性检查——由你主动发起，仅发送探测数据包", max_width=1400)

        c1 = Card()
        l1 = c1.layout()
        t = QLabel("本机信息")
        t.setObjectName("CardTitle")
        l1.addWidget(t)
        for name, value in local_info():
            row = QHBoxLayout()
            lab = QLabel(name)
            lab.setObjectName("CardDesc")
            lab.setMinimumWidth(110)
            val = QLineEdit(value)
            val.setReadOnly(True)
            row.addWidget(lab)
            row.addWidget(val, 1)
            row.addWidget(copy_btn(lambda v=val: v.text(), self.toast))
            l1.addLayout(row)
        self.body.addWidget(c1)

        c2 = Card()
        l2 = c2.layout()
        head2 = QHBoxLayout()
        t2 = QLabel("Ping 测试")
        t2.setObjectName("CardTitle")
        head2.addWidget(t2)
        head2.addStretch(1)
        head2.addWidget(sample_btn(self._load_example))
        l2.addLayout(head2)
        row = QHBoxLayout()
        self.ping_host = QLineEdit()
        self.ping_host.setPlaceholderText("主机名或 IP，如 www.baidu.com / 192.168.1.1")
        row.addWidget(self.ping_host, 1)
        row.addWidget(QLabel("次数"))
        self.ping_count = QSpinBox()
        self.ping_count.setRange(1, 20)
        self.ping_count.setValue(4)
        row.addWidget(self.ping_count)
        self.ping_btn = primary_btn("开始", "play")
        self.ping_btn.clicked.connect(self._ping)
        row.addWidget(self.ping_btn)
        l2.addLayout(row)
        self.ping_out = QPlainTextEdit()
        self.ping_out.setReadOnly(True)
        self.ping_out.setFixedHeight(150)
        self.ping_out.setStyleSheet(MONO)
        self.ping_out.setPlaceholderText("结果将显示在这里…")
        l2.addWidget(self.ping_out)
        self.body.addWidget(c2)

        c3 = Card()
        l3 = c3.layout()
        t3 = QLabel("端口连通性检查")
        t3.setObjectName("CardTitle")
        l3.addWidget(t3)
        row2 = QHBoxLayout()
        self.tp_host = QLineEdit()
        self.tp_host.setPlaceholderText("主机 / IP")
        row2.addWidget(self.tp_host, 2)
        row2.addWidget(QLabel("端口"))
        self.tp_port = QLineEdit()
        self.tp_port.setPlaceholderText("如 443 / 8080")
        self.tp_port.setFixedWidth(120)
        row2.addWidget(self.tp_port)
        self.tp_btn = primary_btn("检测", "check")
        self.tp_btn.clicked.connect(self._tcp_check)
        row2.addWidget(self.tp_btn)
        self.tp_result = QLabel("")
        self.tp_result.setObjectName("HintLabel")
        row2.addWidget(self.tp_result, 1)
        l3.addLayout(row2)
        self.body.addWidget(c3)
        self.body.addStretch(1)

        self.ping_host.returnPressed.connect(self._ping)
        self._ping_worker: PingWorker | None = None
        self._tcp_worker: FnWorker | None = None

    def _load_example(self):
        """Ping 示例：填入公共 DNS 地址（不自动发起请求，点「开始」才测试）"""
        self.ping_host.setText("223.5.5.5")

    def _ping(self):
        host = self.ping_host.text().strip()
        if not host:
            self.toast("请输入主机名或 IP", "warn")
            return
        self.ping_btn.setEnabled(False)
        self.ping_out.setPlainText(f"正在 Ping {host} …")
        self._ping_worker = PingWorker(host, self.ping_count.value())
        self._ping_worker.line.connect(lambda s: self.ping_out.appendPlainText(s))
        self._ping_worker.finished_ok.connect(self._ping_done)
        self._ping_worker.start()

    def _ping_done(self, tail: str):
        self.ping_out.appendPlainText(f"—— {tail} ——")
        self.ping_btn.setEnabled(True)

    def _tcp_check(self):
        host = self.tp_host.text().strip()
        port_text = self.tp_port.text().strip()
        if not host or not port_text.isdigit():
            self.toast("请输入主机和端口号", "warn")
            return
        port = int(port_text)
        self.tp_btn.setEnabled(False)
        self.tp_result.setText("检测中…")
        self._tcp_worker = FnWorker(lambda: _tcp_probe(host, port))
        self._tcp_worker.done.connect(self._tcp_done)
        self._tcp_worker.start()

    def _tcp_done(self, result):
        self.tp_btn.setEnabled(True)
        if isinstance(result, Exception):
            result = (False, str(result))
        ok, detail = result
        if ok:
            self.tp_result.setStyleSheet(
                f"color:{ThemeManager.instance().pal['success']};font-weight:600;")
            self.tp_result.setText(f"✓ 端口开放（连接 {detail:.0f} ms）")
        else:
            self.tp_result.setStyleSheet(
                f"color:{ThemeManager.instance().pal['danger']};font-weight:600;")
            self.tp_result.setText(f"✗ 无法连接：{detail}")


def _tcp_probe(host: str, port: int) -> tuple[bool, object]:
    t0 = time.time()
    try:
        s = socket.create_connection((host, port), timeout=3)
        ms = (time.time() - t0) * 1000
        s.close()
        return True, ms
    except Exception as e:
        return False, str(e)
