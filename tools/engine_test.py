# -*- coding: utf-8 -*-
"""转换引擎自测：生成样本文件，验证各转换链路。用法：
   python tools/engine_test.py [输出目录]"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "engine_out")
os.makedirs(OUT, exist_ok=True)


def make_sample_docx(path):
    from docx import Document
    doc = Document()
    doc.add_heading("项目周报", level=1)
    doc.add_paragraph("这是测试文档第一段，包含中文与 English mixed text。")
    doc.add_paragraph("第二段：验证转换引擎的段落与样式处理。")
    t = doc.add_table(rows=2, cols=3)
    for j, h in enumerate(("任务", "负责人", "状态")):
        t.rows[0].cells[j].text = h
    for j, v in enumerate(("文档工具开发", "张三", "进行中")):
        t.rows[1].cells[j].text = v
    doc.save(path)


def make_sample_pdf(path):
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 100), "PDF to Word Test", fontsize=20)
    page.insert_text((72, 140), "第一页：测试中文内容转换效果。", fontsize=12)
    page.insert_text((72, 160), "The quick brown fox jumps over the lazy dog.", fontsize=12)
    page2 = doc.new_page()
    page2.insert_text((72, 100), "Page 2 content here.", fontsize=12)
    doc.save(path)
    doc.close()


def check(name, fn):
    try:
        out = fn()
        size = 0
        if isinstance(out, str):
            size = os.path.getsize(out) if os.path.exists(out) else -1
        elif isinstance(out, (list, tuple)) and out:
            first = out[0]
            size = os.path.getsize(first) if os.path.exists(first) else -1
        print(f"[PASS] {name} -> {out} ({size} bytes)")
        return True
    except Exception as e:
        import traceback
        print(f"[FAIL] {name}: {type(e).__name__}: {e}")
        traceback.print_exc()
        return False


def main():
    results = []
    from app.core import converters

    docx = os.path.join(OUT, "样本.docx")
    pdf = os.path.join(OUT, "样本.pdf")
    img = os.path.join(OUT, "样本.png")
    make_sample_docx(docx)
    make_sample_pdf(pdf)

    from PIL import Image
    Image.new("RGB", (800, 600), (66, 133, 244)).save(img)

    print(f"Word→PDF 引擎探测：{converters.detect_word_engine()}")
    results.append(check("word_to_pdf", lambda: converters.word_to_pdf(docx, OUT)))
    results.append(check("pdf_to_word", lambda: converters.pdf_to_word(pdf, OUT)))
    results.append(check("pdf_merge", lambda: converters.pdf_merge([pdf, pdf], os.path.join(OUT, "合并.pdf"))))
    results.append(check("pdf_split", lambda: converters.pdf_split(pdf, OUT, "every", "1")[0]))
    results.append(check("pdf_to_images", lambda: converters.pdf_to_images(pdf, OUT, 120, "png")[0]))
    results.append(check("convert_image", lambda: converters.convert_image(img, OUT, "jpg", 85, 400)))
    results.append(check("convert_image_webp", lambda: converters.convert_image(img, OUT, "webp", 85)))
    results.append(check("images_to_pdf", lambda: converters.images_to_pdf([img, img], os.path.join(OUT, "图片合集.pdf"))))

    ok = sum(results)
    print(f"\n=== {ok}/{len(results)} 通过 ===")
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
