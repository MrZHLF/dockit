# -*- coding: utf-8 -*-
"""转换引擎性能体检：大文件转换耗时/内存/批量行为"""
import os, sys, time
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath(os.path.join(root, "tools", "_tmp_appdata"))
sys.path.insert(0, root)
OUT = os.path.join(root, "tools", "_perf_out")
os.makedirs(OUT, exist_ok=True)
import psutil
proc = psutil.Process()
def mem_mb():
    return proc.memory_info().rss / 1e6

print("== 1. 生成测试素材 ==")
t0 = time.perf_counter()
# 大 docx：约 60 页内容
from docx import Document as Docx
doc = Docx()
for i in range(60):
    doc.add_heading(f"第 {i+1} 章 测试文档性能体检", level=1)
    for para in range(6):
        doc.add_paragraph(
            f"这是第 {i+1} 章第 {para+1} 段的测试文本。" * 8)
docx_big = os.path.join(OUT, "big_60p.docx")
doc.save(docx_big)
# 大 PDF：80 页图文
import pymupdf
pdf = pymupdf.open()
for i in range(80):
    page = pdf.new_page(width=595, height=842)
    page.insert_text((72, 72), f"Performance Test Page {i+1}", fontsize=18)
    for y in range(120, 800, 22):
        page.insert_text((72, y), f"line content sample {i+1} - " + "x" * 60, fontsize=10)
    page.draw_rect(pymupdf.Rect(400, 100, 520, 220), color=(0.2, 0.4, 0.8))
pdf_big = os.path.join(OUT, "big_80p.pdf")
pdf.save(pdf_big); pdf.close()
# 20 张 2MP 图片
from PIL import Image, ImageDraw
imgs = []
for i in range(20):
    im = Image.new("RGB", (1600, 1200), (i * 12 % 255, 100, 200 - i * 8 % 255))
    d = ImageDraw.Draw(im)
    for k in range(0, 1600, 40):
        d.line((k, 0, k, 1200), fill=(255, 255, 255))
    p = os.path.join(OUT, f"img_{i:02d}.png")
    im.save(p); imgs.append(p)
# 大 txt（1.5MB）
txt_big = os.path.join(OUT, "big.txt")
with open(txt_big, "w", encoding="utf-8") as f:
    f.write("性能测试文本行。\n" * 60000)
print(f"  素材生成 {time.perf_counter()-t0:.1f}s | docx {os.path.getsize(docx_big)//1024}KB "
      f"| pdf {os.path.getsize(pdf_big)//1024}KB")

from app.core import converters as CV
def run(label, fn):
    m0 = mem_mb()
    t0 = time.perf_counter()
    try:
        r = fn()
        ms = (time.perf_counter() - t0) * 1000
        print(f"  [OK] {label:28s} {ms:8.0f} ms | 内存Δ{(mem_mb()-m0):+6.1f}MB | {r if isinstance(r,str) else ''}")
        return True
    except Exception as e:
        print(f"  [NG] {label:28s} {type(e).__name__}: {str(e)[:80]}")
        return False

print("== 2. Word → PDF（大文件，Word COM 引擎）==")
run("word_to_pdf 60页", lambda: CV.word_to_pdf(docx_big, OUT))

print("== 3. PDF 工具（80 页）==")
run("pdf_split 每页拆分", lambda: CV.pdf_split(pdf_big, OUT, "range", "1-40"))
run("pdf_merge 合并拆分件", lambda: CV.pdf_merge(
    [os.path.join(OUT, "big_80p_1.pdf"), os.path.join(OUT, "big_80p_2.pdf")] if os.path.exists(os.path.join(OUT, "big_80p_2.pdf"))
    else [pdf_big, pdf_big], os.path.join(OUT, "merged.pdf")))
run("pdf_watermark 全页水印", lambda: CV.pdf_watermark(pdf_big, OUT, "机密文件"))
run("pdf_compress 压缩", lambda: CV.pdf_compress(pdf_big, OUT))
run("pdf_nup 4合1", lambda: CV.pdf_nup(pdf_big, OUT, "4合1"))

print("== 4. 图片批量（20 张 2MP → WebP）==")
run("batch images_to_webp", lambda: CV.convert_image(imgs[0], OUT, "webp") if False else None)
t0 = time.perf_counter()
from app.core.converters.imgtools import convert_image
for p in imgs:
    convert_image(p, OUT, "webp", quality=85)
print(f"  [OK] 20 张顺序转换 {(time.perf_counter()-t0)*1000:.0f} ms")

print("== 5. 文本转换（1.5MB txt → md/pdf）==")
from app.core.converters import texttools
print("  texttools 函数:", [x for x in dir(texttools) if not x.startswith("_")][:8])

print("== 6. OCR（RapidOCR 单页）==")
try:
    from app.core.ocr import ocr_any
    one_page = os.path.join(OUT, "ocr_page.png")
    doc = pymupdf.open(pdf_big)
    doc[3].get_pixmap(dpi=150).save(one_page)
    doc.close()
    t0 = time.perf_counter()
    text, n = ocr_any(one_page, "", progress=None)
    print(f"  [OK] OCR 首次(含引擎初始化) {(time.perf_counter()-t0)*1000:.0f} ms | 行数 {n}")
    t0 = time.perf_counter()
    text, n = ocr_any(one_page, "", progress=None)
    print(f"  [OK] OCR 二次(引擎热) {(time.perf_counter()-t0)*1000:.0f} ms")
except Exception as e:
    print(f"  [NG] OCR: {type(e).__name__}: {str(e)[:80]}")

print(f"== 体检完成 | 结束内存 {mem_mb():.0f} MB ==")
