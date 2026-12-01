# -*- coding: utf-8 -*-
"""UI 级复现：转换失败/成功后按钮是否恢复、图片工具各标签真实转换结果"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ui_out")
os.makedirs(OUT, exist_ok=True)


def pump(app, page, timeout=60):
    """泵事件直到 worker 结束或超时，返回是否在超时前结束"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        app.processEvents()
        w = getattr(page, "worker", None) or getattr(page, "_worker", None)
        if w is None or not w.isRunning():
            app.processEvents()
            return True
        time.sleep(0.02)
    return False


def main():
    from PySide6.QtWidgets import QApplication
    app = QApplication([])
    from app.ui.theme import ThemeManager
    ThemeManager.instance().mode = "light"
    ThemeManager.instance().apply(app)

    results = []

    def check(name, ok, detail=""):
        results.append((name, ok, detail))
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")

    # ---------- 1. Word 转 PDF：成功 + 失败混合 ----------
    from app.ui.pages.convert import WordToPdfPage
    page = WordToPdfPage()
    page.resize(1200, 800)
    page.show()
    app.processEvents()

    good = os.path.join(OUT, "好文档.docx")
    bad = os.path.join(OUT, "坏文档.docx")
    from docx import Document
    _d = Document()
    _d.add_paragraph("内容")
    _d.save(good)
    with open(bad, "wb") as f:
        f.write(b"this is not a real docx")

    page.drop.add_paths([good, bad])
    page._on_run()
    finished = pump(app, page, 90)
    check("Word转PDF: worker 结束", finished)
    check("Word转PDF: 失败后按钮恢复可用", page.run_btn.isEnabled(),
          f"enabled={page.run_btn.isEnabled()} busy={page.busy.isVisible()}")
    ok_row = page.drop.list.itemWidget(page.drop.list.item(0))
    bad_row = page.drop.list.itemWidget(page.drop.list.item(1))
    print("   好文档状态:", ok_row.status if ok_row else "?",
          "| 坏文档状态:", bad_row.status if bad_row else "?")
    page.hide()

    # ---------- 2. 图片工具：格式转换（正常 + 损坏图片混合） ----------
    from app.ui.pages.images import ImagesPage
    img_page = ImagesPage()
    img_page.resize(1200, 800)
    img_page.show()
    app.processEvents()
    img_page.tabs.setCurrentIndex(0)
    app.processEvents()

    good_png = os.path.join(OUT, "好图.png")
    bad_png = os.path.join(OUT, "坏图.png")
    from PIL import Image
    Image.new("RGB", (400, 300), (66, 133, 244)).save(good_png)
    with open(bad_png, "wb") as f:
        f.write(b"not an image")

    img_page.img_drop.add_paths([good_png, bad_png])
    img_page._run()
    finished = pump(app, img_page, 60)
    check("图片格式转换: worker 结束", finished)
    check("图片格式转换: 结束后按钮恢复可用", img_page.run_btn.isEnabled(),
          f"enabled={img_page.run_btn.isEnabled()} busy={img_page.busy.isVisible()}")
    r0 = img_page.img_drop.list.itemWidget(img_page.img_drop.list.item(0))
    r1 = img_page.img_drop.list.itemWidget(img_page.img_drop.list.item(1))
    print("   好图状态:", r0.status if r0 else "?", "| 坏图状态:", r1.status if r1 else "?")

    # ---------- 3. 图片工具：图片合成 PDF ----------
    img_page.tabs.setCurrentIndex(1)
    app.processEvents()
    img_page.topdf_drop.add_paths([good_png, good_png])
    img_page.pdf_name.setText("")
    img_page._run()
    finished = pump(app, img_page, 60)
    check("图片合成PDF: 结束后按钮恢复", finished and img_page.run_btn.isEnabled(),
          f"enabled={img_page.run_btn.isEnabled()}")

    # ---------- 4. 图片工具：加水印（文字） ----------
    img_page.tabs.setCurrentIndex(3)
    app.processEvents()
    img_page.wm_drop.add_paths([good_png])
    img_page.wm_text.setText("测试水印")
    img_page._run()
    finished = pump(app, img_page, 60)
    check("图片加水印: 结束后按钮恢复", finished and img_page.run_btn.isEnabled(),
          f"enabled={img_page.run_btn.isEnabled()}")

    # ---------- 5. PDF 转 Word（真实小 PDF） ----------
    img_page.hide()
    from app.ui.pages.convert import PdfToWordPage
    p2w = PdfToWordPage()
    p2w.resize(1200, 800)
    p2w.show()
    app.processEvents()
    import pymupdf
    pdf = pymupdf.open()
    pg = pdf.new_page()
    pg.insert_text((72, 100), "hello pdf")
    pdf.save(os.path.join(OUT, "小文件.pdf"))
    pdf.close()
    broken_pdf = os.path.join(OUT, "坏.pdf")
    with open(broken_pdf, "wb") as f:
        f.write(b"broken pdf")
    p2w.drop.add_paths([os.path.join(OUT, "小文件.pdf"), broken_pdf])
    p2w._on_run()
    finished = pump(app, p2w, 120)
    check("PDF转Word: 结束后按钮恢复", finished and p2w.run_btn.isEnabled(),
          f"enabled={p2w.run_btn.isEnabled()}")
    p2w.hide()

    print("\n===== 汇总 =====")
    for name, ok, detail in results:
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")
    return 0 if all(ok for _, ok, _ in results) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        sys.exit(2)
