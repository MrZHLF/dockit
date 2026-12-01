# -*- coding: utf-8 -*-
"""转换引擎自检：生成样本文件并走一遍核心转换链路。
命令行：python main.py --engine-test [输出目录]  或  DocKit.exe --engine-test"""
import os
import tempfile


def run(out_dir: str = "") -> tuple[int, str]:
    """返回 (通过数, 报告文本)"""
    out = out_dir or os.path.join(tempfile.gettempdir(), "dockit_selftest")
    os.makedirs(out, exist_ok=True)
    report = []

    from app.core import converters

    # 样本文件
    docx_path = os.path.join(out, "自检样本.docx")
    pdf_path = os.path.join(out, "自检样本.pdf")
    png_path = os.path.join(out, "自检样本.png")
    from docx import Document
    doc = Document()
    doc.add_heading("自检文档", level=1)
    doc.add_paragraph("转换引擎自检样本段落。")
    doc.save(docx_path)
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((72, 100), "DocKit engine self test", fontsize=16)
    page.insert_text((72, 140), "自检：中文内容转换。", fontsize=12)
    page2 = pdf.new_page()
    page2.insert_text((72, 100), "Page 2", fontsize=12)
    pdf.save(pdf_path)
    pdf.close()
    from PIL import Image
    Image.new("RGB", (600, 400), (66, 133, 244)).save(png_path)

    ok = 0

    def check(name, fn):
        nonlocal ok
        try:
            out_path = fn()
            if isinstance(out_path, tuple):
                out_path = out_path[0]
            target = out_path
            if isinstance(target, (list, tuple)) and target:
                target = target[0]
            if isinstance(target, str) and os.path.isdir(target):
                target = os.path.join(target, sorted(os.listdir(target))[0])
            if isinstance(target, str) and os.path.exists(target) and os.path.getsize(target) > 0:
                ok += 1
                report.append(f"[PASS] {name}")
            else:
                report.append(f"[FAIL] {name}: 输出为空")
        except Exception as e:
            report.append(f"[FAIL] {name}: {type(e).__name__}: {e}")

    check("Word→PDF", lambda: converters.word_to_pdf(docx_path, out))
    check("PDF→Word", lambda: converters.pdf_to_word(pdf_path, out))
    check("PDF合并", lambda: converters.pdf_merge([pdf_path, pdf_path], os.path.join(out, "合并.pdf")))
    check("PDF拆分", lambda: converters.pdf_split(pdf_path, out, "every", "1"))
    check("PDF删除页", lambda: converters.pdf_delete_pages(pdf_path, out, "1"))
    check("PDF加密", lambda: converters.pdf_encrypt(pdf_path, out, "test123"))
    check("PDF解密", lambda: converters.pdf_decrypt(os.path.join(out, "自检样本_已加密.pdf"), out, "test123"))
    check("PDF压缩", lambda: converters.pdf_compress(pdf_path, out))
    check("PDF→图片", lambda: converters.pdf_to_images(pdf_path, out, 96, "png"))
    check("PDF→文本", lambda: converters.pdf_to_text(pdf_path, out))
    check("Word→文本", lambda: converters.docx_to_text(docx_path, out))
    check("文本→PDF", lambda: _txt_to_pdf(converters, out))
    check("图片格式转换", lambda: converters.convert_image(png_path, out, "jpg", 85, 300))
    check("图片合成PDF", lambda: converters.images_to_pdf([png_path], os.path.join(out, "合成.pdf")))
    check("Excel→CSV", lambda: converters.excel_to_csv(_make_xlsx(out), out))
    check("CSV→Excel", lambda: converters.csv_to_excel(os.path.join(out, "自检样本_数据表.csv"), out, "rename"))
    check("批量重命名", lambda: _test_rename(out))
    check("SQL格式化", lambda: _test_format(out))
    check("简繁转换", lambda: _test_zh(out))
    check("中英文加空格", lambda: _test_pangu(out))
    check("图片加水印", lambda: _test_watermark(out, png_path))
    check("图片转Base64", lambda: _test_imgb64(out, png_path))
    check("OCR文字识别", lambda: _test_ocr(out))

    return ok, "\n".join(report) + f"\n=== {ok}/{len(report)} 通过 ==="


def _test_ocr(out):
    """OCR 端到端：合成中英混排图 → 识别校验（验证打包环境内模型可用）"""
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (520, 120), "white")
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 40)
    d.text((20, 35), "离线识别测试ABC123", font=f, fill="black")
    p = os.path.join(out, "ocr样本.png")
    img.save(p)
    from app.core.ocr import ocr_any
    text, _n = ocr_any(p)
    j = text.replace(" ", "")
    if "离线识别测试" in j and "ABC123" in j:
        return p
    raise RuntimeError(f"识别结果异常：{text[:60]}")


def _txt_to_pdf(converters, out):
    txt = os.path.join(out, "自检.txt")
    with open(txt, "w", encoding="utf-8") as f:
        f.write("第一段：自检文本转 PDF。\n\n第二段：中文排版测试。")
    return converters.txt_to_pdf(txt, out)


def _make_xlsx(out):
    from openpyxl import Workbook
    path = os.path.join(out, "自检样本_数据表.xlsx")
    wb = Workbook()
    ws = wb.active
    ws.append(["姓名", "部门"])
    ws.append(["张三", "技术部"])
    ws.append(["李四", "市场部"])
    wb.save(path)
    return path


def _test_rename(out):
    import os
    from app.core import converters
    a = os.path.join(out, "重命名测试A.txt")
    b = os.path.join(out, "重命名测试B.txt")
    for p in (a, b):
        with open(p, "w", encoding="utf-8") as f:
            f.write("x")
    # 清理上次运行的目标文件，避免冲突
    for stale in ("新_00.txt", "新_01.txt", "新_02.txt", "新_0.txt", "新_1.txt"):
        p = os.path.join(out, stale)
        if os.path.exists(p):
            os.remove(p)
    plan = batch_rename_plan([a, b])
    converters.apply_rename(plan)
    return plan[-1][1]


def batch_rename_plan(files):
    from app.core.converters import batch_rename
    return batch_rename(files, {"mode": "template", "prefix": "新_", "start": 1,
                                "digits": 2, "keep_name": False})


def _test_format(out):
    from app.core import devtools
    r = devtools.format_sql("select a,b from t where a=1", 2)
    if "FROM" not in r.upper():
        raise ValueError("SQL 格式化异常")
    return out


def _test_zh(out):
    from app.core import devtools
    devtools.zh_convert("简体转换测试", True)
    return out


def _test_pangu(out):
    from app.core import devtools
    devtools.pangu_spacing("中文English混排123测试")
    return out


def _test_watermark(out, png_path):
    from app.core import imagefx
    return imagefx.add_text_watermark(png_path, out, "水印测试", 28, "#808080", 35, "右下", "rename")


def _test_imgb64(out, png_path):
    from app.core import imagefx
    b64, _ = imagefx.image_to_base64(png_path, False)
    return imagefx.base64_to_image(b64, os.path.join(out, "b64还原.png"))
