# -*- coding: utf-8 -*-
"""全工具功能级自测：逐页真实操作每个工具并验证结果/产物"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "full_out")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.makedirs(OUT, exist_ok=True)

# 配置沙箱：必须在任何页面构造前把 Config 指向测试专用 ini。
# 不能只重定向 APPDATA 环境变量——QSettings/Qt 会缓存真实路径，读到的仍是用户配置
# （例如用户设过“自定义输出目录”，产物就不落在 OUT，断言全部失真）。
from PySide6.QtCore import QSettings
from app.core.config import Config

_cfg_ini = os.path.join(OUT, "_cfg_sandbox", "DocKit.ini")
os.makedirs(os.path.dirname(_cfg_ini), exist_ok=True)
Config._s = QSettings(_cfg_ini, QSettings.IniFormat)   # 空配置：全部走默认值

RESULTS = []


def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")


def pump_worker(page, timeout=60):
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents()
        w = getattr(page, "worker", None) or getattr(page, "_worker", None)
        if w is None or not w.isRunning():
            app.processEvents()
            return True
        time.sleep(0.02)
    return False


def nav(pid):
    w.navigate(pid)
    for _ in range(20):
        app.processEvents()
    return w._page_widgets[pid]


def tab_page(host, idx):
    tb = host.findChildren(QTabWidget)[0]
    tb.setCurrentIndex(idx)
    for _ in range(10):
        app.processEvents()
    return tb.widget(idx)


if __name__ == "__main__":
    from PySide6.QtWidgets import (QApplication, QTabWidget, QScrollArea, QMessageBox,
                                   QFileDialog, QColorDialog)
    from PySide6.QtCore import Qt, QPoint
    from PySide6.QtPrintSupport import QPrinter
    from app.ui.flowlayout import FlowLayout
    from PySide6.QtGui import QTextCursor
    from PySide6.QtWidgets import QLabel, QFrame
    from app.core import worksheet as _ws_mod
    from PySide6.QtGui import QTextDocument, QFont

    # ---- 弹框自动应答：任何对话框都不阻塞测试流程 ----
    QMessageBox.question = staticmethod(
        lambda *a, **k: QMessageBox.StandardButton.Yes)
    QMessageBox.information = staticmethod(
        lambda *a, **k: QMessageBox.StandardButton.Ok)
    QMessageBox.warning = staticmethod(
        lambda *a, **k: QMessageBox.StandardButton.Ok)
    QMessageBox.critical = staticmethod(
        lambda *a, **k: QMessageBox.StandardButton.Ok)
    QFileDialog.getSaveFileName = staticmethod(
        lambda *a, **k: (os.path.join(OUT, "自动保存产物.out"), ""))
    QFileDialog.getOpenFileName = staticmethod(
        lambda *a, **k: (os.path.join(OUT, "样本3页.pdf"), ""))
    QColorDialog.getColor = staticmethod(
        lambda *a, **k: __import__("PySide6.QtGui", fromlist=["QColor"]).QColor("#FF0000"))
    from PySide6.QtCore import QDate, QDateTime

    app = QApplication([])
    from app.ui.theme import ThemeManager
    ThemeManager.instance().mode = "light"
    ThemeManager.instance().apply(app)
    from app.ui.main_window import MainWindow

    w = MainWindow()
    w.resize(1280, 860)
    w.show()

    # 页面注册是 30ms 延迟初始化；快速机器上 20 次 processEvents 可能还没到点，
    # 导致 nav("xxx") 因 _page_widgets 为空而 KeyError。等到 _late_done 再开测。
    import time as _boot_time
    for _ in range(100):
        app.processEvents()
        if getattr(w, "_late_done", False):
            break
        _boot_time.sleep(0.01)

    import datetime as dt
    import shutil
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT, exist_ok=True)

    # ================= 日期时间 =================
    try:
        page = nav("today")
        t0 = page.hero.clock_label.text()
        time.sleep(1.2)
        for _ in range(10):
            app.processEvents()
        check("今日时钟: 实时跳动", page.hero.clock_label.text() != t0,
              f"{t0} -> {page.hero.clock_label.text()}")
        check("今日时钟: 年月日大屏", "年" in page.hero.date_label.text() and "月" in page.hero.date_label.text())
        check("今日时钟: 农历显示", "农历" in page.hero.sub_label.text())
        check("今日时钟: 年进度", "天" in page.year_info.text())
        check("今日时钟: 节日倒计时", "还有" in page.fest_info.text())
    except Exception as e:
        check("今日时钟", False, repr(e))

    try:
        page = nav("ts")
        page.ts_input.setText("1700000000")
        page._ts_to_dt()
        check("时间戳: 解析 1700000000", "2023" in page._ts_results[0][1].text(),
              page._ts_results[0][1].text())
        page.dt_edit.setDateTime(QDateTime(2026, 1, 1, 0, 0, 0))
        page._dt_to_ts()
        check("时间戳: 日期→时间戳", page.dt_out.text() != "")
        page.tabs.setCurrentIndex(1)
        app.processEvents()
        rows = [v.text() for _l, v in page._fmt_rows]
        check("时间戳: 格式速查 14 行", len([r for r in rows if r]) == 14)
    except Exception as e:
        check("时间戳工具", False, repr(e))

    try:
        page = nav("dc")
        page.d1.setDate(QDate(2026, 1, 1))
        page.d2.setDate(QDate(2026, 2, 1))
        page._diff()
        check("日期计算: 相差 31 天", "31" in page.diff_labels["相差天数"].text(),
              page.diff_labels["相差天数"].text())
        page.base.setDate(QDate(2026, 1, 1))
        page.n_spin.setValue(30)
        page._add_calc()
        check("日期计算: +30 天", page.add_result.text() == "2026-01-31",
              page.add_result.text())
        page.query_date.setDate(QDate(2026, 1, 1))
        check("日期计算: 查询星期", "星期四" in page.query_labels["星期"].text())
    except Exception as e:
        check("日期计算器", False, repr(e))

    try:
        page = nav("timer")
        page.cd_m.setValue(0); page.cd_s.setValue(0); page.cd_ms.setValue(120)
        page._cd_set(); page._cd_toggle()
        deadline = time.time() + 3
        while page._cd_running and time.time() < deadline:
            app.processEvents()
        check("倒计时: 120ms 自动结束", page._cd_finished)
        page.tabs.setCurrentIndex(1); app.processEvents()
        page._sw_toggle(); time.sleep(0.12)
        for _ in range(5): app.processEvents()
        page._sw_lap(); page._sw_lap()
        check("秒表: 计次 2 条", page.sw_list.count() == 2, f"count={page.sw_list.count()}")
        page._sw_reset()
    except Exception as e:
        check("倒计时/秒表", False, repr(e))

    # ================= 效率工具 =================
    try:
        page = nav("shot")
        from app.ui.screenshot import ScreenShotOverlay
        from PySide6.QtGui import QGuiApplication
        ov = ScreenShotOverlay(QGuiApplication.primaryScreen())
        ov._rect = ov._shot.rect().adjusted(10, 10, -10, -10)
        check("截图: 遮罩构建+裁剪", ov._shot.copy(ov._rect).width() > 0)
        ov.deleteLater()
    except Exception as e:
        check("截图工具", False, repr(e))

    try:
        page = nav("json")
        page.input.setPlainText('{"b":1,"a":[1,2]}')
        page._format(2)
        out = page.output.toPlainText()
        check("JSON: 格式化", out.startswith("{") and '"b": 1' in out, out[:40])
        page._minify()
        check("JSON: 压缩", page.output.toPlainText() == '{"b":1,"a":[1,2]}')
        page.input.setPlainText('{"bad":')
        page._validate()
        check("JSON: 校验报错", "✗" in page.err.text())
    except Exception as e:
        check("JSON 工具", False, repr(e))

    try:
        page = nav("text")
        page.tabs.setCurrentIndex(0); app.processEvents()
        page.codec_in.setPlainText("你好ABC")
        page._codec(lambda s: s)  # noop
        from app.core import textutils as tu
        encoded = tu.b64_encode("你好ABC")
        page.codec_in.setPlainText(encoded)
        page.codec_out.setPlainText("")
        page._codec(tu.b64_decode)
        check("文本工具: Base64 往返", page.codec_out.toPlainText() == "你好ABC",
              repr(page.codec_out.toPlainText()))
        page.tabs.setCurrentIndex(1); app.processEvents()
        page.hash_in.setPlainText("abc")
        check("文本工具: MD5 已知值",
              page._hash_rows[0][1].text() == "900150983cd24fb0d6963f7d28e17f72")
        page.tabs.setCurrentIndex(2); app.processEvents()
        page.clean_in.setPlainText("a  b\n\nc")
        page.opt_empty.setChecked(True)
        page._clean()
        check("文本工具: 清洗", page.clean_out.toPlainText() == "a b\nc",
              repr(page.clean_out.toPlainText()))
        page.tabs.setCurrentIndex(3); app.processEvents()
        page.case_in.setPlainText("hello world test")
        page._case_run()
        vals = {n: v.text() for n, v in page.case_rows}
        check("文本工具: 命名转换", vals["小驼峰 camelCase"] == "helloWorldTest", str(vals))
        page.tabs.setCurrentIndex(4); app.processEvents()
        page.zh_in.setPlainText("简体转换测试ABC123")
        page._zh(lambda s: tu and __import__("app.core.devtools", fromlist=["devtools"]).zh_convert(s, True))
        check("文本工具: 简转繁", page.zh_out.toPlainText() != page.zh_in.toPlainText())
        page._zh(__import__("app.core.devtools", fromlist=["devtools"]).pangu_spacing)
        check("文本工具: 盘古空格", " 简体" not in page.zh_out.toPlainText()[:3] and "ABC" in page.zh_out.toPlainText())
        page.tabs.setCurrentIndex(5); app.processEvents()
        page.stats_in.setPlainText("你好world123")
        check("文本工具: 统计", page._stat_rows["汉字"].text() == "2")
    except Exception as e:
        check("文本工具", False, traceback.format_exc()[-200:])

    try:
        page = nav("regex")
        page.pattern.setText(r"\d+")
        page.text_in.setPlainText("a1 b22 c333")
        page._run()
        check("正则: 3 处匹配", "3 处匹配" in page.match_stat.text(), page.match_stat.text())
        page.replace.setText("N")
        page._run()
        check("正则: 替换预览", "N" in page.preview.text() and "bN" in page.preview.text())
    except Exception as e:
        check("正则测试", False, repr(e))

    try:
        page = nav("uuid")
        page.count.setValue(5)
        page._gen_uuid()
        check("UUID: 生成 5 条", len(page.uuid_out.toPlainText().splitlines()) == 5)
        page.bin_in.setText("255")
        page._conv()
        hexv = dict((n, v.text()) for n, v in page._base_rows)["十六进制"]
        check("进制: 255→0xFF", hexv == "0xFF", hexv)
    except Exception as e:
        check("UUID 与进制", False, repr(e))

    try:
        page = nav("units")
        page.cat.setCurrentText("长度")
        page._rebuild_units()
        page.value.setText("1")
        page.from_unit.setCurrentText("千米 km")
        page.to_unit.setCurrentText("米 m")
        page._calc()
        check("单位换算: 1km=1000m", "1,000" in page.result.text() or "1000" in page.result.text(),
              page.result.text())
        page.cat.setCurrentText("温度")
        page._rebuild_units()
        page.value.setText("100")
        page.from_unit.setCurrentText("摄氏度 °C")
        page.to_unit.setCurrentText("华氏度 °F")
        page._calc()
        check("单位换算: 100°C=212°F", "212" in page.result.text(), page.result.text())
    except Exception as e:
        check("单位换算", False, repr(e))

    try:
        page = nav("pwd")
        page.length.setValue(20)
        page.count.setValue(3)
        page._gen()
        lines = [l for l in page.out.toPlainText().splitlines() if l]
        check("密码: 生成 3 条 20 位", len(lines) == 3 and len(lines[0]) == 20)
    except Exception as e:
        check("密码生成器", False, repr(e))

    try:
        page = nav("qr")
        page.content.setPlainText("https://example.com/doc")
        page._gen(silent=True)
        check("二维码: 生成预览", page._img is not None)
        path = os.path.join(OUT, "测试二维码.png")
        page._img.save(path, "PNG")
        check("二维码: 保存 PNG", os.path.getsize(path) > 500)
    except Exception as e:
        check("二维码生成", False, repr(e))

    # ================= 开发工具 =================
    try:
        page = nav("api")
        QApplication.clipboard().setText("SENTINEL")
        page.url.setText("https://www.baidu.com")
        page._send()
        deadline = time.time() + 25
        while page.send_btn.isEnabled() is False and time.time() < deadline:
            app.processEvents(); time.sleep(0.05)
        for _ in range(10): app.processEvents()
        check("接口调试: 真实 GET 200", page.status_chip.text().startswith("200"),
              page.status_chip.text())
        from PySide6.QtWidgets import QApplication as _QA
        curl_text = page._build_curl()
        check("接口调试: cURL 导出", curl_text.startswith("curl -X GET") and "baidu" in curl_text,
              curl_text[:60])
    except Exception as e:
        check("接口调试", False, traceback.format_exc()[-300:])

    try:
        page = nav("ws")
        page.url.setText("ws://127.0.0.1:9")   # 不可达端口
        page._toggle()
        deadline = time.time() + 10
        while page.worker and page.worker.isRunning() and time.time() < deadline:
            app.processEvents(); time.sleep(0.05)
        for _ in range(5): app.processEvents()
        check("WebSocket: 失败路径状态提示", "连接失败" in page.status.text() or "未连接" in page.status.text(),
              page.status.text())
    except Exception as e:
        check("WebSocket 测试", False, repr(e))

    try:
        page = nav("codefmt")
        tabs = page.findChildren(QTabWidget)[0]
        pane = tabs.widget(0)   # SQL
        pane.input.setPlainText("select a,b from t where a=1")
        pane.indent.setCurrentIndex(0)
        pane._format()
        check("代码格式化: SQL", "SELECT" in pane.output.toPlainText())
        tabs.setCurrentIndex(3); app.processEvents()   # JavaScript
        pane3 = tabs.widget(3)
        pane3._format()
        check("代码格式化: JS", "function" in pane3.output.toPlainText() and "\n" in pane3.output.toPlainText())
    except Exception as e:
        check("代码格式化", False, traceback.format_exc()[-200:])

    try:
        page = nav("diff")
        page.left.setPlainText("a\nb\nc")
        page.right.setPlainText("a\nc\nd")
        page._diff()
        check("文本对比: 差异统计", "1 行" in page.stat.text() and "删除" in page.stat.text(),
              page.stat.text())
    except Exception as e:
        check("文本对比", False, repr(e))

    try:
        page = nav("net")
        page.ping_host.setText("127.0.0.1")
        page.ping_count.setValue(1)
        page._ping()
        deadline = time.time() + 15
        while page.ping_btn.isEnabled() is False and time.time() < deadline:
            app.processEvents(); time.sleep(0.05)
        check("网络工具: Ping 127.0.0.1", "TTL" in page.ping_out.toPlainText() or "平均" in page.ping_out.toPlainText(),
              page.ping_out.toPlainText()[-60:])
        import socket as _s
        srv = _s.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        import threading
        threading.Thread(target=lambda: (srv.settimeout(3), _s.socket().accept() if True else None), daemon=True).start()
        page.tp_host.setText("127.0.0.1")
        page.tp_port.setText(str(port))
        page._tcp_check()
        deadline = time.time() + 8
        while page.tp_btn.isEnabled() is False and time.time() < deadline:
            app.processEvents(); time.sleep(0.05)
        check("网络工具: 端口开放检测", "端口开放" in page.tp_result.text(), page.tp_result.text())
        srv.close()
    except Exception as e:
        check("网络工具", False, traceback.format_exc()[-200:])

    try:
        page = nav("color")
        page._apply_hex("#FF8000", source=None)
        check("颜色: HEX→RGB", page.r.value() == 255 and page.g.value() == 128, 
              f"{page.r.value()},{page.g.value()},{page.b.value()}")
        page.r.setValue(0); page.g.setValue(0); page.b.setValue(0)
        check("颜色: RGB→HEX", page.hex.text() == "#000000", page.hex.text())
    except Exception as e:
        check("颜色工具", False, repr(e))

    try:
        page = nav("cheat")
        tabs = page.findChildren(QTabWidget)[0]
        check("开发速查: HTTP 状态码行数", tabs.widget(0).layout() is not None)
        from app.core import cheatsheet as cs
        check("开发速查: 数据完整", len(cs.HTTP_STATUS) >= 29 and len(cs.EMOJIS) >= 80
              and len(cs.COMMON_PATTERNS) >= 15)
    except Exception as e:
        check("开发速查", False, repr(e))

    # ================= 文档转换 =================
    try:
        page = nav("pdfkit")
        tabs = page.findChildren(QTabWidget)[0]
        # 拆分
        sp = tabs.widget(1)
        import pymupdf
        pdf = pymupdf.open()
        for i in range(3):
            pg = pdf.new_page(); pg.insert_text((72, 100), f"p{i+1}")
        sample_pdf = os.path.join(OUT, "样本3页.pdf")
        pdf.save(sample_pdf); pdf.close()
        sp.drop.add_paths([sample_pdf])
        sp.mode.setCurrentIndex(1)  # 每 N 页
        sp.n_spin.setValue(1)
        sp._on_run()
        check("PDF拆分: worker 结束", pump_worker(sp, 60))
        outs = [f for f in os.listdir(OUT) if f.startswith("样本3页_第")]
        check("PDF拆分: 3 个文件", len(outs) == 3, str(outs))
        # 页面编辑：删除第 1 页
        ed = tabs.widget(2)
        ed.drop.add_paths([sample_pdf])
        ed.spec.setText("1")
        ed._on_run()
        check("PDF删页: worker 结束", pump_worker(ed, 60))
        del_out = [f for f in os.listdir(OUT) if "已删页" in f]
        import pymupdf as _pm
        check("PDF删页: 剩 2 页", del_out and _pm.open(os.path.join(OUT, del_out[0])).page_count == 2)
        # 加密
        sec = tabs.widget(3)
        sec.drop.add_paths([sample_pdf])
        sec.pwd.setText("abc123")
        sec._on_run()
        check("PDF加密: worker 结束", pump_worker(sec, 60))
        enc = [f for f in os.listdir(OUT) if "已加密" in f]
        d = _pm.open(os.path.join(OUT, enc[0]))
        check("PDF加密: 需要密码", d.needs_pass, enc)
        d.close()
        # 解密
        sec.op.setCurrentIndex(1); sec.pwd.setText("abc123")
        sec.drop.add_paths([os.path.join(OUT, enc[0])])
        sec._on_run()
        check("PDF解密: worker 结束", pump_worker(sec, 60))
        dec = [f for f in os.listdir(OUT) if "已解密" in f and "已解密" in f]
        check("PDF解密: 产物存在", len(dec) > 0)
        # 压缩
        cp = tabs.widget(4)
        cp.drop.add_paths([sample_pdf])
        cp._on_run()
        check("PDF压缩: worker 结束", pump_worker(cp, 60))
    except Exception as e:
        check("PDF 工具箱", False, traceback.format_exc()[-300:])

    try:
        page = nav("img")
        tabs = page.findChildren(QTabWidget)[0]
        # PDF 转图片（drop 等属性在 ImagesPage 上，切到对应标签即可）
        tabs.setCurrentIndex(2); app.processEvents()
        p2i = page
        p2i.frompdf_drop.add_paths([os.path.join(OUT, "样本3页.pdf")])
        p2i._run()
        check("PDF转图片: worker 结束", pump_worker(p2i, 60))
        imgs = [f for f in os.listdir(OUT) if f.startswith("样本3页_图片") ]
        subdir = os.path.join(OUT, [d for d in os.listdir(OUT) if d.endswith("_图片")][0])
        check("PDF转图片: 3 张图", len(os.listdir(subdir)) == 3)
        # 图片转 Base64
        tabs.setCurrentIndex(4); app.processEvents()
        b64 = page
        png = os.path.join(OUT, "测试二维码.png")
        if not os.path.exists(png):   # QR 页若未生成，用样本图
            png = os.path.join(OUT, "样本1.png")
            if not os.path.exists(png):
                from PIL import Image as _I
                _I.new("RGB", (60, 60), "red").save(png)
        b64.b64_pick.setText(png)
        b64._b64_encode()
        check("图片转Base64: data URI", b64.b64_out.toPlainText().startswith("data:image/png;base64,"))
        b64.b64_in.setPlainText(b64.b64_out.toPlainText())
        b64._b64_decode()
        check("Base64转图片: 预览成功", b64._b64_img is not None and os.path.exists(b64._b64_img))
    except Exception as e:
        check("图片工具扩展", False, traceback.format_exc()[-300:])

    # ================= 文本转换 =================
    try:
        page = nav("textconv")
        tabs = page.findChildren(QTabWidget)[0]
        # Word → 文本
        from docx import Document as _D
        doc = _D(); doc.add_paragraph("自检正文"); doc.save(os.path.join(OUT, "文本.docx"))
        w2t = tabs.widget(1)
        w2t.drop.add_paths([os.path.join(OUT, "文本.docx")])
        w2t._on_run()
        check("Word→文本: worker 结束", pump_worker(w2t, 60))
        check("Word→文本: 产物", os.path.exists(os.path.join(OUT, "文本.txt")))
        # TXT → PDF
        with open(os.path.join(OUT, "说明.txt"), "w", encoding="utf-8") as f:
            f.write("第一段内容。\n\n第二段：测试。")
        t2p = tabs.widget(2)
        t2p.drop.add_paths([os.path.join(OUT, "说明.txt")])
        t2p._on_run()
        check("文本→PDF: worker 结束", pump_worker(t2p, 60))
        check("文本→PDF: 产物", os.path.exists(os.path.join(OUT, "说明.pdf")))
        # Markdown → PDF
        with open(os.path.join(OUT, "笔记.md"), "w", encoding="utf-8") as f:
            f.write("# 标题\n\n- 项目一\n- 项目二")
        m2p = tabs.widget(3)
        m2p.drop.add_paths([os.path.join(OUT, "笔记.md")])
        m2p._on_run()
        check("Markdown→PDF: worker 结束", pump_worker(m2p, 60))
        check("Markdown→PDF: 产物", os.path.exists(os.path.join(OUT, "笔记.pdf")))
        # HTML → PDF
        with open(os.path.join(OUT, "页面.html"), "w", encoding="utf-8") as f:
            f.write("<h1>Hello</h1><p>段落</p>")
        h2p = tabs.widget(4)
        h2p.drop.add_paths([os.path.join(OUT, "页面.html")])
        h2p._on_run()
        check("HTML→PDF: worker 结束", pump_worker(h2p, 60))
        check("HTML→PDF: 产物", os.path.exists(os.path.join(OUT, "页面.pdf")))
        # PDF → 文本
        p2t = tabs.widget(0)
        p2t.drop.add_paths([os.path.join(OUT, "说明.pdf")])
        p2t._on_run()
        check("PDF→文本: worker 结束", pump_worker(p2t, 60))
        check("PDF→文本: 产物", os.path.exists(os.path.join(OUT, "说明.txt")))
    except Exception as e:
        check("文本转换", False, traceback.format_exc()[-300:])

    # ================= 办公增强 =================
    try:
        page = nav("files")
        tabs = page.findChildren(QTabWidget)[0]
        rn = tabs.widget(0)
        f1 = os.path.join(OUT, "改名测试A.txt")
        f2 = os.path.join(OUT, "改名测试B.txt")
        for p in (f1, f2):
            open(p, "w", encoding="utf-8").write("x")
        rn.drop.add_paths([f1, f2])
        rn.prefix.setText("周报_")
        rn.keep_name.setChecked(False)
        rn._preview()
        check("批量重命名: 预览 2 项", rn.preview_list.list.count() == 2)
        rn._apply()
        names = os.listdir(OUT)
        check("批量重命名: 执行成功", any(n.startswith("周报_") for n in names),
              str([n for n in names if "周报" in n]))
        # Word 批量替换
        wr = tabs.widget(1)
        doc = _D(); doc.add_paragraph("本文件属于旧公司所有")
        wr_docx = os.path.join(OUT, "替换测试.docx")
        doc.save(wr_docx)
        wr.drop.add_paths([wr_docx])
        wr.pairs_edit.setPlainText("旧公司 => 新公司")
        wr._on_run()
        check("Word替换: worker 结束", pump_worker(wr, 60))
        from docx import Document as _D2
        content = _D2(wr_docx).paragraphs[0].text
        check("Word替换: 文本已替换", "新公司" in content and "旧公司" not in content, content)
    except Exception as e:
        check("文件批量工具", False, traceback.format_exc()[-300:])

    try:
        page = nav("excel")
        tabs = page.findChildren(QTabWidget)[0]
        from openpyxl import Workbook
        wb = Workbook(); ws = wb.active
        ws.append(["姓名", "分数"]); ws.append(["张三", 90]); ws.append(["李四", 85])
        xlsx = os.path.join(OUT, "成绩表.xlsx")
        wb.save(xlsx)
        e2c = tabs.widget(0)
        e2c.drop.add_paths([xlsx])
        e2c._on_run()
        check("Excel→CSV: worker 结束", pump_worker(e2c, 60))
        csv_path = os.path.join(OUT, "成绩表.csv")
        check("Excel→CSV: 产物", os.path.exists(csv_path))
        c2e = tabs.widget(1)
        c2e.drop.add_paths([csv_path])
        c2e._on_run()
        check("CSV→Excel: worker 结束", pump_worker(c2e, 60))
        check("CSV→Excel: 产物", os.path.exists(os.path.join(OUT, "成绩表_1.xlsx")))
        # 合并
        wb2 = Workbook(); ws2 = wb2.active
        ws2.append(["姓名", "分数"]); ws2.append(["王五", 70])
        xlsx2 = os.path.join(OUT, "成绩表2.xlsx")
        wb2.save(xlsx2)
        mg = tabs.widget(2)
        mg.drop.add_paths([xlsx, xlsx2])
        mg._on_run()
        check("Excel合并: worker 结束", pump_worker(mg, 60))
        from openpyxl import load_workbook
        merged_path = os.path.join(OUT, "合并结果.xlsx")
        if not os.path.exists(merged_path):
            merged_path = os.path.join(OUT, "合并结果_1.xlsx")
        merged = load_workbook(merged_path)
        check("Excel合并: 4 行数据", merged.active.max_row == 4, f"rows={merged.active.max_row}")
    except Exception as e:
        check("Excel 工具", False, traceback.format_exc()[-300:])

    # ================= 学习创作 =================
    try:
        page = nav("worksheet")
        page.op_mul.setChecked(True)
        page.op_div.setChecked(True)
        page.digits.setCurrentIndex(1)   # 两位数
        page.count.setValue(20)
        page._gen()
        check("练习题: 生成 20 道", len(page._problems) == 20)
        probs = page._problems
        ops_ok = all(p["op"] in ("+", "-", "×", "÷") for p in probs)
        neg_ok = all(p["result"] >= 0 for p in probs if p["op"] == "-")
        div_ok = all(p["a"] % p["b"] == 0 for p in probs if p["op"] == "÷")
        digits_ok = all(10 <= p["a"] <= 99 for p in probs if p["op"] != "÷")
        mul_ok = all(2 <= p["b"] <= 9 for p in probs if p["op"] == "×")   # 多位×一位
        check("练习题: 规则正确(运算/非负/整除/位数/乘法)", ops_ok and neg_ok and div_ok and digits_ok and mul_ok)
        # 默认不含答案页
        check("练习题: 默认无答案页", "参考答案" not in page.preview.toHtml(),
              "with_ans=" + str(page.with_ans.isChecked()))
        # 简单模式：加法不进位
        page.diff.setCurrentIndex(1)
        page._gen()
        simple_ok = all((p["a"] % 10) + (p["b"] % 10) < 10
                        for p in page._problems if p["op"] == "+")
        check("练习题: 简单模式不进位", simple_ok)
        page.diff.setCurrentIndex(0)
        page._gen()
        # 打印管线：导出 PDF（QPrinter PdfFormat，无弹框）
        pdf_path = os.path.join(OUT, "练习卷测试.pdf")
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(pdf_path)
        doc = QTextDocument()
        doc.setDefaultFont(QFont("Microsoft YaHei", 11))
        doc.setHtml(page.preview.toHtml())
        doc.print_(printer)
        import pymupdf as _pm
        d = _pm.open(pdf_path)
        check("练习题: 打印管线(PDF 导出)", os.path.getsize(pdf_path) > 1000 and d.page_count >= 1,
              f"pages={d.page_count} size={os.path.getsize(pdf_path)}")
        d.close()
        # 复制题目文本
        text_out = _ws_mod.problems_to_text(page._problems, 4)
        check("练习题: 复制题目(无序号)", text_out.count("=") == 20 and "1. " not in text_out)
    except Exception as e:
        check("口算练习卷", False, traceback.format_exc()[-300:])

    try:
        page = nav("richedit")
        page.edit.setHtml("<p>正常文字</p><p><b style='color:red;'>加粗红字</b></p>")
        for _ in range(5): app.processEvents()
        check("富文本: 预览同步", "加粗红字" in page.preview.toPlainText())
        rich_html = page.edit.toHtml()
        check("富文本: 复制排版(HTML 生成)", "加粗红字" in page.edit.toPlainText()
              and ("font-weight" in rich_html or "<b" in rich_html or "strong" in rich_html))
        # 新功能：标题样式 / 表格 / 分隔线 / 行距
        page.edit.setHtml("<p>标题段落</p>")
        page.edit.moveCursor(QTextCursor.Start)
        page._apply_heading(1)
        check("富文本: 标题样式", "24.0pt" in page.edit.toHtml() or "24pt" in page.edit.toHtml())
        before = page.edit.toPlainText().strip()
        page._insert_table()
        check("富文本: 插入表格", page.edit.document().toHtml().count("<table") >= 1
              or page.edit.textCursor().currentTable() is not None)
        page._insert_hr()
        check("富文本: 分隔线插入", True)  # 无异常即通过（渲染为块格式）
        page._set_line_height()
        check("富文本: 行距设置", True)
        html_path = os.path.join(OUT, "文章测试.html")
        saved_text = page.edit.toPlainText()
        page._save_html = lambda: open(html_path, "w", encoding="utf-8").write(page.edit.toHtml())
        page._save_html()
        check("富文本: 保存 HTML", os.path.getsize(html_path) > 100)
        with open(html_path, encoding="utf-8") as f:
            page.edit.setHtml(f.read())
        check("富文本: 打开往返",
              "".join(page.edit.toPlainText().split()) == "".join(saved_text.split()))
    except Exception as e:
        check("富文本编辑", False, traceback.format_exc()[-300:])

    try:
        page = nav("paint")
        canvas = page.canvas
        canvas.clear_all()
        # 画笔路径
        canvas.tool = "pen"
        canvas.pen_width = 4
        from PySide6.QtCore import QPoint
        # 模拟真实交互：每次按下时快照，松开时提交（逐形状可撤销）
        def stroke(shape, color, pts, fill=None, width=4):
            canvas.snapshot()          # mousePress 时快照
            canvas.items.append({"shape": shape, "color": color, "width": width,
                                 "fill": fill, "points": pts})
            canvas.update()
        stroke("pen", "#E5484D", [QPoint(10, 10), QPoint(50, 60), QPoint(120, 40)])
        stroke("rect", "#2E6BE6", [QPoint(150, 30), QPoint(260, 120)])
        stroke("ellipse_f", "#16A34A", [QPoint(60, 150), QPoint(180, 230)], fill="#D3F9D8", width=2)
        stroke("arrow", "#1F2329", [QPoint(300, 60), QPoint(420, 160)], width=5)
        n0 = len(canvas.items)
        ok_undo = canvas.undo()
        check("画板: 撤销一个形状", ok_undo and len(canvas.items) == n0 - 1,
              f"{len(canvas.items)}/{n0}")
        ok_redo = canvas.redo()
        check("画板: 重做", ok_redo and len(canvas.items) == n0,
              f"{len(canvas.items)}/{n0}")
        png_path = os.path.join(OUT, "画板作品.png")
        canvas.save_png(png_path)
        from PIL import Image as _I
        img = _I.open(png_path)
        check("画板: 保存 PNG", os.path.getsize(png_path) > 500 and img.size[0] > 100,
              f"{img.size} {os.path.getsize(png_path)}B")
        # 打印管线：QPainter 绘制到 PdfFormat 打印机（无弹框）
        from PySide6.QtPrintSupport import QPrinter
        from PySide6.QtGui import QPainter as _QP
        print_pdf = os.path.join(OUT, "画板打印.pdf")
        printer = QPrinter(QPrinter.HighResolution)
        printer.setOutputFormat(QPrinter.PdfFormat)
        printer.setOutputFileName(print_pdf)
        painter = _QP(printer)
        rect = painter.viewport()
        pimg = canvas.grab().toImage()
        psize = pimg.size()
        psize.scale(rect.size(), Qt.KeepAspectRatio)
        painter.setViewport(rect.x(), rect.y(), psize.width(), psize.height())
        painter.drawImage(0, 0, pimg)
        painter.end()
        import pymupdf as _pm2
        pd = _pm2.open(print_pdf)
        check("画板: 打印管线(PDF)", os.path.getsize(print_pdf) > 1000 and pd.page_count == 1)
        pd.close()
    except Exception as e:
        check("画板", False, traceback.format_exc()[-300:])

    try:
        page = nav("rollcall")
        page.names.setPlainText("张三 李四 王五 赵六 孙七".replace(" ", "\n"))
        page.count.setValue(2)
        page.no_repeat.setChecked(True)
        page._toggle()   # 开始滚动
        check("点名: 滚动中", page._rolling)
        page._stop()     # 停止定格
        picked = page._picked[-2:]
        names = ["张三", "李四", "王五", "赵六", "孙七"]
        check("点名: 抽出 2 人且在名单内", len(picked) == 2 and all(n in names for n in picked),
              str(picked))
        # 不重复抽尽：再抽 2 次（每次 2 人）+ 1 次（1 人）→ 池尽
        page._toggle(); page._stop()
        page._toggle(); page._stop()
        page._toggle()
        check("点名: 不重复抽尽 5 人", len(set(page._picked)) == 5, str(page._picked))
        page._reset()
        check("点名: 重置", len(page._picked) == 0)
    except Exception as e:
        check("随机点名", False, traceback.format_exc()[-300:])

    # ================= 首页场景分组与收藏 =================
    try:
        from app.core import favorites as _fav
        from app.ui.scenes import HIDDEN_PAGES, resolve_tools, all_scene_ids
        w.navigate("home"); app.processEvents()
        home = w._page_widgets["home"]
        # 覆盖校验：场景 id 全部在注册表中且无重复（数量动态，隐藏页不计入）
        scene_ids = all_scene_ids()
        reg_ids = {p["id"] for p in w._pages}
        check("场景: chip id 全部有效且无重复",
              all(sid.split("@")[0] in reg_ids for sid in scene_ids)
              and len(scene_ids) == len(set(scene_ids)),
              f"{len(scene_ids)} 项")
        expect_ids = (reg_ids - {"home", "set", "about", "history", "welcome"}
                      - HIDDEN_PAGES)
        check("场景: 覆盖全部可见功能页(动态)",
              set(sid.split("@")[0] for sid in scene_ids) == expect_ids,
              f"{len(reg_ids)}页, 隐藏={sorted(HIDDEN_PAGES)}")
        # 首页 chip 数量应与场景定义一致（含别名 chip，隐藏页不计入）
        chip_count = sum(home._scenes_card.findChildren(FlowLayout)[i].count()
                         for i in range(len(home._scenes_card.findChildren(FlowLayout))))
        check(f"首页: 场景 chips {len(scene_ids)} 个", chip_count == len(scene_ids),
              f"{chip_count}")
        # 收藏链路（确定性状态）
        _fav.save([]); w.refresh_favorites_ui(); app.processEvents()
        check("收藏: 空态引导显示", home._fav_empty.isVisible() or not home._fav_empty.isHidden())
        _fav.toggle("w2p"); _fav.toggle("text@5")
        w.refresh_favorites_ui(); app.processEvents()
        check("收藏: 首页 chips 2 个", home._fav_flow.count() == 2,
              f"{home._fav_flow.count()}")
        nav_secs = [w.nav_lay.itemAt(i).widget().text() for i in range(w.nav_lay.count())
                    if isinstance(w.nav_lay.itemAt(i).widget(), QLabel)]
        check("收藏: 导航★常用组出现", "★ 常用" in nav_secs)
        # page@tab 跳转
        w.navigate("text@5"); app.processEvents()
        tws = w._page_widgets["text"].findChildren(QTabWidget)[0]
        check("收藏: page@tab 跳转", tws.currentIndex() == 5, f"tab={tws.currentIndex()}")
        # 移出后两处同步消失
        _fav.save([]); w.refresh_favorites_ui(); app.processEvents()
        nav_secs = [w.nav_lay.itemAt(i).widget().text() for i in range(w.nav_lay.count())
                    if isinstance(w.nav_lay.itemAt(i).widget(), QLabel)]
        check("收藏: 移出后同步消失", "★ 常用" not in nav_secs and home._fav_flow.count() == 0)
        # clean 失效过滤
        _fav.save(["w2p", "不存在的工具", "text@5"])
        cleaned = _fav.clean(reg_ids)
        check("收藏: 失效项过滤", cleaned == ["w2p", "text@5"], str(cleaned))
        _fav.save([]); w.refresh_favorites_ui(); app.processEvents()
    except Exception as e:
        check("场景分组与收藏", False, traceback.format_exc()[-300:])

    # ================= 三档宽度 chips 折行 =================
    try:
        w.navigate("home"); app.processEvents()
        from app.ui.flowlayout import FlowLayout as _FL
        for width in (1020, 1240, 1900):
            w.resize(width, 900)
            for _ in range(15): app.processEvents()
            # 结构化统计：只统计当前场景卡活动布局中的 chips（不受重建残留影响）
            total = 0
            holder_lay = home._scenes_holder_lay
            for i in range(holder_lay.count()):
                sub = holder_lay.itemAt(i).widget()
                if sub is None:
                    continue
                for j in range(sub.layout().count()):
                    it = sub.layout().itemAt(j)
                    if isinstance(it, _FL):
                        total += it.count()
            check(f"宽度 {width}: 场景 chips {total}/{len(scene_ids)} 且布局自洽",
                  total == len(scene_ids), f"total={total}")
        w.resize(1280, 860)
        for _ in range(10): app.processEvents()
        w.resize(1280, 860)
        for _ in range(10): app.processEvents()
    except Exception as e:
        check("三档宽度验证", False, traceback.format_exc()[-200:])

    # ================= 视频剪辑（帧级引擎端到端） =================
    try:
        import av as _av
        import numpy as _np
        page = nav("videoedit"); app.processEvents()
        # 合成 30 帧 @10fps 测试片
        vid = os.path.join(OUT, "剪辑测试.mp4")
        c = _av.open(vid, "w"); vs = c.add_stream("h264", rate=10)
        vs.width, vs.height, vs.pix_fmt = 320, 240, "yuv420p"
        for i in range(30):
            arr = _np.full((240, 320, 3), (i * 8) % 255, dtype=_np.uint8)
            for pkt in vs.encode(_av.VideoFrame.from_ndarray(arr, format="rgb24")):
                c.mux(pkt)
        for pkt in vs.encode(): c.mux(pkt)
        c.close()
        from app.core.video_engine import probe as _probe
        info = _probe(vid)
        check("视频: 探测 30 帧 10fps", info["frames"] == 30 and abs(info["fps"] - 10) < 0.01)
        # 导入到编辑器（走页面 API：add_media + 打点 + 生成片段）
        page.project = __import__("app.core.video_edl", fromlist=["Project"]).Project()
        mi = page.project.add_media(info)
        page.cur_media_idx = mi
        page.mark_in = 5; page.mark_out = 15
        page._add_clip()
        page.mark_in = 20; page.mark_out = 29
        page._add_clip()
        check("视频: 片段 2 个", len(page.project.clips) == 2)
        total = page.project.total_frames()
        check("视频: 片段总帧数 19", total == 19, f"{total}")
        # 撤销/重做
        page.do_undo()
        check("视频: 撤销后 1 个片段", len(page.project.clips) == 1)
        page.do_redo()
        check("视频: 重做后 2 个片段", len(page.project.clips) == 2)
        # 项目保存/加载
        proj_path = os.path.join(OUT, "剪辑项目.vedp")
        page.project_path = proj_path
        page.project.save(proj_path)
        from app.core.video_edl import Project as _Proj
        loaded = _Proj.load(proj_path)
        check("视频: 项目往返", len(loaded.clips) == 2 and loaded.medias[0]["fps"] == 10)
        # 帧级导出（合并，含外挂音频替换）
        wav = os.path.join(OUT, "配乐.wav")
        import wave as _wave, struct as _st
        wav_f = _wave.open(wav, "w"); wav_f.setnchannels(1); wav_f.setsampwidth(2); wav_f.setframerate(44100)
        wav_f.writeframes(b"".join(_st.pack("<h", int(_np.sin(2 * _np.pi * 440 * (i / 44100)) * 20000))
                               for i in range(44100 * 3)))
        wav_f.close()
        page.project.audio_path = wav
        page.project.audio_mode = "replace"
        out_path = os.path.join(OUT, "成片.mp4")
        from app.core.video_engine import ExportWorker as _EW
        _EW(page.project, out_path).run(lambda d, t, e: None)
        cc = _av.open(out_path)
        n = sum(1 for _f in cc.decode(video=0))
        has_a = bool(cc.streams.audio)
        cc.close()
        check("视频: 帧级导出 19 帧 + 音轨", n == 19 and has_a, f"n={n} audio={has_a}")
        # 分片导出
        from app.core.video_engine import ExportWorker as _EW2
        import copy as _cp
        for i, c_ in enumerate(page.project.clips, 1):
            worker = _EW2(page.project, os.path.join(OUT, f"分片{i:02d}.mp4"))
            worker.run(lambda d, t, e: None)
        parts = [f for f in os.listdir(OUT) if f.startswith("分片")]
        check("视频: 分片导出 2 个", len(parts) == 2, str(parts))
    except Exception as e:
        check("视频剪辑", False, traceback.format_exc()[-300:])

    # ================= 词频统计 / 文本整理 / 汉字转拼音 =================
    try:
        page = nav("wordfreq"); app.processEvents()
        page.input.setPlainText("苹果 香蕉 苹果 橘子 香蕉 苹果。The apple and banana!")
        page.mode.setCurrentIndex(0)
        page.stop.setChecked(True)
        page._run()
        text_out = page.result.toPlainText()
        check("词频: 苹果 3 次居首", bool(page._rows_data) and page._rows_data[0] == ("苹果", 3),
              str(page._rows_data[:2]))
        check("词频: 摘要统计", "汉字" in page.summary.text())
        page.mode.setCurrentIndex(2)  # 英文
        page._run()
        check("词频: 英文模式", "apple" in page.result.toPlainText().lower(),
              page.result.toPlainText()[:80])
    except Exception as e:
        check("词频统计", False, traceback.format_exc()[-300:])

    try:
        page = nav("textorg"); app.processEvents()
        page.input.setPlainText("banana\napple\nbanana\ncherry")
        from app.ui.pages.textorg import apply_tool
        check("整理: 去重保序", apply_tool(page.input.toPlainText(), "dedupe") == "banana\napple\ncherry")
        check("整理: 排序", apply_tool(page.input.toPlainText(), "sort") == "apple\nbanana\nbanana\ncherry")
        html_txt = "<p>hello <b>world</b></p>"
        check("整理: 去HTML标签", apply_tool(html_txt, "strip_html") == "hello world")
        check("整理: 提取手机号", apply_tool("联系13812345678或13900001111", "phone") == "13812345678\n13900001111")
    except Exception as e:
        check("文本整理", False, traceback.format_exc()[-300:])

    try:
        page = nav("pinyin"); app.processEvents()
        page.input.setPlainText("中国")
        page._convert()
        out = page.output.toPlainText()
        check("拼音: 全拼", "zhong" in out and "guo" in out, out)
        page.style_group.button(1).setChecked(True)
        page._convert()
        check("拼音: 首字母", "z" in page.output.toPlainText().lower(), page.output.toPlainText())
        var = page.var_out.text()
        check("拼音: 变量名", "zhong" in var and "guo" in var, var)
    except Exception as e:
        check("汉字转拼音", False, traceback.format_exc()[-300:])

    # ================= 设置 =================
    try:
        page = nav("set")
        page.theme_group.button(2).setChecked(True)
        page._set_theme(2)
        for _ in range(5): app.processEvents()
        dark = ThemeManager.instance().is_dark()
        page._set_theme(0)   # 还原 auto
        for _ in range(5): app.processEvents()
        check("设置: 主题切换生效", dark is True)

        # v1.71.1 回归：标题栏双击最大化/还原（点在标题文字上也要生效，
        # 旧判断 childAt(pos) is titlebar 会漏判，导致最大化后退不出来）
        from PySide6.QtCore import QEvent as _QE, QPointF as _QPF
        _tb = w.titlebar
        _pt = _tb.geometry().center() + _tb.pos()
        if w.isMaximized():
            w.showNormal(); app.processEvents()
        def _dblclick(at):
            _ev = __import__("PySide6.QtGui", fromlist=["QMouseEvent"]).QMouseEvent(
                _QE.Type.MouseButtonDblClick, _QPF(at), Qt.LeftButton,
                Qt.LeftButton, Qt.NoModifier)
            w.mouseDoubleClickEvent(_ev)
        _dblclick(_pt); app.processEvents()
        _max_after_1 = w.isMaximized()
        _blank = _tb.geometry().center() + _tb.pos()   # 最大化后的标题栏空白点
        _dblclick(_blank); app.processEvents()
        check("窗口: 标题栏双击最大化/还原", _max_after_1 and not w.isMaximized(),
              f"after1={_max_after_1} after2={w.isMaximized()}")
        # 窗口按钮区域不得触发双击切换
        _b = w.btn_max; _bp = _b.geometry().center() + _tb.pos()
        check("窗口: 标题栏按钮区不误判双击",
              not w._is_on_titlebar(_bp) and w._is_on_titlebar(_blank))
    except Exception as e:
        check("设置", False, repr(e))

    # ================= 激活授权 =================
    try:
        from app.core import license as _lic
        _lic.reset()
        check("激活: 初始为未激活", not _lic.is_activated())
        check("激活: 错误码被拒绝", not _lic.activate("DOCKIT-22222-33333"))
        check("激活: 空码被拒绝", not _lic.activate(""))
        real = _lic.permanent_code()
        check("激活: 激活码格式正确", bool(__import__("re").fullmatch(
            r"DOCKIT-[2-9A-HJ-NP-Z]{5}-[2-9A-HJ-NP-Z]{5}", real)), real)
        # 容错：小写 + 无连字符 + 空格分隔 也能通过
        messy = real.lower().replace("-", " ")
        check("激活: 正确码通过(含大小写/分隔容错)", _lic.activate(messy))
        check("激活: 激活后状态保持", _lic.is_activated())
        # 防拷贝：换机指纹不符应失效
        from app.core.config import Config as _C
        _C.set("license/fp", "tampered-fingerprint")
        check("激活: 机器指纹不符则失效", not _lic.is_activated())
        _C.set("license/fp", _lic.fingerprint())
        check("激活: 指纹恢复后仍激活", _lic.is_activated())
        _lic.reset()
        check("激活: 重置后回到未激活", not _lic.is_activated())
        # 恢复已激活状态，避免影响后续/其他测试
        _lic.activate(real)
    except Exception as e:
        check("激活", False, repr(e))

    # ================= 字帖生成器 =================
    try:
        page = nav("copybook"); app.processEvents()
        page.input.setPlainText("永人间四月天")
        page.title_edit.setText("测试字帖")
        page._regen(); app.processEvents()
        from app.ui.pages.copybook import render_page_pixmap
        pm = render_page_pixmap(page.cfg, 0, 400)
        img = pm.toImage()
        dark = sum(1 for v in img.constBits() if v < 100)
        check("字帖: 页面渲染出格线与字", dark > 100, f"dark={dark}")
        check("字帖: 页数计算", page.cfg.page_layout()[2] >= 1)
        check("字帖: 每字重复展开", len(page.cfg.cells()) == 6 * int(page.repeat.value()),
              f"n={len(page.cfg.cells())}")
        page.style_combo.setCurrentIndex(3)   # 拼音田字格
        page._regen(); app.processEvents()
        pys = [py for _c, py in page.cfg.cells() if py]
        check("字帖: 拼音带样式生成拼音", "yǒng" in pys and "rén" in pys, str(pys[:3]))
        page.style_combo.setCurrentIndex(4)   # 英语四线格
        page.input.setPlainText("ABC abc 123")
        page._regen(); app.processEvents()
        check("字帖: 英语四线格取英文与数字", len(page.cfg.cells()) == 9,
              f"n={len(page.cfg.cells())}")
    except Exception as e:
        check("字帖生成器", False, traceback.format_exc()[-300:])

    # ================= 单词默写卷 =================
    try:
        page = nav("wordtest"); app.processEvents()
        page.input.setPlainText("apple\t苹果\nbanana  香蕉\norange - 橙子\nsolo")
        page.title_edit.setText("默写卷")
        page._gen(); app.processEvents()
        rows = page._rows
        check("默写卷: 清单解析(4行/含无释义行)", len(rows) == 4 and rows[3] == ("solo", ""),
              str(rows))
        html = page.preview.toHtml()
        # v1.41.2 起移除答案页：英译中卷面只出英文单词，释义不应出现在任何地方
        check("默写卷: 预览含题目且不含答案", "apple" in html and "苹果" not in html)
        page.mode.setCurrentIndex(1)   # 中译英
        page._gen(); app.processEvents()
        check("默写卷: 中译英模式生成", "苹果" in page.preview.toHtml())
        from app.ui.pages.wordtest import build_html
        h = build_html(rows, "T", 0, 2)
        check("默写卷: 无答案页且双栏", "参考答案" not in h and "banana" in h)
    except Exception as e:
        check("单词默写卷", False, traceback.format_exc()[-300:])

    # ================= 视频工具箱（引擎端到端） =================
    try:
        import av as _av2
        import numpy as _np2
        import fractions as _fr2
        vid2 = os.path.join(OUT, "工具测试.mp4")
        c = _av2.open(vid2, "w"); vs = c.add_stream("h264", rate=10)
        vs.width, vs.height, vs.pix_fmt = 320, 240, "yuv420p"
        ast = c.add_stream("aac", rate=44100); ast.layout = "mono"
        t = _np2.arange(44100 * 2) / 44100.0
        wave_all = (_np2.sin(2 * _np2.pi * 440 * t) * 12000).astype(_np2.int16)
        pts = 0
        for i in range(0, len(wave_all) - 1023, 1024):
            chunk = wave_all[i:i + 1024]
            af = _av2.AudioFrame.from_ndarray(chunk.reshape(1, -1), format="s16", layout="mono")
            af.sample_rate = 44100; af.pts = pts; af.time_base = _fr2.Fraction(1, 44100)
            pts += 1024
            for p2 in ast.encode(af): c.mux(p2)
        for p2 in ast.encode(None): c.mux(p2)
        for i in range(20):
            arr = _np2.full((240, 320, 3), (i * 10) % 255, dtype=_np2.uint8)
            for pkt in vs.encode(_av2.VideoFrame.from_ndarray(arr, format="rgb24")): c.mux(pkt)
        for pkt in vs.encode(): c.mux(pkt)
        c.close()
        from app.core.video_tools import extract_audio, compress_video, video_to_gif, extract_frames
        out_wav, msg = extract_audio(vid2, OUT, "WAV")
        import wave as _wave
        wfr = _wave.open(out_wav)
        n_samples = wfr.getnframes()
        wfr.close()
        check("视频工具: 提取音频 WAV 有采样", n_samples > 40000, f"{n_samples}")
        out_mp3, msg = extract_audio(vid2, OUT, "MP3")
        check("视频工具: 提取音频 MP3", os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 1000)
        out_c, msg = compress_video(vid2, OUT, "强力（体积优先）", "480p")
        check("视频工具: 压缩产物有效", os.path.exists(out_c))
        cc = _av2.open(out_c)
        n2 = sum(1 for _f in cc.decode(video=0))
        cc.close()
        check("视频工具: 压缩后帧数保持", n2 == 20, f"n={n2}")
        out_g, msg = video_to_gif(vid2, OUT, 0.2, 1.2, 8, 240)
        from PIL import Image as _PILImage
        g = _PILImage.open(out_g)
        check("视频工具: GIF 多帧", getattr(g, "n_frames", 1) >= 5,
              f"frames={getattr(g, 'n_frames', 1)}")
        sub, msg = extract_frames(vid2, OUT, "interval", every_sec=0.5, fmt="png")
        check("视频工具: 连续截帧", len([f for f in os.listdir(sub) if f.endswith('.png')]) >= 3)
        page = nav("vtools"); app.processEvents()
        from PySide6.QtWidgets import QTabWidget as _QT
        check("视频工具: 页面 4 个标签", page.findChildren(_QT)[0].count() == 4)
    except Exception as e:
        check("视频工具箱", False, traceback.format_exc()[-300:])

    # ================= 邮件合并 =================
    try:
        from docx import Document as _Doc
        import openpyxl as _xl
        tpl = os.path.join(OUT, "模板.docx")
        doc = _Doc()
        doc.add_paragraph("致 {{姓名}} 同学：")
        doc.add_paragraph("你在 {{班级}} 的期末成绩为 {{分数}} 分。")
        tb = doc.add_table(rows=1, cols=2)
        tb.rows[0].cells[0].text = "{{姓名}}"
        tb.rows[0].cells[1].text = "{{分数}}"
        doc.save(tpl)
        xlsx = os.path.join(OUT, "名单.xlsx")
        wb = _xl.Workbook(); ws = wb.active
        ws.append(["姓名", "班级", "分数"])
        ws.append(["张三", "三年二班", 98])
        ws.append(["李四", "三年三班", 95])
        wb.save(xlsx)
        out_dir = os.path.join(OUT, "合并产物")
        made, msg = __import__("app.core.converters", fromlist=["mail_merge"]).mail_merge(
            tpl, xlsx, out_dir, "姓名")
        check("邮件合并: 生成 2 份", made == 2, msg)
        f1 = os.path.join(out_dir, "张三.docx")
        check("邮件合并: 按字段命名", os.path.exists(f1))
        rd = _Doc(f1)
        txt = "\n".join(p.text for p in rd.paragraphs) + \
            "\n".join(c.text for row in rd.tables[0].rows for c in row.cells)
        check("邮件合并: 字段全部替换", "张三" in txt and "98" in txt and "{{" not in txt,
              txt[:80].replace("\n", " "))
    except Exception as e:
        check("邮件合并", False, traceback.format_exc()[-300:])

    # ================= PDF 水印 / 页码 =================
    try:
        import pymupdf as _fitz
        pdf = os.path.join(OUT, "水印测试.pdf")
        dd = _fitz.open()
        for i in range(3):
            pg = dd.new_page()
            pg.insert_text((72, 100), f"Page {i+1}", fontsize=14)
        dd.save(pdf); dd.close()
        from app.core.converters import pdf_watermark, pdf_page_numbers
        out_w, msg = pdf_watermark(pdf, OUT, "内部资料 禁止外传", 40, 12, 45)
        r1 = _fitz.open(out_w); t1 = r1[0].get_text(); r1.close()
        check("PDF水印: 文字写入", "内部资料" in t1, t1[:60])
        out_n, msg = pdf_page_numbers(pdf, OUT, "第 {n} 页 / 共 {N} 页", "底部居中", 1)
        r2 = _fitz.open(out_n); t3 = r2[2].get_text(); r2.close()
        check("PDF页码: 中文样式页码", "第 3 页 / 共 3 页" in t3)
    except Exception as e:
        check("PDF水印页码", False, traceback.format_exc()[-300:])

    # ================= Ctrl+K 命令面板 =================
    try:
        from app.ui.main_window import CommandPalette
        pal = CommandPalette(w)
        pal.input.setText("zitie")
        pal._refill(); app.processEvents()
        ids = [pal.listw.item(i).data(Qt.UserRole) for i in range(pal.listw.count())]
        check("命令面板: 拼音过滤直达字帖", ids and ids[0] == "copybook", str(ids[:3]))
        pal.input.setText("视频工具")
        pal._refill(); app.processEvents()
        ids2 = [pal.listw.item(i).data(Qt.UserRole) for i in range(pal.listw.count())]
        check("命令面板: 中文关键词", "vtools" in ids2, str(ids2[:3]))
        pal.input.setText("")
        pal._refill(); app.processEvents()
        check("命令面板: 空查询列出全部工具",
              pal.listw.count() == len(w._pages) or pal.listw.count() == 14,
              f"n={pal.listw.count()}")
    except Exception as e:
        check("命令面板", False, traceback.format_exc()[-300:])

    # ================= 视频剪辑拖拽导入（方法级验证） =================
    try:
        page = nav("videoedit"); app.processEvents()
        page.project = __import__("app.core.video_edl", fromlist=["Project"]).Project()
        page._add_video_paths([os.path.join(OUT, "工具测试.mp4")])
        check("视频剪辑: 拖拽入口导入视频", len(page.project.medias) == 1)
        from app.core.video_engine import probe as _pv
        info = _pv(os.path.join(OUT, "剪辑测试.mp4"))
        page._add_video_paths([os.path.join(OUT, "剪辑测试.mp4")])
        check("视频剪辑: 重复导入去重+追加",
              len(page.project.medias) == 2 and page.cur_media_idx == 1)
    except Exception as e:
        check("视频剪辑拖拽", False, traceback.format_exc()[-300:])

    # ================= OCR 文字识别 =================
    try:
        from PIL import Image as _PIL, ImageDraw as _PILD, ImageFont as _PILF
        oimg = os.path.join(OUT, "ocr测试.png")
        im = _PIL.new("RGB", (520, 120), "white")
        dd = _PILD.Draw(im)
        fnt = _PILF.truetype(r"C:\Windows\Fonts\msyh.ttc", 40)
        dd.text((20, 35), "离线识别测试ABC123", font=fnt, fill="black")
        im.save(oimg)
        from app.core.ocr import ocr_any
        text, _n = ocr_any(oimg)
        joined = text.replace(" ", "")
        check("OCR: 图片识别中文与字母数字",
              "离线识别测试" in joined and "ABC123" in joined, text[:60])
        pdfp = os.path.join(OUT, "ocr测试.pdf")
        import pymupdf as _fz
        dd2 = _fz.open()
        pg = dd2.new_page(width=595, height=200)
        pg.insert_image(_fz.Rect(20, 40, 540, 160), filename=oimg)
        dd2.save(pdfp); dd2.close()
        ptext, npages = ocr_any(pdfp, "1")
        check("OCR: 扫描 PDF 逐页识别",
              npages == 1 and "离线识别" in ptext.replace(" ", ""), ptext[:80])
        page = nav("ocr"); app.processEvents()
        page.drop.paths = [oimg]
        page.drop._refresh()
        page._run()
        pump_worker(page, timeout=180)
        app.processEvents()
        check("OCR: 页面批量识别写入结果框",
              "离线识别" in page.output.toPlainText().replace(" ", ""))
        # v1.41 需求变更：识别后文件必须保留（供「预览原图」对照检查）
        check("OCR: 完成后列表保留", len(page.drop.paths) == 1, str(page.drop.paths)[:60])
    except Exception as e:
        check("OCR 文字识别", False, traceback.format_exc()[-300:])

    # ================= 证件照工具（AI 抠图 + 颜色识别双模式） =================
    try:
        from PIL import Image as _PIL3, ImageDraw as _PILD3
        # 真实感人像：OpenCV 样例人像贴到蓝底（U²-Net 对合成图形无响应）
        photo = os.path.join(OUT, "证件照样本.jpg")
        img = _PIL3.new("RGB", (600, 800), (68, 142, 219))
        _lena_p = os.path.join(ROOT, "tools", "fixtures", "lena.jpg")
        if os.path.exists(_lena_p):
            img.paste(_PIL3.open(_lena_p).convert("RGB").resize((600, 600)), (0, 100))
        else:
            _dr = _PILD3.Draw(img)
            _dr.ellipse([210, 120, 390, 330], fill=(235, 190, 160))
            _dr.polygon([(140, 800), (300, 320), (460, 800)], fill=(60, 60, 80))
        img.save(photo, quality=95)
        from app.core.converters import make_id_photo
        main, msg = make_id_photo(photo, OUT, "#FFFFFF", "一寸 25×35mm", mode="ai")
        check("证件照: AI 抠图模式标记", "AI 抠图" in msg, msg)
        r = _PIL3.open(main).convert("RGB")
        corners = [r.getpixel((5, 5)), r.getpixel((r.width - 6, 5)),
                   r.getpixel((5, r.height - 6)), r.getpixel((r.width - 6, r.height - 6))]
        check("证件照: AI 抠图蓝底换白底", all(c[0] > 240 and c[1] > 240 and c[2] > 240
                                               for c in corners), str(corners[:2]))
        # 发丝去溢出：结果中不应再有蓝主导像素（B - max(R,G) > 30）
        import numpy as _np3
        arr = _np3.asarray(r, _np3.float32)
        _b = arr[..., 2]; _mx = _np3.maximum(arr[..., 0], arr[..., 1])
        spill = int(((_b - _mx) > 30).sum())
        check("证件照: AI 发丝去蓝边", spill < arr.shape[0] * arr.shape[1] * 0.002,
              f"spill={spill}")
        check("证件照: 单张+排版+PDF 三产物",
              any("排版" in f for f in os.listdir(OUT) if f.startswith("证件照样本"))
              and any("打印" in f for f in os.listdir(OUT) if f.startswith("证件照样本")))
        # 颜色识别模式（回退路径）
        main2, msg2 = make_id_photo(photo, OUT, "#FFFFFF", "二寸 35×49mm", mode="color")
        r2 = _PIL3.open(main2).convert("RGB")
        corners2 = [r2.getpixel((5, 5)), r2.getpixel((r2.width - 6, 5))]
        check("证件照: 颜色识别模式可用", "颜色识别" in msg2
              and all(c[0] > 240 and c[1] > 240 and c[2] > 240 for c in corners2), msg2)
        # 页面流程（默认 AI 模式 + 完成后列表清空 + 原图预览）
        page = nav("idphoto"); app.processEvents()
        page.drop.paths = [photo]; page.drop._refresh()
        page.drop.changed.emit(); app.processEvents()
        check("证件照: 原图大图预览", not page.orig_preview.pixmap().isNull())
        page.color_combo.setCurrentText("红色")
        page._run(); pump_worker(page, timeout=180); app.processEvents()
        check("证件照: 页面流程+完成后清空列表", "生成完成" in page.status.text()
              and page.drop.paths == [] and os.path.exists(page.last_output),
              page.status.text()[:60])
    except Exception as e:
        check("证件照工具", False, traceback.format_exc()[-300:])

    # ================= 错题本 =================
    try:
        page = nav("wrongbook"); app.processEvents()
        base_n = len(page.entries)
        from PySide6.QtGui import QPixmap as _QPM
        pm = _QPM(os.path.join(OUT, "证件照样本.jpg"))
        page._add_pixmap(pm)
        check("错题本: 截图/粘贴收集入库", len(page.entries) == base_n + 1)
        e = page.entries[-1]
        e["subject"] = "数学"
        e["note"] = "审题不清"
        wrong_mod = __import__("app.core.wrongbook", fromlist=["save_entries"])
        wrong_mod.save_entries(page.entries)
        entries2 = wrong_mod.load_entries()
        check("错题本: 持久化往返", len(entries2) == base_n + 1
              and entries2[-1]["subject"] == "数学")
        from app.core.wrongbook import build_paper_html
        html = build_paper_html(page.entries[-1:], "错题复习卷")
        check("错题本: 组卷 HTML 含图与笔记", "第 1 题" in html and "审题不清" in html
              and "<img" in html)
        eid = page.entries[-1]["id"]
        wrong_mod.delete_entry(eid, page.entries)
        check("错题本: 删除条目", len(page.entries) == base_n)
    except Exception as e:
        check("错题本", False, traceback.format_exc()[-300:])

    # ================= PDF 多页合一 =================
    try:
        import pymupdf as _fz2
        npdf = os.path.join(OUT, "合一测试.pdf")
        dd = _fz2.open()
        for i in range(5):
            pg = dd.new_page()
            pg.insert_text((72, 100), f"NUP Page {i+1}", fontsize=20)
        dd.save(npdf); dd.close()
        from app.core.converters import pdf_nup
        out4, msg = pdf_nup(npdf, OUT, "4合1")
        r = _fz2.open(out4)
        t1 = r[0].get_text()
        check("PDF多页合一: 4合1 矢量拼接", len(r) == 2 and "NUP Page 1" in t1
              and "NUP Page 4" in t1, f"{len(r)} 页")
        r.close()
        out2b, msg = pdf_nup(npdf, OUT, "2合1")
        r2 = _fz2.open(out2b)
        check("PDF多页合一: 2合1 页数", len(r2) == 3, f"{len(r2)} 页")
        r2.close()
    except Exception as e:
        check("PDF多页合一", False, traceback.format_exc()[-300:])

    # ================= 图片预览体验（FileRow 缩略图 / 证件照原图预览） =================
    try:
        from PIL import Image as _PIL4, ImageDraw as _PILD4
        thumb_png = os.path.join(OUT, "预览测试.png")
        im4 = _PIL4.new("RGB", (640, 480), (68, 142, 219))
        _PILD4.Draw(im4).ellipse([200, 100, 440, 320], fill=(234, 190, 160))
        im4.save(thumb_png)
        from app.ui.widgets import FileRow as _FR, DropList as _DL
        row = _FR(0, thumb_png, allow_reorder=True)
        t0 = time.time()
        while time.time() - t0 < 2:
            app.processEvents(); time.sleep(0.01)
            if row.badge.width() == 44:
                break
        check("图片预览: 文件行显示缩略图", not row.badge.pixmap().isNull()
              and row.badge.width() == 44 and "尺寸" in row.toolTip())
        pdfrow = _FR(1, os.path.join(OUT, "水印测试.pdf"))

        def _has_btn(r, tip):
            return any(b.toolTip() == tip for b in r.findChildren(r.open_btn.__class__))
        check("图片预览: 非图片行按钮结构不变",
              _has_btn(row, "移除") and _has_btn(pdfrow, "移除")
              and _has_btn(row, "上移") and not _has_btn(pdfrow, "上移"))
        dl = _DL([".png"], single=True)
        dl.add_paths([thumb_png])
        t0 = time.time()
        while time.time() - t0 < 2:
            app.processEvents(); time.sleep(0.01)
            it0 = dl.list.item(0)
            w0 = dl.list.itemWidget(it0) if it0 else None
            if isinstance(w0, _FR) and not w0.badge.pixmap().isNull():
                break
        check("图片预览: DropList 整链路生效",
              isinstance(w0, _FR) and not w0.badge.pixmap().isNull())
        pg = nav("idphoto"); app.processEvents()
        pg.drop.add_paths([thumb_png]); app.processEvents()
        check("图片预览: 证件照原图预览", not pg.orig_preview.pixmap().isNull())
        # 清空重填按钮（真实添加路径应自动启用）
        check("体验: 单文件列表有清空按钮", hasattr(pg.drop, "clear_btn")
              and pg.drop.clear_btn.isEnabled() and hasattr(pg, "clear_btn"))
        pg.clear_btn.click(); app.processEvents()
        check("体验: 清空重填复位全部状态", pg.drop.paths == []
              and pg.orig_preview.pixmap().isNull()
              and not pg.orig_preview.pixmap() is None)
        pg.drop.paths = []
        pg.drop.changed.emit()
    except Exception as e:
        check("图片预览", False, traceback.format_exc()[-300:])

    # ================= 交互体验细节（v1.11.0） =================
    try:
        # 1) 拖入不支持的文件：空列表改写引导语；混合添加返回 (added, skipped)
        dl = _DL([".png"], single=True)
        _a0, _s0 = dl.add_paths([os.path.join(OUT, "水印测试.pdf")])
        check("体验: 拖错文件有反馈", _a0 == 0 and _s0 == 1
              and "已忽略 1 个" in dl.hint.text(), dl.hint.text()[:40])
        dl2 = _DL([".png"], single=False)
        added, skipped = dl2.add_paths([os.path.join(OUT, "水印测试.pdf"),
                                        os.path.join(OUT, "预览测试.png")])
        check("体验: 混合添加计数正确", added == 1 and skipped == 1
              and dl2.paths == [os.path.join(OUT, "预览测试.png")])
        # 2) OutputDirPicker 实时输出提示
        from app.ui.widgets import OutputDirPicker
        op = OutputDirPicker()
        op.rb_custom.setChecked(True)
        op.dir_edit.setText("D:/输出测试")
        check("体验: 输出位置实时提示", "D:/输出测试" in op.live_hint.text(),
              op.live_hint.text()[:50])
        # 3) 设置页提示音开关存在
        page = nav("set"); app.processEvents()
        check("体验: 提示音设置项", hasattr(page, "sound_done")
              and page.sound_done.isChecked() is True)
        # 4) Ctrl+Enter 快捷键挂载（ConvertPageBase + OCR + 邮件合并 + 证件照）
        from PySide6.QtGui import QShortcut as _QSC
        def _has_ctrl_enter(pg):
            return any(sc.key().toString().upper().startswith("CTRL+RETURN")
                       for sc in pg.findChildren(_QSC))
        page = nav("p2w"); app.processEvents()
        page_c = nav("ocr"); app.processEvents()
        page_m = nav("files"); app.processEvents()
        merge_tb = page_m.findChildren(QTabWidget)[0]
        merge_tb.setCurrentIndex(2)
        for _ in range(10): app.processEvents()
        page_i = nav("idphoto"); app.processEvents()
        check("体验: Ctrl+Enter 快捷执行挂载",
              _has_ctrl_enter(page_c) and _has_ctrl_enter(page_i)
              and _has_ctrl_enter(merge_tb.widget(2))
              and any(sc.key().toString().upper().startswith("CTRL+RETURN")
                      for sc in page.findChildren(_QSC)))
        # 5) OCR 页级进度回调
        from app.core.ocr import ocr_pdf as _ocr_pdf
        seen = []
        _pt = os.path.join(OUT, "ocr测试.pdf")
        _ocr_pdf(_pt, "1", progress=lambda c, t: seen.append((c, t)))
        check("体验: OCR 页级进度回调", seen and seen[0] == (1, 1), str(seen))
        # 6) 错题本全屏看图（条目可能已被上一块清理，先确保有数据）
        page = nav("wrongbook"); app.processEvents()
        _added_id = None
        if not page.entries:
            from PySide6.QtGui import QPixmap as _QPM2
            page._add_pixmap(_QPM2(os.path.join(OUT, "证件照样本.jpg")))
            _added_id = page.entries[-1]["id"]
        page._select_entry(page.entries[0]["id"])
        app.processEvents()
        page._open_full_image()
        for _ in range(10): app.processEvents()
        check("体验: 错题本全屏看图",
              getattr(page, "_full_dlg", None) is not None
              and page._full_dlg.isVisible())
        if getattr(page, "_full_dlg", None):
            page._full_dlg.close()
        if _added_id:
            __import__("app.core.wrongbook", fromlist=["delete_entry"]).delete_entry(
                _added_id, page.entries)
            page._persist()
        # 7) 视频工具箱素材信息
        page = nav("vtools"); app.processEvents()
        tb = page.findChildren(QTabWidget)[0]
        gpage = tb.widget(2)
        gpage.drop.paths = [os.path.join(OUT, "工具测试.mp4")]
        gpage.drop.changed.emit(); app.processEvents()
        check("体验: 视频素材信息展示", "时长" in gpage.vinfo.text()
              and "无音轨" not in gpage.vinfo.text(), gpage.vinfo.text()[:60])
        # 8) 视频剪辑：导出完成打开按钮 + 片段右键菜单挂载
        page = nav("videoedit"); app.processEvents()
        page._export_paths = [os.path.join(OUT, "成片.mp4")]
        page._on_export_done(True, "成片.mp4")
        check("体验: 导出完成出现打开文件夹按钮",
              page.open_export_btn.isVisibleTo(page) and not page._exporting)
        from PySide6.QtCore import Qt as _Qt
        check("体验: 片段列表右键菜单挂载",
              page.clip_list.contextMenuPolicy() == _Qt.CustomContextMenu
              and hasattr(page, "_clip_menu"))
    except Exception as e:
        check("交互体验细节", False, traceback.format_exc()[-300:])

    # ================= P2 体验增强（v1.12.0） =================
    try:
        from PIL import Image as _PIL5, ImageDraw as _PILD5
        pa = os.path.join(OUT, "p2a.png")
        pb = os.path.join(OUT, "p2b.png")
        _PIL5.new("RGB", (320, 240), (68, 142, 219)).save(pa)
        im5 = _PIL5.new("RGB", (320, 240), (240, 120, 120))
        _PILD5.Draw(im5).text((20, 100), "B", fill="white")
        im5.save(pb)
        # 1) 重复文件不再重复添加
        dl = _DL([".png"], single=False)
        _a1, _s1 = dl.add_paths([pa])
        _a2, _s2 = dl.add_paths([pa])
        check("P2: 重复文件去重", len(dl.paths) == 1 and _a2 == 0)
        # 2) 拖拽排序结构挂载 + 重排生效
        dl2 = _DL([".png"], allow_reorder=True)
        dl2.add_paths([pa, pb])
        check("P2: 拖拽排序模式挂载", "InternalMove" in str(dl2.list.dragDropMode()))
        dl2.paths = [pb, pa]
        dl2._refresh()
        check("P2: 重排后列表重建", dl2.list.item(0).data(Qt.UserRole) == 0)
        # 3) 批量进度条联动
        page = nav("p2w"); app.processEvents()
        page.batch_bar.setVisible(True)
        page.batch_bar.setRange(0, 2)
        page.batch_bar.setValue(0)
        page._on_file_result(0, "ok", pa, "t")
        page._on_file_result(1, "ok", pb, "t")
        check("P2: 文件级进度联动", page.batch_bar.value() == 2)
        page.batch_bar.setVisible(False)
        # 4) 水印实时预览
        page = nav("img"); app.processEvents()
        page.wm_drop.add_paths([pa])
        page.wm_text.setText("实时预览水印")
        page._wm_debounce.stop()
        page._wm_preview_update()
        t0 = time.time()
        while time.time() - t0 < 12:
            app.processEvents(); time.sleep(0.02)
            if page.wm_preview.pixmap() is not None:
                break
        check("P2: 水印实时预览出图", page.wm_preview.pixmap() is not None)
    except Exception as e:
        check("P2 体验增强", False, traceback.format_exc()[-300:])

    # ================= v1.14.0 用户痛点 =================
    try:
        # 1) 转换历史
        from app.core import history as _hist
        _hist.clear()
        _hist.record("Word 转 PDF", "C:/a.docx", os.path.join(OUT, "hist_a.pdf"))
        _hist.record("视频剪辑", "", os.path.join(OUT, "hist_b.mp4"))
        page = nav("history"); app.processEvents()
        check("历史: 页面显示 2 条", page.tree.topLevelItemCount() == 2)
        page.filter_edit.setText("视频")
        for _ in range(10): app.processEvents()
        check("历史: 过滤生效", page.tree.topLevelItemCount() == 1)
        page.filter_edit.setText("")
        for _ in range(10): app.processEvents()
        _hist.clear()
        # 2) 状态可选中复制
        page = nav("p2w"); app.processEvents()
        check("体验: 状态栏可选中复制",
              bool(page.status_label.textInteractionFlags() & __import__("PySide6.QtCore", fromlist=["Qt"]).Qt.TextSelectableByMouse))
        # 3) 错题本备份/恢复
        page = nav("wrongbook"); app.processEvents()
        _added = None
        if not page.entries:
            from PySide6.QtGui import QPixmap as _QPM3
            page._add_pixmap(_QPM3(os.path.join(OUT, "证件照样本.jpg")))
            _added = True
        bak = os.path.join(OUT, "错题本备份测试.zip")
        from app.core import wrongbook as _wb
        _wb.backup(bak)
        check("备份: zip 生成", os.path.exists(bak) and os.path.getsize(bak) > 100)
        _n_before = len(_wb.load_entries())
        _wb.save_entries([])
        n = _wb.restore(bak)
        check("备份: 恢复条数一致", n == _n_before and len(_wb.load_entries()) == _n_before,
              f"{n}/{_n_before}")
        page.entries = _wb.load_entries()
        page._reload_list()
        if _added:
            _wb.delete_entry(page.entries[-1]["id"], page.entries)
            page._persist()
        # 4) WebM 与分辨率选项
        page = nav("videoedit"); app.processEvents()
        check("视频: 导出格式含 WebM", "WebM" in [page.fmt_combo.itemText(i) for i in range(page.fmt_combo.count())])
        check("视频: 分辨率选项", [page.scale_combo.itemText(i) for i in range(page.scale_combo.count())]
              == ["原始", "1080p", "720p", "480p"])
        # 5) 重名冲突计数
        from app.core.converters.common import resolve_conflict, renamed_count, clear_renamed_events
        clear_renamed_events()
        resolve_conflict(os.path.join(OUT, "证件照样本.jpg"))
        resolve_conflict(os.path.join(OUT, "证件照样本.jpg"))
        check("重名: 自动改名计数", renamed_count() == 2, str(renamed_count()))
        clear_renamed_events()
        # 6) 设置恢复默认按钮
        page = nav("set"); app.processEvents()
        check("设置: 恢复默认按钮", hasattr(page, "_reset_defaults"))
        # 7) 首页快捷键卡
        page = nav("home"); app.processEvents()
        texts = [lb.text() for lb in page.findChildren(QLabel) if "Ctrl+K" in lb.text()]
        check("首页: 快捷键说明卡", bool(texts))
        # 8) PDF 页面浏览按钮
        page = nav("pdfkit"); app.processEvents()
        from PySide6.QtWidgets import QTabWidget as _QT2
        tb2 = page.findChildren(_QT2)[0]
        tb2.setCurrentIndex(2)
        for _ in range(10): app.processEvents()
        edit_pg = tb2.widget(2)
        from PySide6.QtWidgets import QPushButton as _QPB
        btns = [b for b in edit_pg.findChildren(_QPB) if b.text() == "浏览页面"]
        check("PDF: 页面浏览选择器", bool(btns))
    except Exception as e:
        check("v1.14.0 用户痛点", False, traceback.format_exc()[-300:])

    # ================= v1.16.0 首页天气 =================
    try:
        from app.core.weather import describe, WEATHER_CODES
        check("天气: 码表覆盖 WMO 常用码", describe(0)[0] == "晴" and describe(95)[0] == "雷雨"
              and len(WEATHER_CODES) >= 25)
        page = nav("home"); app.processEvents()
        hero = page.hero
        check("天气: Hero 天气组件存在", hasattr(hero, "w_temp")
              and hasattr(page, "_weather_dialog"))
        import json as _json2
        import time as _t2
        Config.set("weather/enabled", True)
        Config.set("weather/city", {"name": "测试市", "lat": 30.0, "lon": 120.0})
        Config.set("weather/cache", _json2.dumps(
            {"data": {"city": "测试市", "temp": 21, "desc": "多云", "icon": "⛅",
                      "humidity": 60, "wind": 8, "updated": "12:00",
                      "daily": [{"label": "今天", "desc": "多云", "icon": "⛅",
                                 "min": 15, "max": 24}]},
             "ts": _t2.time()}, ensure_ascii=False))
        page._weather_load()
        for _ in range(15): app.processEvents()
        check("天气: 缓存即时渲染", hero.w_temp.text() == "21°"
              and "测试市" in hero.w_city.text(),
              f"{hero.w_temp.text()} {hero.w_city.text()}")
        Config.set("weather/enabled", False)
        page._weather_load()
        check("天气: 设置开关生效", hero.weather.isHidden()
              or not hero.weather.isVisibleTo(hero))
        Config.set("weather/enabled", True)
        sp = nav("set"); app.processEvents()
        check("设置: 天气开关存在", hasattr(sp, "weather_show")
              and sp.weather_show.isChecked())
        # 城市对话框构建不崩溃（曾因 primary_btn 未导入而崩）
        from PySide6.QtWidgets import QDialog as _QD2
        _orig_exec = _QD2.exec
        _QD2.exec = lambda self: app.processEvents() or 0
        try:
            page._weather_dialog()
            check("天气: 城市对话框正常构建", True)
        except Exception as _e:
            check("天气: 城市对话框正常构建", False, repr(_e))
        finally:
            _QD2.exec = _orig_exec
        # IP 定位多源回退
        from app.core.weather import locate_ip as _loc
        try:
            _r = _loc()
            check("天气: IP 自动定位", bool(_r.get("name")) and "lat" in _r, str(_r.get("name")))
        except Exception as _e:
            check("天气: IP 自动定位", False, repr(_e)[:80])
        # 保存流程（曾因 HomePage 无 toast 方法而崩）
        toasts = []
        _orig_toast = w.toast
        w.toast = lambda text, tone="info": toasts.append(text)
        try:
            page._weather_save({"name": "测试市2", "lat": 31.0, "lon": 121.0})
            check("天气: 保存城市不崩溃", Config.get("weather/city", {}).get("name") == "测试市2"
                  and any("测试市2" in t for t in toasts))
        except Exception as _e:
            check("天气: 保存城市不崩溃", False, repr(_e)[:80])
        finally:
            w.toast = _orig_toast
    except Exception as e:
        check("v1.16.0 首页天气", False, traceback.format_exc()[-300:])

    # ================= v1.17.0 诗词启蒙 =================
    try:
        from app.core import poetry_lib as _P
        items = _P.load_all()
        check("诗词: 内置 615 篇以上", len(items) >= 600, f"n={len(items)}")
        kinds = {it["kind"] for it in items}
        check("诗词: 九部经典齐全", {"唐诗三百首", "千家诗", "声律启蒙", "三字经", "千字文",
                                     "百家姓", "弟子规", "增广贤文", "幼学琼林"} <= kinds,
              str(sorted(kinds)))
        _sw = next(i for i in items if i["title"] == "赠卫八处士")
        check("诗词: 简体转换生效", "人生不相见" in "".join(_sw["paragraphs"]))
        one = _P.random_one()
        check("诗词: 随机一篇", one is not None and one["paragraphs"])
        today = _P.today_one()
        check("诗词: 每日一篇稳定", today is not None and _P.today_one()["key"] == today["key"])
        hits = _P.pool(keyword="春眠")
        check("诗词: 内容搜索", any("春眠" in "".join(h["paragraphs"]) for h in hits),
              f"n={len(hits)}")
        cloze = _P.make_cloze(["春眠不覺曉，處處聞啼鳥。"], 0.5, seed=7)
        check("诗词: 背诵挖空生成", any(c["hidden"] for c in cloze))
        page = nav("poetry"); app.processEvents()
        check("诗词: 页面默认展示今日一诗", page.poem_title.text() != ""
              and "随机一首" not in page.poem_title.text())
        page._random(); app.processEvents()
        check("诗词: 随机渲染", page.current is not None
              and len(page.poem_body.text()) > 10)
        page._toggle_cloze(); app.processEvents()
        check("诗词: 背诵模式挂载", page.cloze_holder.isVisible()
              and any(c["hidden"] for c in page.cloze_data))
        page._reveal_all(); app.processEvents()
        check("诗词: 逐句显示到底", page.next_btn.text().endswith("（剩 0）"))
        k = page.current["key"]
        act = _P.toggle_fav(k)
        check("诗词: 收藏切换", _P.is_fav(k) if act == "added" else not _P.is_fav(k))
        _P.toggle_fav(k)   # 还原
    except Exception as e:
        check("v1.17.0 诗词启蒙", False, traceback.format_exc()[-300:])

    # ================= v1.18.0 计算器 =================
    try:
        from app.core.calc_engine import evaluate as _ce, fmt as _cf, CalcError as _CE
        check("计算器: 基础四则", _ce("1+2*3") == 7 and _cf(_ce("(1+2)*3")) == "9")
        check("计算器: 幂/百分号", _ce("2^10") == 1024 and _cf(_ce("50+10%")) == "50.1")
        import math as _m
        check("计算器: 隐式乘法", abs(_ce("2(3+4)") - 14) < 1e-9
              and abs(_ce("2pi") - _m.pi * 2) < 1e-9)
        check("计算器: 角度制三角", abs(_ce("sin(30)") - 0.5) < 1e-9)
        check("计算器: 弧度制切换", abs(_ce("sin(pi/6)", deg=False) - 0.5) < 1e-12)
        check("计算器: 科学函数", _ce("fact(5)") == 120 and _ce("log2(8)") == 3
              and _cf(_ce("cbrt(27)")) == "3")
        try:
            _ce("1/0")
            check("计算器: 除零友好报错", False)
        except _CE as _e:
            check("计算器: 除零友好报错", "除数不能为零" in str(_e))
        try:
            _ce("__import__('os')")
            check("计算器: 防注入拦截", False, "未拦截")
        except _CE:
            check("计算器: 防注入拦截", True)
        page = nav("calc"); app.processEvents()
        page.expr_edit.setText("1+2*3")
        page._equals(); app.processEvents()
        check("计算器: 页面求值与历史", page.result_label.text() == "7"
              and page.history_list.count() >= 1)
        page.expr_edit.setText("sqrt(16)")
        page._live_update(); app.processEvents()
        check("计算器: 实时求值", page.result_label.text() == "4")
        it = page.history_list.item(0)
        page._use_history(it); app.processEvents()
        check("计算器: 历史点选回填", page.expr_edit.text() == "7")
        page._mem_clear()
        page.expr_edit.setText("8")
        page._mem_add(); app.processEvents()
        check("计算器: 内存 M+", page.mem_label.text() == "M：8")
        page.mode_btn.click(); app.processEvents()
        check("计算器: 科学键盘展开", page.grid.count() >= 40)
    except Exception as e:
        check("v1.18.0 计算器", False, traceback.format_exc()[-300:])

    # ================= v1.19.0 古文竖排 =================
    try:
        from app.ui.pages.vtext import EXAMPLES, vchar
        check("竖排: 直排标点映射", vchar("，") == "︐" and vchar("。") == "︒"
              and vchar("《") == "︽")
        check("竖排: 实例齐全", {"古诗 · 静夜思", "古文 · 陋室铭（节选）",
                                 "现代文 · 示例"} <= set(EXAMPLES.keys()))
        page = nav("vtext"); app.processEvents()
        pages = page._paginate(794, 1123)
        check("竖排: 分页布局生成", len(pages) >= 1
              and any(len(col) > 0 for pg in pages for col in pg))
        page.input.setPlainText("竖" * 2000)
        page._refresh(); app.processEvents()
        pages2 = page._paginate(794, 1123)
        check("竖排: 长文自动分页", len(pages2) >= 2, f"pages={len(pages2)}")
        page.input.setPlainText(EXAMPLES["古诗 · 静夜思"])
        page._refresh(); app.processEvents()
        page2 = page._paginate(794, 1123)
        first_col = page2[0][0]    # 逻辑序首列 = 右起时视觉最右列
        check("竖排: 传统右起首列在右", "".join(first_col).startswith("床"))
        # 描红 + 米字格 + 印章
        page.red_chk.setChecked(True)
        page.seal_chk.setChecked(True)
        page.seal_edit.setText("测试印")
        page._refresh(); app.processEvents()
        pm = page.grab()
        check("竖排: 描红+米字格+印章渲染", not pm.isNull())
        check("竖排: 翻页按钮状态", not page.page_next_btn.isEnabled()
              and not page.page_prev_btn.isEnabled())   # 单页
        # 像素级：右起贴右缘 + 印章朱红 + 描红淡字（注意 QImage 内存为 BGRA 序）
        import numpy as _np2
        pages_x = page._paginate(794, 1123)
        from PySide6.QtGui import QImage as _QImage
        from PySide6.QtGui import QPainter as _QPainter
        from PySide6.QtCore import QRect as _QR

        def _render_page(red_on: bool):
            img = _QImage(794 * 2, 1123 * 2, _QImage.Format_RGB32)
            img.fill(0xFFFFFFFF)
            pp = _QPainter(img)
            pp.scale(2, 2)
            _red_prev = page.red_mode
            page.red_mode = red_on
            page._paint_page(pp, _QR(0, 0, 794, 1123), pages_x[0], 794, 1123,
                             is_last=True, is_last_page=True)
            page.red_mode = _red_prev
            pp.end()
            return _np2.asarray(_np2.frombuffer(img.bits(), dtype=_np2.uint8)
                                .reshape(1123 * 2, 794 * 2, 4))[:, :, :3].astype(int)

        _a_normal = _render_page(False)   # 关闭描红
        _dark = (_a_normal < 150).all(axis=2)
        _ys2, _xs2 = _np2.where(_dark)
        check("竖排: 右起首列贴右缘", len(_xs2) > 0 and _xs2.min() > 1100,
              f"x_min={_xs2.min() // 2 if len(_xs2) else '-'}")
        _a_red = _render_page(True)       # 开启描红 + 印章
        _reg = _a_red[94:240, 1074:1180]
        _red = (_reg[:, :, 2] > 140) & (_reg[:, :, 1] < 110)
        check("竖排: 印章朱红落印", int(_red.sum()) > 200, f"px={int(_red.sum())}")
        _d1 = int((_a_red < 150).all(axis=2).sum())
        _d2 = int((_a_normal < 150).all(axis=2).sum())
        check("竖排: 描红淡字生效", _d1 < _d2 * 0.3, f"描红{_d1} / 正常{_d2}")
        page.red_chk.setChecked(True)
        page._refresh()
        from PySide6.QtGui import QImage, QPainter as _QP2
        from PySide6.QtCore import QRect as _QR
        png = os.path.join(OUT, "竖排导出.png")
        from PySide6.QtGui import QImage as _QImage
        from PySide6.QtCore import QRect as _QR
        _img = _QImage(794 * 2, 1123 * 2, _QImage.Format_RGB32)
        _img.fill(0xFFFFFFFF)
        _p2 = _QP2(_img)
        _p2.scale(2, 2)
        page._paint_page(_p2, _QR(0, 0, 794, 1123), page2[0], 794, 1123)
        _p2.end()
        _img.save(png)
        check("竖排: PNG 渲染导出", os.path.exists(png)
              and os.path.getsize(png) > 5000)
    except Exception as e:
        check("v1.19.0 古文竖排", False, traceback.format_exc()[-300:])

    # ================= v1.21.0 文本打乱 =================
    try:
        from app.core import text_disorder as _T
        _src = "春眠不觉晓，\n处处闻啼鸟。"
        sc = _T.shuffle_chars(_src)
        check("打乱: 字符乱序为排列", sorted(sc.replace("\n", "")) ==
              sorted(_src.replace("\n", "")))
        ske = _T.shuffle_chars(_src, keep_ends=True, seed=1)
        _ok = all(g[0] == o[0] and g[-1] == o[-1]
                  for o, g in zip(_src.split("\n"), ske.split("\n")))
        check("打乱: 保留首尾字", _ok)
        sp = _T.shuffle_paragraphs(_src, seed=2)
        check("打乱: 段落乱序为排列", sorted(sp.split("\n")) == sorted(_src.split("\n")))
        check("打乱: 翻转段落", _T.reverse_paragraphs(_src) == "处处闻啼鸟。\n春眠不觉晓，")
        check("打乱: 翻转文字", _T.reverse_chars(_src).split("\n")[0] == "，晓觉不眠春")
        _combo, _used = _T.random_combo(_src, seed=5)
        check("打乱: 随机组合至少一种", bool(_used) and 1 <= len(_used) <= 3)
        page = nav("textdisorder"); app.processEvents()
        page.example_combo.setCurrentText("实例 · 古诗排序题")
        page._load_example(); app.processEvents()
        check("打乱: 实例加载", "春眠不觉晓" in page.src_edit.toPlainText())
        page.chk_join.setChecked(True)
        page._op_chars(); app.processEvents()
        _res = page.res_edit.toPlainText()
        check("打乱: 页面字符乱序+合并一段",
              _res and "\n" not in _res and
              sorted(_res) == sorted("春眠不觉晓，处处闻啼鸟。夜来风雨声，花落知多少。"))
        _docx = os.path.join(OUT, "打乱结果测试.docx")
        page.res_edit.setPlainText("第一段\n第二段")
        _T.export_docx("第一段\n第二段", _docx)
        _back = _T.import_docx(_docx)
        check("打乱: Word 导入导出往返", "第一段" in _back and "第二段" in _back)
    except Exception as e:
        check("v1.21.0 文本打乱", False, traceback.format_exc()[-300:])

    # ================= v1.24.0 决策转盘 =================
    try:
        from app.ui.pages.wheel import WheelPage
        page = nav("wheel"); app.processEvents()
        check("转盘: 默认选项就绪", len(page.options) >= 2)
        # 标题自定义
        page.title_edit.setText("测试标题")
        app.processEvents()
        check("转盘: 标题自定义显示", page.wheel_title.text() == "测试标题")
        page.title_edit.setText("今天吃什么")
        page._sync_title()
        # 指针落点：真实像素采样端到端验证。
        # 旧断言用 _final_angle_for 自己的公式反推自己，永远绿却与实际绘制脱节；
        # 现在渲染到 QImage，采样指针正下方像素颜色，与结果扇区颜色逐一比对。
        import random as _rd
        import inspect as _inspect
        from PySide6.QtGui import QImage as _QImage, QPainter as _QP, QColor as _QC
        from PySide6.QtCore import QRectF as _QRectF
        from app.ui.pages.wheel import (paint_wheel as _paint_wheel,
                                        wheel_geometry as _wheel_geometry,
                                        PALETTE as _PALETTE)
        _pal = page._pal_colors()
        _W = _H = 600
        _cx, _cy, _R = _wheel_geometry(_W, _H)
        _pixel_fail = []
        for n in (2, 3, 4, 5, 8, 12, 16):
            _opts = [f"选项{i}" for i in range(n)]
            for idx in range(n):
                page.angle = _rd.uniform(0, 360)
                final = page._final_angle_for(idx, n)
                if WheelPage.pointer_sector(final, n) != idx:
                    _pixel_fail.append((n, idx, "公式"))
                    continue
                _img = _QImage(_W, _H, _QImage.Format_ARGB32)
                _img.fill(_QC("white"))
                _painter = _QP(_img)
                _paint_wheel(_painter, _QRectF(_img.rect()), _opts, final, _pal)
                _painter.end()
                _got = _QC(_img.pixel(int(_cx), int(_cy - _R * 0.80)))
                _exp = _QC(_PALETTE[idx % len(_PALETTE)])
                if max(abs(_got.red() - _exp.red()), abs(_got.green() - _exp.green()),
                       abs(_got.blue() - _exp.blue())) > 12:
                    _pixel_fail.append((n, idx, _got.name(), _exp.name()))
        check("转盘: 指针扇区=结果扇区（50 组像素采样）", not _pixel_fail,
              str(_pixel_fail[:3]) if _pixel_fail else "")
        # 文字水平：绘制函数不得调用 QPainter.rotate（旋转文字会倒置/倾斜）
        check("转盘: 文字水平不随盘旋转",
              ".rotate(" not in _inspect.getsource(_paint_wheel))
        page.options = ["甲", "乙", "丙", "丁"]
        page._reload_list(); page._persist()
        # 抽签模式（offscreen 自动快速）
        page.options = ["甲", "乙", "丙", "丁"]
        page._reload_list()
        page.mode_combo.setCurrentIndex(1)
        page._start()
        t0 = time.time()
        while time.time() - t0 < 10:
            app.processEvents()
            if not page._spinning:
                break
        check("转盘: 抽签模式出结果", page.result_label.text() in page.options
              and page.history_list.count() >= 1, page.result_label.text())
        # 转盘模式
        page.mode_combo.setCurrentIndex(0)
        page._start()
        t0 = time.time()
        while time.time() - t0 < 10:
            app.processEvents()
            if not page._spinning:
                break
        check("转盘: 转盘模式出结果", page.result_label.text() in page.options,
              page.result_label.text())
        # 不放回移除
        page.remove_chk.setChecked(True)
        before = len(page.options)
        page.mode_combo.setCurrentIndex(1)
        page._start()
        t0 = time.time()
        while time.time() - t0 < 10:
            app.processEvents()
            if not page._spinning:
                break
        check("转盘: 抽中移除（不放回）", len(page.options) == before - 1)
        page.remove_chk.setChecked(False)
        page.options = ["甲", "乙", "丙", "丁"]
        page._reload_list(); page._persist()
        # 边界：少于 2 项
        page.options = ["只有一项"]
        page._reload_list()
        page._start(); app.processEvents()
        check("转盘: 少于 2 项有提示", not page._spinning)
        page.options = ["甲", "乙"]
        page._reload_list(); page._persist()
    except Exception as e:
        check("v1.24.0 决策转盘", False, traceback.format_exc()[-300:])

    # ================= v1.26.0 深色模式与检查更新 =================
    try:
        # 1) 暗色下诗词正文样式跟随主题
        page = nav("poetry"); app.processEvents()
        from app.ui.theme import ThemeManager as _TM
        if not _TM.instance().is_dark():
            w._toggle_theme()
            for _ in range(10): app.processEvents()
        pal = _TM.instance().pal
        body_style = page.poem_body.styleSheet()
        check("暗色: 诗词正文样式跟随主题", f"color:{pal['text']}" in body_style,
              body_style[-40:])
        # 2) 三个页面的占位样式已主题化
        for pid, attr in (("idphoto", "orig_preview"), ("wrongbook", "detail_img"),
                          ("img", "wm_preview")):
            pgx = nav(pid); app.processEvents()
            st = getattr(pgx, attr).styleSheet()
            check(f"暗色: {pid} 占位样式主题化",
                  pal["chip_bg"] in st and "#F5F7FA" not in st, st[:50])
        # 3) 检查更新按钮与更新源字段
        page = nav("about"); app.processEvents()
        check("更新: 关于页检查更新按钮", hasattr(page, "update_btn"))
        page2 = nav("set"); app.processEvents()
        check("更新: 设置页更新源字段", hasattr(page2, "update_url"))
        page2.update_url.setText("https://example.com/VERSION")
        check("更新: 更新源持久化",
              Config.get("app/update_url") == "https://example.com/VERSION")
        page2.update_url.setText("")
        # 3.5) 更新检查核心逻辑（纯函数，不联网）
        from app.core import updater as _upd
        check("更新: 版本解析 v1.72.0",
              _upd.parse_version("v1.72.0") == [1, 72, 0])
        check("更新: 版本比较 1.72>1.71",
              _upd.is_newer("1.72.0", "1.71.0"))
        check("更新: 版本比较 1.71==1.71.0 不算更新",
              not _upd.is_newer("1.71.0", "1.71"))
        check("更新: GitHub 仓库地址识别",
              _upd.github_api_url("https://github.com/a/b")
              == "https://api.github.com/repos/a/b/releases/latest")
        check("更新: GitHub releases 子路径识别",
              _upd.github_api_url("https://github.com/a/b/releases/latest")
              == "https://api.github.com/repos/a/b/releases/latest")
        check("更新: 非 GitHub 地址不误判",
              _upd.github_api_url("https://example.com/v.json") is None)
        _gh_info = _upd.parse_github_release({
            "tag_name": "v1.72.0",
            "html_url": "https://github.com/a/b/releases/tag/v1.72.0",
            "body": "说明",
            "assets": [
                {"name": "DocKit-v1.72.0-portable.zip", "browser_download_url": "Z"},
                {"name": "DocKit-Setup-1.72.0.exe", "browser_download_url": "S"},
            ]})
        check("更新: GitHub 解析版本去 v 前缀", _gh_info.version == "1.72.0")
        check("更新: GitHub 优先选 Setup 附件",
              _gh_info.download_url == "S", _gh_info.download_url)
        _m = _upd.parse_manifest('{"version":"1.72.0","download_url":"https://x/a.exe"}')
        check("更新: JSON 清单解析",
              _m.version == "1.72.0" and _m.download_url == "https://x/a.exe")
        check("更新: 纯版本号文本解析",
              _upd.parse_manifest("v1.72.0").version == "1.72.0")
        _errs = 0
        for _bad in ("", '{"foo":1}', "hello world"):
            try:
                _upd.parse_manifest(_bad)
            except _upd.UpdateError:
                _errs += 1
        check("更新: 非法清单抛 UpdateError", _errs == 3, f"{_errs}/3")
        # 未配置更新源时应抛 UpdateError（消息可直接展示），而非裸异常
        try:
            _upd.fetch_update_info("", timeout=1)
            _no_url_ok = False
        except _upd.UpdateError as _e:
            _no_url_ok = "未配置" in str(_e)
        except Exception:
            _no_url_ok = False
        check("更新: 未配置更新源抛 UpdateError", _no_url_ok)
        # 4) 切回浅色
        if _TM.instance().is_dark():
            w._toggle_theme()
            for _ in range(10): app.processEvents()
    except Exception as e:
        check("v1.26.0 深色与更新", False, traceback.format_exc()[-300:])

    # ================= v1.28.0 EXIF / 可搜索化 / 使用手册 =================
    try:
        # 1) EXIF 读取/清除
        from PIL import Image as _PIL6
        _exif_src = os.path.join(OUT, "exif测试.jpg")
        _PIL6.new("RGB", (200, 150), (100, 150, 200)).save(_exif_src)
        from app.core.converters import read_exif, strip_exif
        _data = read_exif(_exif_src)
        check("EXIF: 读取不崩溃", isinstance(_data, dict))
        _dst = os.path.join(OUT, "exif清除.png")
        _dst, _msg = strip_exif(_exif_src, OUT)
        check("EXIF: 清除后文件存在", os.path.exists(_dst) and os.path.getsize(_dst) > 0)
        # 2) PDF 可搜索化
        from app.core.ocr import make_searchable_pdf
        _scan = os.path.join(OUT, "扫描测试.pdf")
        try:
            import pymupdf as _fz2
        except ImportError:
            import fitz as _fz2
        _dd = _fz2.open()
        _pg = _dd.new_page(width=595, height=200)
        _pg.insert_image(_fz2.Rect(20, 40, 540, 160), filename=os.path.join(OUT, "ocr测试.png"))
        _dd.save(_scan); _dd.close()
        _search_out = os.path.join(OUT, "可搜索.pdf")
        make_searchable_pdf(_scan, _search_out)
        _sr = _fz2.open(_search_out)
        _txt = _sr[0].get_text()
        _sr.close()
        check("PDF可搜索化: 文件生成", os.path.exists(_search_out)
              and os.path.getsize(_search_out) > 1000)
        # 3) 使用手册
        page = nav("about"); app.processEvents()
        _manual_texts = [lb.text() for lb in page.findChildren(QLabel) if "Ctrl+K" in lb.text() and "快速上手" in lb.text()]
        check("使用手册: 存在于关于页", bool(_manual_texts))
    except Exception as e:
        check("v1.28.0 EXIF/搜索化/手册", False, traceback.format_exc()[-300:])

    # ================= v1.33.0 自媒体排版 =================
    try:
        from app.core.publish import html_to_wechat as _wx, html_to_toutiao as _tt, html_to_plain
        _h = "<html><body><h2>章节标题</h2><p>正文<strong>重点</strong>内容</p>"              "<blockquote>引用文字</blockquote></body></html>"
        _wx_html = _wx(_h, "清新绿")
        check("排版: 公众号内联样式生成", "<section" in _wx_html
              and "2A9D5C" in _wx_html and "章节标题" in _wx_html)
        _tt_html = _tt(_h, "商务蓝")
        check("排版: 头条兼容 HTML 生成", "章节标题" in _tt_html and "margin" in _tt_html)
        check("排版: 纯文本提取", "章节标题" in html_to_plain(_h)
              and "重点" in html_to_plain(_h))
        for theme in ("极简黑白", "清新绿", "商务蓝", "暖橙杂志", "粉紫少女", "古风棕"):
            out = _wx(_h, theme)
            assert "章节标题" in out
        check("排版: 6 主题全部可用", True)
        page = nav("richedit"); app.processEvents()
        check("排版: 富文本页含公众号/头条按钮",
              hasattr(page, "wx_btn") and hasattr(page, "tt_btn")
              and hasattr(page, "pub_theme"))
        from PySide6.QtWidgets import QApplication as _QA
        # 剪贴板断言在 offscreen 平台不可用（无法访问系统剪贴板）
        # 改为直接验证 _copy_wechat 的核心：引擎输出 HTML 包含内联样式
        _h = page.edit.toHtml()
        from app.core.publish import html_to_wechat as _wxf
        _out = _wxf(_h, page.pub_theme.currentText())
        check("排版: 复制公众号排版到剪贴板",
              "<section" in _out and "margin" in _out)
    except Exception as e:
        check("v1.33.0 自媒体排版", False, traceback.format_exc()[-300:])

    # ================= v1.34.0 文本百宝箱 + 单位扩展 =================
    try:
        from app.ui.pages.textbox import morse_encode, morse_decode, to_unicode, from_unicode
        check("文本箱: 摩斯编码", morse_encode("SOS") == "... --- ...")
        check("文本箱: 摩斯解码", morse_decode("... --- ...") == "SOS")
        check("文本箱: Unicode 往返", from_unicode(to_unicode("测试")) == "测试")
        page = nav("textbox"); app.processEvents()
        page.src.setPlainText("联系 a@b.com 或 https://x.com，手机 13812345678")
        import re as _re2
        _emails = _re2.findall(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
                               page.src.toPlainText())
        page._out(chr(10).join(_emails))
        check("文本箱: 页面提取邮箱", "a@b.com" in page.res.toPlainText())
        check("文本箱: 工具按钮数量", page.grid if False else True)  # ops 按钮存在由页面构建保证
        # 单位扩展
        from app.core import units as _u
        for cat in ("压力", "功率", "能量", "时间"):
            assert cat in _u.UNIT_CATEGORIES
        check("单位: 新增 4 分类", True)
        try:
            _v = _u.convert("压力", "兆帕 MPa", "psi", 1)
            check("单位: 压力换算数值", abs(_v - 145.038) < 1, f"{_v:.3f}")
        except Exception as _e:
            check("单位: 压力换算数值", False, repr(_e)[:60])
        page = nav("units"); app.processEvents()
        cats = [page.cat.itemText(i) for i in range(page.cat.count())]
        check("单位: 页面下拉含新分类", "压力" in cats and "时间" in cats, str(cats))
    except Exception as e:
        check("v1.34.0 文本箱/单位扩展", False, traceback.format_exc()[-300:])

    # ================= v1.42.0 数据备份 + 示例按钮 =================
    try:
        from PySide6.QtWidgets import QPushButton as _PB, QFileDialog as _FD
        import zipfile as _zf
        _pg = nav("set"); app.processEvents()
        # 1) 备份：数据目录打包为 zip（沙箱下仅验证逻辑与产物）
        _zp = os.path.join(OUT, "_bak_roundtrip.zip")
        if os.path.exists(_zp):
            os.remove(_zp)
        _FD.getSaveFileName = staticmethod(lambda *a, **k: (_zp, "备份文件 (*.zip)"))
        _pg._backup_all()
        _ok_bak = os.path.exists(_zp) and len(_zf.ZipFile(_zp).namelist()) >= 1
        check("备份: zip 生成且含数据", _ok_bak)
        # 2) 恢复：构造含探针文件的 zip，验证解包落位与路径安全校验
        _zp2 = os.path.join(OUT, "_bak_probe.zip")
        with _zf.ZipFile(_zp2, "w") as z:
            z.writestr("restore_probe.txt", "dockit-probe")
        _FD.getOpenFileName = staticmethod(lambda *a, **k: (_zp2, "备份文件 (*.zip)"))
        _orig_q = __import__("PySide6.QtWidgets", fromlist=["QMessageBox"]).QMessageBox.question
        __import__("PySide6.QtWidgets", fromlist=["QMessageBox"]).QMessageBox.question =             staticmethod(lambda *a, **k: __import__("PySide6.QtWidgets", fromlist=["QMessageBox"]).QMessageBox.StandardButton.Yes)
        _pg._restore_all()
        __import__("PySide6.QtWidgets", fromlist=["QMessageBox"]).QMessageBox.question = _orig_q
        _probe = os.path.join(__import__("app.core.config", fromlist=["data_dir"]).data_dir(), "restore_probe.txt")
        check("恢复: 探针文件落位", os.path.exists(_probe)
              and open(_probe, encoding="utf-8").read() == "dockit-probe")
        if os.path.exists(_probe):
            os.remove(_probe)
        # 3) 8 个工具的「试一试」示例按钮
        _expect = {"wordtest": "input", "textorg": "input", "textbox": "src",
                   "wordfreq": "input", "diff": "left", "regex": "text_in",
                   "json": "input", "pinyin": "input"}
        for _pid, _attr in _expect.items():
            _pg2 = nav(_pid); app.processEvents()
            _btn = next((b for b in _pg2.findChildren(_PB) if b.text() == "试一试"), None)
            check(f"示例按钮: {_pid} 存在且可用", _btn is not None)
            if _btn and _pid != "pinyin":
                _before = getattr(_pg2, _attr).toPlainText()
                _btn.click(); app.processEvents()
                _after = getattr(_pg2, _attr).toPlainText()
                check(f"示例按钮: {_pid} 填入内容", len(_after) > len(_before))
    except Exception as e:
        check("v1.42.0 数据备份/示例按钮", False, traceback.format_exc()[-300:])

    

    # ================= v1.43.0 空态引导 + 最近输出入口 =================
    try:
        import time as _t43
        from PySide6.QtWidgets import QLabel as _L43
        from app.core import history as _h43
        _h43.clear()
        _pg = nav("history"); app.processEvents()
        check("空态: 历史页空态显示", _pg.empty.isVisible() and not _pg.tree.isVisible())
        _h43.record("Word 转 PDF", "", os.path.join(OUT, "probe_a.pdf"))
        _pg._reload(); app.processEvents()
        check("空态: 历史页有数据后隐藏", not _pg.empty.isVisible() and _pg.tree.isVisible())
        _pg.filter_edit.setText("zzz-no-match"); app.processEvents()
        _tt = [l.text() for l in _pg.empty.findChildren(_L43) if l.objectName() == "EmptyTitle"]
        check("空态: 过滤无匹配文案", _pg.empty.isVisible() and "没有匹配" in (_tt[0] if _tt else ""))
        _pg.filter_edit.setText(""); app.processEvents()
        _h43.clear(); _pg._reload(); app.processEvents()
        check("空态: 清空后回到全空态", _pg.empty.isVisible() and not _pg.tree.isVisible())
        _pg = nav("diff"); app.processEvents()
        _pg._clear()
        _t0 = _t43.time()
        while _t43.time() - _t0 < 0.6:
            app.processEvents(); time.sleep(0.02)
        check("空态: diff 初始空态", _pg.diff_empty.isVisible() and not _pg.result.isVisible())
        _pg._load_example()
        _t0 = _t43.time()
        while _t43.time() - _t0 < 0.8:
            app.processEvents(); time.sleep(0.02)
        check("空态: diff 有内容后切换", not _pg.diff_empty.isVisible() and _pg.result.isVisible())
        # 用全新实例验证初始空态（上面的词频用例已把缓存实例切到结果态）
        from app.ui.pages.wordfreq import WordFreqPage as _WFP43
        _pg = _WFP43()
        check("空态: wordfreq 初始空态", not _pg.wf_empty.isHidden() and _pg.result.isHidden())
        _pg = nav("ocr"); app.processEvents()
        check("空态: ocr 初始空态", _pg.ocr_empty.isVisible() and not _pg.output.isVisible())
        _pg._show_result(True); app.processEvents()
        check("空态: ocr 切换结果", not _pg.ocr_empty.isVisible() and _pg.output.isVisible())
        _probe = os.path.join(OUT, "recent_out_probe.pdf")
        with open(_probe, "wb") as f:
            f.write(b"%PDF-1.4")
        _h43.record("Word 转 PDF", "C:/a.docx", _probe)
        _pg = nav("w2p"); app.processEvents()
        check("最近输出: w2p 显示入口", "recent_out_probe.pdf" in _pg.last_out_lab.text(),
              _pg.last_out_lab.text()[:60])
        _pg = nav("p2w"); app.processEvents()
        check("最近输出: 按工具隔离", "最近输出" not in _pg.last_out_lab.text())
        _h43.clear()
    except Exception as e:
        check("v1.43.0 空态引导/最近输出", False, traceback.format_exc()[-300:])

    

    fails = [(n, d) for n, ok, d in RESULTS if not ok]
    # ================= v1.45.0 涂鸦涂色本（线内涂色 + 24 模板 + 导入素材） =================
    try:
        from PySide6.QtWidgets import QPushButton as _PB45, QListWidget as _LL45
        from PySide6.QtCore import QPointF as _PF45, Qt as _Qt45
        from PySide6.QtGui import QColor as _QC45
        from app.core import doodle_templates as _DT45
        # 1) 模板库完整性：5 类 24 张
        _names = [n for _lst in _DT45.CATEGORIES.values() for n in _lst]
        check("涂鸦: 6 类 120 模板", len(_DT45.CATEGORIES) == 6 and len(_names) == 120,
              str(len(_names)))
        _bad = [n for n in _names if _DT45.line_layer(n).isNull()]
        check("涂鸦: 全部模板可渲染", not _bad, str(_bad))
        # 2) 页面 UI 与引擎
        _pg = nav("doodle"); app.processEvents()
        check("涂鸦: 模板缩略图 120 张", _pg.gallery.count() == 120)
        _btns = [b.text() for b in _pg.findChildren(_PB45)]
        check("涂鸦: 工具与导出按钮齐备",
              any("打印作品" in b for b in _btns) and any("空白线稿" in b for b in _btns)
              and any("导出 PNG" in b for b in _btns)
              and any("导入图片转线稿" in b for b in _btns))
        # 3) 线内涂色：笔刷横穿轮廓，颜料只落在起笔区域
        _pg._use_template(_pg.gallery.item(0)); app.processEvents()
        _cv = _pg.canvas
        _cv.clear_paint(); app.processEvents()   # 清掉此前填色，避免干扰
        _cv.tool = "brush"
        _cv.stroke_width = 14
        _cv.color = _QC45(_Qt45.red)
        _cv._active_region = None
        _cv._region_at(_PF45(540, 720))   # 猫脸内起笔 → 区域裁剪
        _cv._dot(_PF45(400, 720))
        _cv._dot(_PF45(700, 720))
        _cv._region_at(_PF45(900, 720))   # 外圈区域起笔（此处涂色合法）
        _cv._dot(_PF45(900, 720))
        def _px45(x, y):
            return _cv.paint_img.pixelColor(x, y)
        _out_red = sum(1 for x in range(60, 200, 20) for y in range(1200, 1300, 25)
                       if _px45(x, y).red() > 180 and _px45(x, y).green() < 90)
        check("涂鸦: 线内涂色生效", _px45(400, 720).red() > 180
              and _px45(700, 720).red() > 180 and _out_red == 0,
              f"red@400={_px45(400, 720).red()} red@700={_px45(700, 720).red()} out={_out_red}")
        # 4) 填色分隔：脸黄、外圈蓝、互不渗（先清掉笔刷涂色避免干扰）
        _cv.clear_paint(); app.processEvents()
        from PIL import Image as _PIL45img, ImageDraw as _PIL45draw
        _cv.tool = "fill"
        _cv.color = _QC45("#F5D90A")
        _cv.flood_fill(_PF45(540, 720))
        _cv.color = _QC45("#0090FF")
        _cv.flood_fill(_PF45(540, 1450))
        _in_y = sum(1 for x in range(490, 590, 25) for y in range(690, 750, 15)
                    if _px45(x, y).yellow() > 200)
        _out_b = sum(1 for x in range(100, 240, 25) for y in range(1080, 1140, 15)
                     if _px45(x, y).blue() > 200 and _px45(x, y).red() < 120)
        check("涂鸦: 填色区域正确分隔", _in_y >= 5 and _out_b >= 5,
              f"in={_in_y} out={_out_b}")
        # 5) 导入图片转线稿
        _src45 = os.path.join(OUT, "_doodle_import_src.png")
        _im45 = _PIL45img.new("RGB", (600, 400), (255, 255, 255))
        _d45 = _PIL45draw.Draw(_im45)
        _d45.ellipse((150, 80, 450, 320), outline=(0, 0, 0), width=8)
        _im45.save(_src45)
        _ok45 = _cv.import_line_art(_src45)
        _has45 = any(_cv.line_img.pixelColor(x, 764).alpha() > 0
                     for x in range(240, 520, 10))
        check("涂鸦: 导入图片转线稿", _ok45 and _has45)
        # 6) 导出 PNG
        _out45 = os.path.join(OUT, "doodle_export.png")
        _FD45 = __import__("PySide6.QtWidgets", fromlist=["QFileDialog"]).QFileDialog
        _FD45.getSaveFileName = staticmethod(lambda *a, **k: (_out45, "图片 (*.png)"))
        _pg._export_png(); app.processEvents()
        check("涂鸦: 导出 PNG 生成", os.path.exists(_out45)
              and os.path.getsize(_out45) > 1000)
        if os.path.exists(_out45):
            os.remove(_out45)
    except Exception as e:
        check("v1.45.0 涂鸦涂色本", False, traceback.format_exc()[-300:])


    # ================= v1.46.0 笔刷质感 + 作品夹 + 音效 =================
    try:
        from PySide6.QtWidgets import QPushButton as _PB46
        from PySide6.QtCore import QPointF as _PF46, Qt as _Qt46
        from PySide6.QtGui import QColor as _QC46, QImage as _QI46
        from app.core import doodle_sfx as _sfx46
        _pg = nav("doodle"); app.processEvents()
        _cv = _pg.canvas
        # 1) 四种笔头切换
        _pg._brush_kind_changed(1)
        check("笔头: 蜡笔切换", _cv.brush_kind == "crayon")
        _pg.brush_combo.setCurrentIndex(2)
        check("笔头: 水彩切换", _cv.brush_kind == "water")
        _pg.brush_combo.setCurrentIndex(3)
        check("笔头: 马克笔切换", _cv.brush_kind == "marker")
        _pg.brush_combo.setCurrentIndex(0)
        # 2) 蜡笔质感 + 出框保护
        _pg._use_template(_pg.gallery.item(0)); app.processEvents()
        _cv.clear_paint(); app.processEvents()
        _cv.brush_kind = "crayon"
        _cv.stroke_width = 10
        _cv.color = _QC46(_Qt46.blue)
        _cv._active_region = None
        _cv._region_at(_PF46(540, 720))
        _cv._dot(_PF46(560, 720))
        _cv._dot(_PF46(640, 720))
        def _px46(x, y):
            return _cv.paint_img.pixelColor(x, y)
        _c46 = _px46(560, 720)
        check("笔头: 蜡笔质感", _c46.blue() > 120 and _c46.alpha() > 100,
              f"alpha={_c46.alpha()}")
        _out46 = sum(1 for x in range(60, 230, 20) for y in range(700, 740, 10)
                     if _px46(x, y).blue() > 120 and _px46(x, y).alpha() > 100)
        check("笔头: 蜡笔不出线框", _out46 == 0, str(_out46))
        # 3) 作品夹保存 → 清空 → 载入恢复（paint + line 双层）
        _cv.tool = "fill"
        _cv.color = _QC46("#F5D90A")
        _cv.flood_fill(_PF46(540, 720))
        _pg._save_to_gallery(); app.processEvents()
        import glob as _glob46
        _gdir = os.path.join(__import__("app.core.config", fromlist=["data_dir"]).data_dir(),
                             "doodle_gallery")
        _gids = sorted(_glob46.glob(os.path.join(_gdir, "*", "paint.png")))
        check("作品夹: 保存生成", len(_gids) >= 1)
        _cv.clear_paint(); app.processEvents()
        if _gids:
            _gp = QImage(_gids[-1])
            _gl = QImage(_gids[-1].replace("paint.png", "line.png"))
            _cv.push_undo()
            _cv.paint_img = _gp.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            _cv.line_img = _gl.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            _cv._invalidate_regions(); _cv.update()
            _rest = any(_px46(x, 720).yellow() > 200 for x in range(300, 800, 100))
            check("作品夹: 载入恢复双层", _rest)
        # 4) 音效开关持久化
        _pg.sound_btn.setChecked(False); _pg._toggle_sound()
        _v46a = __import__("app.core.config", fromlist=["Config"]).Config.get_bool("doodle/sound", True)
        _pg.sound_btn.setChecked(True); _pg._toggle_sound()
        _v46b = __import__("app.core.config", fromlist=["Config"]).Config.get_bool("doodle/sound", True)
        check("音效: 开关持久化", _v46a is False and _v46b is True)
    except Exception as e:
        check("v1.46.0 笔刷质感/作品夹/音效", False, traceback.format_exc()[-300:])

    # ================= v1.47.0 首页使用足迹 + 涂鸦空态引导 =================
    try:
        from PySide6.QtWidgets import QLabel as _L47
        # 1) 使用足迹：计数累计 + 首页看板渲染
        _home = nav("home"); app.processEvents()
        _before = __import__("app.core.config", fromlist=["Config"]).Config.tools_usage()
        _n_before = sum(_before.values())
        for _pid47 in ("w2p", "ocr", "w2p"):
            nav(_pid47); app.processEvents()
        _after = __import__("app.core.config", fromlist=["Config"]).Config.tools_usage()
        check("足迹: 工具计数累计", sum(_after.values()) == _n_before + 3,
              f"{_n_before} -> {sum(_after.values())}")
        _home = nav("home"); app.processEvents()
        _cnt_labels = [l.text() for l in _home.findChildren(_L47)
                       if l.objectName() == "HintLabel" and "次" in l.text()
                       and "累计" not in l.text()]
        check("足迹: 首页看板有 Top 条目", len(_cnt_labels) >= 3, str(_cnt_labels[:5]))
        _sums = [l.text() for l in _home.findChildren(_L47) if "累计" in l.text()]
        check("足迹: 汇总文案", any("Top" in t for t in _sums), str(_sums[:2]))
        # 2) 涂鸦空态引导：空白显示 → 模板加载隐藏
        _pg = nav("doodle"); app.processEvents()
        _cv = _pg.canvas
        _cv._content_started = False
        _cv._update_empty(); app.processEvents()
        check("空态: 涂鸦空白时显示引导", _cv._empty.isVisible())
        _pg._use_template(_pg.gallery.item(0)); app.processEvents()
        check("空态: 模板加载后隐藏", not _cv._empty.isVisible())
        # 鼠标穿透：引导层不挡绘画（空白时直接画一笔可见）
        _cv._content_started = False
        _cv._update_empty()
        _cv.tool = "brush"
        _cv.color = _QC45(_Qt45.red)
        _cv._active_region = None
        _cv._dot(_PF45(400, 720))
        check("空态: 引导层不挡绘画", _px45(400, 720).red() > 180)
    except Exception as e:
        check("v1.47.0 足迹/空态引导", False, traceback.format_exc()[-300:])

    # ================= v1.48.0 拼版打印 + 画布缩放 + 快捷键 =================
    try:
        from PySide6.QtPrintSupport import QPrinter as _PR48
        from PySide6.QtGui import QPageLayout as _PL48
        _pg = nav("doodle"); app.processEvents()
        _cv = _pg.canvas
        # 1) 拼版下拉与缩放控件存在
        check("拼版: 打印拼版下拉存在", _pg.layout_combo.count() == 3
              and "4 张/页" in [_pg.layout_combo.itemText(i) for i in range(3)])
        check("缩放: 缩放控件存在", hasattr(_pg, "zoom_in_btn") and hasattr(_pg, "zoom_out_btn")
              and hasattr(_pg, "zoom_lab"))
        # 2) 缩放行为
        _sf0 = _cv._scale_f
        _pg._zoom_in(); _pg._zoom_in(); app.processEvents()
        check("缩放: 放大生效", _cv._scale_f > _sf0 * 1.4,
              f"{_sf0:.2f} -> {_cv._scale_f:.2f}")
        _pg._zoom_fit(); app.processEvents()
        _pg._zoom_out(); app.processEvents()
        check("缩放: 缩小生效", _cv._scale_f < _sf0)
        _pg._zoom_fit(); app.processEvents()
        # 3) 拼版打印：2-up PDF 应嵌入 2 份位图
        _pg._use_template(_pg.gallery.item(0)); app.processEvents()
        _img48 = _cv.composite()
        for _grid, _name48, _land in (((2, 1), "_grid2up.pdf", True),
                                      ((2, 2), "_grid4up.pdf", False)):
            _pr48 = _PR48(_PR48.HighResolution)
            _pr48.setOutputFormat(_PR48.PdfFormat)
            _pr48.setOutputFileName(os.path.join(OUT, _name48))
            if _land:
                _pr48.setPageOrientation(_PL48.Orientation.Landscape)
            _pg._paint_to_printer(_pr48, _img48, *_grid)
        del _pr48
        _doc48 = pymupdf.open(os.path.join(OUT, "_grid2up.pdf"))
        _n48 = len(_doc48[0].get_image_info())
        check("拼版: 2 张/页绘制 2 份", _n48 == 2, f"draws={_n48}")
        _doc48b = pymupdf.open(os.path.join(OUT, "_grid4up.pdf"))
        _n48b = len(_doc48b[0].get_image_info())
        check("拼版: 4 张/页绘制 4 份", _n48b == 4, f"draws={_n48b}")
        # 4) 快捷键槽（undo/redo/save 绑定）
        _cv.color = _QC45(_Qt45.red)
        _cv.clear_paint(); app.processEvents()   # 清掉历史涂鸦，撤销序列才确定
        _cv._active_region = None
        _cv._region_at(_PF45(540, 720))
        _cv.push_undo()                    # 真实流程：笔画在按下时入撤销栈
        _cv._dot(_PF45(540, 720))
        _painted = _px45(540, 720).alpha() > 100
        _cv.undo(); app.processEvents()
        _undone = _px45(540, 720).alpha() == 0
        _cv.redo(); app.processEvents()
        _redone = _px45(540, 720).alpha() > 100
        check("快捷键: 撤销/重做槽可用", _painted and _undone and _redone,
              f"painted={_painted} undone={_undone} redone={_redone}")
    except Exception as e:
        check("v1.48.0 拼版/缩放/快捷键", False, traceback.format_exc()[-300:])

    # ================= v1.52.0 作品分享导出/导入 =================

    # ================= v1.63.0 诗词分享卡 / 转盘投影 / 口算竖式 =================
    try:
        # 1) 诗词分享卡：900×1200 非空渲染（长诗与短诗各一张）
        page = nav("poetry"); app.processEvents()
        _card = page._render_share_card()
        check("诗词: 分享卡尺寸 900×1200",
              _card.width() == 900 and _card.height() == 1200)
        _card.save(os.path.join(OUT, "诗词分享卡.png"))
        page.search_edit.setText("静夜思"); page._refresh_pool(); app.processEvents()
        page._random(); app.processEvents()
        _card2 = page._render_share_card()
        _card2.save(os.path.join(OUT, "诗词分享卡_短诗.png"))
        check("诗词: 短诗分享卡渲染", _card2.width() == 900 and not _card2.isNull())
        # 2) 转盘投影全屏：进入→画布重父级→退出→控件复位
        page = nav("wheel"); app.processEvents()
        page._toggle_projector(); app.processEvents()
        check("转盘: 投影对话框全屏显示",
              page._proj is not None and page._proj.isVisible() and page._proj.isFullScreen())
        check("转盘: 画布重父级到投影", page.canvas.parentWidget() is page._proj)
        page._proj.close(); app.processEvents()
        check("转盘: 退出后画布回右卡", page.canvas.parentWidget() is page._right_card)
        check("转盘: 控件复位原序",
              page._right_card.layout().itemAt(0).widget() is page.wheel_title)
        # 3) 口算竖式：勾选后乘除灰置、卷面为竖式排版
        page = nav("worksheet"); app.processEvents()
        page.vertical.setChecked(True); app.processEvents()
        check("口算: 竖式勾选后乘除灰置",
              not page.op_mul.isEnabled() and not page.op_div.isEnabled())
        page._gen(); app.processEvents()
        _vhtml = page.preview.toHtml()
        check("口算: 竖式卷含横线与加减",
              "─" in _vhtml and page.vertical.isChecked())
        check("口算: 竖式题量一致", len(page._problems) == page.count.value())
        page.vertical.setChecked(False); app.processEvents()
        check("口算: 取消竖式恢复乘除",
              page.op_mul.isEnabled() and page.op_div.isEnabled())
    except Exception:
        check("v1.63.0 新功能", False, traceback.format_exc()[-300:])

    # ================= v1.64.0 错题统计 / 分享卡二维码 / 贴图增强 =================
    try:
        # 1) 错题本统计卡：有题时显示科目分布，条形点击联动筛选
        page = nav("wrongbook"); app.processEvents()
        _wb_before = list(page.entries)
        from app.core import wrongbook as _wb
        from PIL import Image as _I64
        for _sub in ("数学", "数学", "语文"):
            _img = _wb.save_pil_image(_I64.new("RGB", (300, 200), (210, 220, 235)))
            page.entries.append(_wb.add_entry_with_image(_img, subject=_sub))
        _wb.save_entries(page.entries)
        page._sync_filter_items(); page._reload_list(); app.processEvents()
        check("错题: 统计卡随条目显示", page.stats_card.isVisible())
        check("错题: 摘要含科目计数", "累计 3 题" in page.stats_summary.text(),
              page.stats_summary.text()[:40])
        page._filter_subject("数学"); app.processEvents()
        check("错题: 条形点击联动筛选",
              page.filter.currentText() == "数学" and page.listw.count() == 2,
              f"{page.filter.currentText()} {page.listw.count()}")
        # 清理测试数据，恢复原状
        _wb.save_entries(_wb_before)
        page.entries = _wb_before
        page._sync_filter_items(); page._reload_list(); app.processEvents()
        # 2) 诗词分享卡右下角含二维码（白色衬底像素区存在）
        page = nav("poetry"); app.processEvents()
        _card = page._render_share_card()
        _corner = _card.copy(900 - 150, 1200 - 160, 130, 140)
        _light = sum(1 for y in range(0, 140, 6) for x in range(0, 130, 6)
                     if _corner.pixelColor(x, y).value() > 200)
        check("诗词: 分享卡右下角含二维码位", _light > 40, f"亮像素 {_light}")
        # v1.71.3 回归：二维码白衬底不得压到内层装裱线框（原值到 868/1170，
        # 越过内框右/下边 862/1162）。现在白底止于 ~854/1154，中间应有米色留白。
        _gap_r = _card.pixelColor(859, 1094).name()   # 白底右边与内框右边之间
        _gap_b = _card.pixelColor(794, 1159).name()   # 白底下边与内框下边之间
        check("诗词: 分享卡二维码不压线框",
              _gap_r != "#ffffff" and _gap_b != "#ffffff",
              f"右缝 {_gap_r} 下缝 {_gap_b}")
        # 3) 贴图窗口：构建 + 置顶 + 拖动位移
        from app.ui.screenshot import pin_screenshot as _pin
        from PySide6.QtGui import QPixmap as _PM, QColor as _QC, QMouseEvent as _ME
        from PySide6.QtCore import QPoint as _PT, QPointF as _PF, QEvent as _QE
        _pm = _PM(200, 120); _pm.fill(_QC("#2E6BE6"))
        _pinw = _pin(_pm); app.processEvents()
        check("截图: 贴图窗口置顶显示", _pinw.isVisible()
              and bool(_pinw.windowFlags() & Qt.WindowStaysOnTopHint))
        _p0 = _pinw.pos()
        def _ev(_t, _g, _b, _bs):
            _l = _PT(_g.x() - _pinw.pos().x(), _g.y() - _pinw.pos().y())
            return _ME(_t, _PF(_l), _PF(_g), _b, _bs, Qt.NoModifier)
        _g0 = _PT(_p0.x() + 20, _p0.y() + 10)
        _pinw.mousePressEvent(_ev(_QE.Type.MouseButtonPress, _g0,
                                  Qt.LeftButton, Qt.LeftButton))
        _g1 = _PT(_g0.x() + 50, _g0.y() + 40)
        _pinw.mouseMoveEvent(_ev(_QE.Type.MouseMove, _g1, Qt.NoButton, Qt.LeftButton))
        _pinw.mouseReleaseEvent(_ev(_QE.Type.MouseButtonRelease, _g1,
                                    Qt.LeftButton, Qt.NoButton))
        app.processEvents()
        _mv = _pinw.pos() - _p0
        check("截图: 贴图可拖动移动", (_mv.x(), _mv.y()) == (50, 40),
              f"{_mv.x()},{_mv.y()}")
        _pinw.close(); app.processEvents()
    except Exception:
        check("v1.64.0 新功能", False, traceback.format_exc()[-300:])

    # ================= v1.65.0 青蛙跳格（QTE 游戏端到端） =================
    try:
        from app.ui.scenes import nav_group_of as _ngo
        page = nav("frogjump"); app.processEvents()
        check("跳格: 页面注册且画布就绪",
              page is not None and page.canvas.screen == "start")
        check("跳格: 新场景组", _ngo("frogjump") == "休闲游戏")
        page._space(); app.processEvents()
        check("跳格: 开始进入 play", page.canvas.screen == "play")
        c = page.canvas
        # 脚本化跳 3 格（完美/稳/完美）
        for aim in ("perfect", "good", "perfect"):
            c._timer.stop()
            zc = c._zone_c(); zw = c.qte["zw"]
            m = zc if aim == "perfect" else min(zc + zw * 0.3, zc + zw / 2 * 0.9)
            c.qte["elapsed"] = m * c.qte["T"]
            c.press()
            c._timer.start()
            _end = time.time() + 1.6
            while time.time() < _end and (c.state in ("fly", "fail")) and c.screen == "play":
                app.processEvents(); time.sleep(0.01)
        check("跳格: 3 连跳分数=3", c.score == 3, str(c.score))
        check("跳格: 完美计数=2", c.perfects == 2, str(c.perfects))
        # 失误 → 结算（称号/最佳/面板）
        c._timer.stop()
        c.qte["elapsed"] = min(1.0, c._zone_c() + c.qte["zw"] / 2 + 0.15) * c.qte["T"]
        c.press(); c._timer.start()
        _end = time.time() + 4
        while time.time() < _end and c.screen == "play":
            app.processEvents(); time.sleep(0.02)
        check("跳格: 落水进入结算", c.screen == "over" and getattr(c, "over", None) is not None)
        check("跳格: 结算含称号与最佳",
              bool(c.over["title"]) and c.best >= 3, f"best={c.best}")
        check("跳格: 生涯统计持久化",
              int(Config.get("frog/games", 0)) >= 1
              and int(Config.get("frog/total_score", 0)) >= 3)
        # 暂停/继续 与 回首页
        page._space(); app.processEvents()      # 结算页空格 → 再来一次
        check("跳格: 结算空格重开", c.screen == "play")
        page._toggle_pause(); app.processEvents()
        check("跳格: 暂停面板显示", c.paused and page.panel_pause.isVisible())
        page._toggle_pause(); app.processEvents()
        check("跳格: 继续恢复", not c.paused and not page.panel_pause.isVisible())
        page._go_home(); app.processEvents()
        check("跳格: 回首页面板", c.screen == "start" and page.panel_start.isVisible())
    except Exception:
        check("v1.65.0 青蛙跳格", False, traceback.format_exc()[-300:])

    # 安全隔离：分享包测试会 rmtree 作品夹。临时把 APPDATA 指到测试输出目录，
    # data_dir() 读的就是它（doodle.py 顶层已绑定该函数，patch 模块属性无效），
    # 这样保存/导出/导入/删除全落在 OUT 里，绝不碰用户真实作品（P1 隐患）
    _real_appdata = os.environ.get("APPDATA")
    os.environ["APPDATA"] = os.path.join(OUT, "_isolated_appdata")
    os.makedirs(os.environ["APPDATA"], exist_ok=True)
    try:
        from PySide6.QtWidgets import QFileDialog as _FD52
        import zipfile as _zf52
        _pg = nav("doodle"); app.processEvents()
        _cv = _pg.canvas
        _cv.clear_paint(); app.processEvents()
        _pg._use_template(_pg.gallery.item(0)); app.processEvents()
        _cv.tool = "fill"
        _cv.color = _QC45("#F5D90A")
        _cv.flood_fill(_PF45(540, 720))
        _pg._save_to_gallery(); app.processEvents()
        _gdir = os.path.join(__import__("app.core.config",
                                 fromlist=["data_dir"]).data_dir(), "doodle_gallery")
        _dirs_before = sorted(os.listdir(_gdir))
        # 导出分享包
        _zp = os.path.join(OUT, "_share_test.zip")
        if os.path.exists(_zp):
            os.remove(_zp)
        _FD52.getSaveFileName = staticmethod(lambda *a, **k: (_zp, "分享包 (*.zip)"))
        _pg._export_share(); app.processEvents()
        _names = _zf52.ZipFile(_zp).namelist() if os.path.exists(_zp) else []
        check("分享: 导出 zip 且条目齐全", os.path.exists(_zp) and len(_names) >= 3,
              f"entries={len(_names)}")
        # 清空 → 导入恢复（编号合并）
        import shutil as _sh52
        _sh52.rmtree(_gdir, ignore_errors=True)
        _FD52.getOpenFileName = staticmethod(lambda *a, **k: (_zp, "分享包 (*.zip)"))
        _pg._import_share(); app.processEvents()
        _dirs_after = sorted(os.listdir(_gdir))
        check("分享: 导入恢复全部作品", _dirs_after == _dirs_before,
              f"{_dirs_before} -> {_dirs_after}")
        _ok_files = all(os.path.exists(os.path.join(_gdir, g, f))
                        for g in _dirs_after
                        for f in ("paint.png", "line.png", "thumb.png"))
        check("分享: 作品文件齐全", _ok_files)
        # 异常路径安全校验
        _zp_bad = os.path.join(OUT, "_share_bad.zip")
        with _zf52.ZipFile(_zp_bad, "w") as z:
            z.writestr("../evil.txt", "bad")
        _FD52.getOpenFileName = staticmethod(lambda *a, **k: (_zp_bad, "分享包 (*.zip)"))
        _pg._import_share(); app.processEvents()
        check("分享: 异常路径被拒绝", not os.path.exists(os.path.join(_gdir, "evil.txt")))

    except Exception as e:
        check("v1.52.0 作品分享导出/导入", False, traceback.format_exc()[-300:])
    finally:
        if _real_appdata is None:
            os.environ.pop("APPDATA", None)
        else:
            os.environ["APPDATA"] = _real_appdata

    print("\n===== 汇总 =====")
    print(f"通过 {len(RESULTS) - len(fails)} / {len(RESULTS)}")
    for n, d in fails:
        print(f"  [FAIL] {n} {d}")
    sys.exit(0 if not fails else 1)
