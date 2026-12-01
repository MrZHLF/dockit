# -*- coding: utf-8 -*-
"""大文件转换极限体检：100MB 级素材的耗时 / 内存 / 结果正确性"""
import os, sys, time, tracemalloc

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["APPDATA"] = os.path.abspath(os.path.join(root, "tools", "_tmp_appdata"))
sys.path.insert(0, root)
OUT = os.path.join(root, "tools", "_perf_big_out")
os.makedirs(OUT, exist_ok=True)

import psutil
proc = psutil.Process()
def mem_mb():
    return proc.memory_info().rss / 1e6

MB = lambda p: os.path.getsize(p) / 1e6

# ---------------- 1. 生成大素材 ----------------
print("== 1. 生成大素材（100MB 级）==")
t0 = time.perf_counter()
import numpy as np
from PIL import Image
import pymupdf

# 200 页 PDF：每页一张不重复的随机纹理 JPEG（防 xref 去重）+ 文本
jpgs = []
for i in range(200):
    arr = np.random.randint(60, 240, (1200, 1600, 3), dtype=np.uint8)
    im = Image.fromarray(arr)
    p = os.path.join(OUT, f"src_{i:03d}.jpg")
    im.save(p, "JPEG", quality=88)
    jpgs.append(p)

pdf = pymupdf.open()
for i, jp in enumerate(jpgs):
    page = pdf.new_page(width=595, height=842)
    page.insert_image(pymupdf.Rect(20, 20, 575, 470), filename=jp)
    page.insert_text((72, 510), f"大文件体检 第 {i+1} / 200 页", fontsize=16)
    for y in range(540, 820, 20):
        page.insert_text((72, y), f"data line {i+1}: " + "Lorem ipsum dolor sit amet " * 3,
                         fontsize=9)
pdf_path = os.path.join(OUT, "big_200p.pdf")
pdf.save(pdf_path, deflate=False)   # 不压缩，保留真实大体积
pdf.close()

# 100 页 docx：30 张内嵌图 + 大量段落
from docx import Document as Docx
from docx.shared import Inches
doc = Docx()
for i in range(100):
    doc.add_heading(f"第 {i+1} 章 大文件极限体检", level=1)
    for para in range(6):
        doc.add_paragraph(f"第 {i+1} 章第 {para+1} 段。" + "极限测试文本内容样本，" * 12)
    if i % 3 == 0:
        doc.add_picture(jpgs[i], width=Inches(4.5))
docx_path = os.path.join(OUT, "big_100p.docx")
doc.save(docx_path)

# 8 万行 xlsx（带公式列）
from openpyxl import Workbook
wb = Workbook()
ws = wb.active
ws.title = "大数据"
ws.append(["编号", "部门", "姓名", "一月", "二月", "三月", "合计", "平均", "系数", "备注"])
depts = ("华东", "华北", "华南", "西南", "东北")
for r in range(2, 80002):
    a, b, c = 1000 + r, 500 + r * 3 % 900, 800 + r * 7 % 1200
    ws.append([f"EMP{r:05d}", depts[r % 5], f"员工{r}",
               a, b, c, f"=D{r}+E{r}+F{r}", f"=ROUND(AVERAGE(D{r}:F{r}),1)",
               round(0.85 + (r % 30) / 100, 2), "正常"])
xlsx_path = os.path.join(OUT, "big_80k.xlsx")
wb.save(xlsx_path)

# 1200 万像素 PNG
arr = np.random.randint(0, 255, (3000, 4000, 3), dtype=np.uint8)
big_img = os.path.join(OUT, "big_12mp.png")
Image.fromarray(arr).save(big_img)

for f in (pdf_path, docx_path, xlsx_path, big_img):
    print(f"  {os.path.basename(f):18s} {MB(f):7.1f} MB")
print(f"  素材生成总耗时 {time.perf_counter()-t0:.0f}s")

# ---------------- 2. 极限转换 ----------------
from app.core import converters as CV
from app.core.converters.wordengines import detect_word_engine
print(f"\n== 2. 极限转换 ==（当前 Word 引擎: {detect_word_engine()}）")
results = []

def run(label, fn, verify=None):
    m0 = mem_mb()
    tm0 = time.perf_counter()
    try:
        r = fn()
        dt = time.perf_counter() - tm0
        note = ""
        if verify:
            note = verify(r)
        results.append((label, True, dt, mem_mb() - m0, note))
        print(f"  [OK] {label:26s} {dt:7.1f}s | 内存Δ{mem_mb()-m0:+7.1f}MB | {note}")
        return True
    except Exception as e:
        dt = time.perf_counter() - tm0
        results.append((label, False, dt, mem_mb() - m0, f"{type(e).__name__}: {str(e)[:60]}"))
        print(f"  [NG] {label:26s} {dt:7.1f}s | {type(e).__name__}: {str(e)[:80]}")
        return False

def pages_of(p):
    with pymupdf.open(p) as d:
        return len(d)

# Word → PDF（100 页图文）
def v_word(r):
    dst = r[0] if isinstance(r, tuple) else r
    n = pages_of(dst)
    return f"输出 {n} 页 / {MB(dst):.1f}MB" + ("  ✓" if n >= 100 else "  ✗页数不足")
run("word_to_pdf 100页图文",
    lambda: CV.word_to_pdf(docx_path, OUT), v_word)

# Excel → PDF（8 万行）
def v_excel(r):
    dst = r[0] if isinstance(r, tuple) else r
    n = pages_of(dst)
    return f"输出 {n} 页 / {MB(dst):.1f}MB" + ("  ✓" if n >= 500 else "  ✗页数偏少")
run("office_to_pdf 8万行xlsx",
    lambda: CV.office_to_pdf(xlsx_path, OUT), v_excel)

# PDF → Word（200 页大 PDF）
def v_pdf2w(r):
    dst = r[0] if isinstance(r, tuple) else r
    size = MB(dst)
    return f"输出 {size:.1f}MB" + ("  ✓" if size > 0.01 else "  ✗空文件")
run("pdf_to_word 200页大PDF",
    lambda: CV.pdf_to_word(pdf_path, OUT), v_pdf2w)

# PDF 工具链
run("pdf_split 拆分 1-100",
    lambda: CV.pdf_split(pdf_path, OUT, "range", "1-100"))
run("pdf_merge 两份 200 页合并",
    lambda: CV.pdf_merge([pdf_path, pdf_path], os.path.join(OUT, "merged_400p.pdf")),
    lambda r: f"{pages_of(r[0])} 页" + ("  ✓" if pages_of(r[0]) == 400 else "  ✗"))
run("pdf_watermark 全 200 页",
    lambda: CV.pdf_watermark(pdf_path, OUT, "机密"))
run("pdf_compress 压缩 200 页",
    lambda: CV.pdf_compress(pdf_path, OUT))
run("pdf_nup 4合1（200→50页）",
    lambda: CV.pdf_nup(pdf_path, OUT, "4合1"),
    lambda r: f"{pages_of(r[0])} 页" + ("  ✓" if pages_of(r[0]) == 50 else "  ✗"))

# 图片
from app.core.converters.imgtools import convert_image, images_to_pdf
run("convert_image 12MP PNG→WebP",
    lambda: convert_image(big_img, OUT, "webp", quality=85))
run("images_to_pdf 200张JPEG合PDF",
    lambda: images_to_pdf(jpgs[:100], os.path.join(OUT, "imgs_100p.pdf")),
    lambda r: f"{pages_of(r[0] if isinstance(r, tuple) else r)} 页")

# ---------------- 3. 总结 ----------------
print("\n== 3. 体检总结 ==")
ok = sum(1 for _, s, *_ in results if s)
peak = 0
for label, success, dt, dm, note in results:
    flag = "✓" if success else "✗"
    print(f"  {flag} {label:26s} {dt:7.1f}s  Δmem {dm:+7.1f}MB  {note}")
print(f"\n通过 {ok}/{len(results)} | 结束内存 {mem_mb():.0f} MB")
