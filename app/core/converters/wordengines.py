# -*- coding: utf-8 -*-
"""Word / Office 转换引擎与降级链。

Word→PDF 引擎优先级：
  1. Microsoft Word（COM，保真度最高，支持 docx/doc/docm/rtf）
  2. LibreOffice（soffice --headless）
  3. 内置离线引擎（mammoth docx→html + PyMuPDF Story 排版，基础样式）
Office→PDF：Excel/PowerPoint COM（需要本机安装 Microsoft Office）
"""
import os
import shutil
import subprocess
import sys

from .common import ComStartError, UserError, _norm, resolve_conflict

from .common import fitz   # 惰性代理（启动不加载 pymupdf）

# ---------------------------------------------------------------- 引擎探测

_soffice_cache = None
_word_ok_cache = None


def find_soffice() -> str | None:
    global _soffice_cache
    if _soffice_cache is not None:
        return _soffice_cache or None
    candidates = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
        shutil.which("soffice"),
    ]
    for c in candidates:
        if c and os.path.exists(c):
            _soffice_cache = c
            return c
    _soffice_cache = ""
    return None


def word_com_available() -> bool:
    """探测本机 Microsoft Word 是否可用（缓存结果）"""
    global _word_ok_cache
    if _word_ok_cache is not None:
        return _word_ok_cache
    if sys.platform != "win32":
        _word_ok_cache = False
        return False
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        app = win32com.client.DispatchEx("Word.Application")
        app.Quit()
        _word_ok_cache = True
    except Exception:
        _word_ok_cache = False
    return _word_ok_cache


def _word_com_open_pdf(src: str, dst: str):
    """用 Word COM 打开文档并导出 PDF（支持 docx/doc/docm/rtf）"""
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        raise ComStartError("缺少 Office 组件支持")
    try:
        pythoncom.CoInitialize()
    except Exception:
        pass
    word = None
    try:
        try:
            word = win32com.client.DispatchEx("Word.Application")
        except Exception as e:
            raise ComStartError(str(e))
        word.Visible = False
        word.DisplayAlerts = 0
        try:
            doc = word.Documents.Open(os.path.abspath(src), ReadOnly=True,
                                      ConfirmConversions=False, AddToRecentFiles=False)
        except Exception as e:
            raise UserError(
                f"Word 无法打开「{os.path.basename(src)}」：文件可能已损坏、受密码保护，"
                f"或正被其他程序（如 WPS/Office）占用。请关闭相关窗口后重试。")
        try:
            doc.ExportAsFixedFormat(os.path.abspath(dst), 17)  # 17 = wdExportFormatPDF
        except Exception as e:
            raise UserError(f"导出 PDF 失败：{e}")
        finally:
            try:
                doc.Close(False)
            except Exception:
                pass
    finally:
        if word is not None:
            try:
                word.Quit()
            except Exception:
                pass


def detect_word_engine() -> str:
    """返回 Word→PDF 将使用的引擎描述"""
    if sys.platform == "win32" and word_com_available():
        return "Microsoft Word（保真度最高）"
    if find_soffice():
        return "LibreOffice"
    if hasattr(fitz, "Story"):
        return "内置离线引擎（基础样式）"
    return "不可用"


# ---------------------------------------------------------------- Word → PDF

def _docx_to_pdf_builtin(src: str, dst: str):
    """内置离线引擎：docx → html → PDF（基础样式，无 Office 也能用）"""
    if not hasattr(fitz, "Story"):
        raise UserError("当前环境的 PyMuPDF 版本不支持内置排版引擎")
    import mammoth
    with open(src, "rb") as f:
        result = mammoth.convert_to_html(f)
    html = result.value
    css = (
        "body{font-family:'Microsoft YaHei','SimSun',sans-serif;font-size:11pt;"
        "line-height:1.6;} h1{font-size:20pt;} h2{font-size:16pt;} h3{font-size:13pt;}"
        "table{border-collapse:collapse;width:100%;} td,th{border:0.5pt solid #999;"
        "padding:3pt;} img{max-width:100%;}"
    )
    story = fitz.Story(html=html, user_css=css)
    writer = fitz.DocumentWriter(dst)
    mediabox = fitz.paper_rect("a4")
    where = mediabox + (56, 56, -56, -56)
    more = 1
    while more:
        dev = writer.begin_page(mediabox)
        more, _ = story.place(where)
        story.draw(dev)
        writer.end_page()
    writer.close()
    if not os.path.exists(dst) or os.path.getsize(dst) == 0:
        raise UserError("内置引擎转换失败，请安装 Microsoft Office 或 LibreOffice 获得更好效果")


def word_to_pdf(src: str, dst_dir: str, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    if not os.path.exists(src):
        raise UserError("源文件不存在")
    ext = os.path.splitext(src)[1].lower()
    if ext not in (".docx", ".doc", ".docm", ".rtf"):
        raise UserError("仅支持 .docx / .doc / .docm / .rtf 文件")
    dst = resolve_conflict(os.path.join(dst_dir, os.path.splitext(os.path.basename(src))[0] + ".pdf"), conflict)
    dst_dir = os.path.dirname(dst)

    # 1) Microsoft Word COM（自研实现，支持 docx/doc/docm/rtf）
    if sys.platform == "win32" and word_com_available():
        _word_com_open_pdf(src, dst)
        return dst, "Microsoft Word"

    # 2) LibreOffice
    soffice = find_soffice()
    if soffice:
        try:
            r = subprocess.run(
                [soffice, "--headless", "--norestore", "--convert-to", "pdf", "--outdir", dst_dir, src],
                capture_output=True, timeout=300,
            )
            produced = os.path.join(dst_dir, os.path.splitext(os.path.basename(src))[0] + ".pdf")
            if r.returncode == 0 and os.path.exists(produced):
                if produced != dst:
                    if os.path.exists(dst):
                        os.remove(dst)
                    os.replace(produced, dst)
                return dst, "LibreOffice"
        except Exception as e:
            raise UserError(f"LibreOffice 转换失败：{e}")

    # 3) 内置离线引擎
    if ext != ".docx":
        raise UserError("旧版 .doc / .rtf 文件需要安装 Microsoft Office 或 LibreOffice 才能转换")
    _docx_to_pdf_builtin(src, dst)
    return dst, "内置离线引擎"


# ---------------------------------------------------------------- PDF → Word

def pdf_to_word(src: str, dst_dir: str, conflict: str = "rename", pages_spec: str = "") -> tuple[str, str]:
    src = _norm(src)
    if not os.path.exists(src):
        raise UserError("源文件不存在")
    if os.path.splitext(src)[1].lower() != ".pdf":
        raise UserError("仅支持 .pdf 文件")
    dst = resolve_conflict(os.path.join(dst_dir, os.path.splitext(os.path.basename(src))[0] + ".docx"), conflict)
    try:
        from pdf2docx import Converter
    except ImportError as e:
        raise UserError(f"缺少组件：{e}")
    try:
        doc = fitz.open(src)
        total = doc.page_count
        encrypted = doc.needs_pass
        doc.close()
        if encrypted:
            raise UserError("该 PDF 已加密，请先解密后再转换")
        cv = Converter(src)
        kwargs = {}
        if pages_spec.strip():
            from .common import parse_ranges
            flat = [p for g in parse_ranges(pages_spec, total) for p in g]
            kwargs["pages"] = flat
        cv.convert(dst, **kwargs)
        cv.close()
    except UserError:
        raise
    except Exception as e:
        msg = str(e)
        if "password" in msg.lower() or "encrypted" in msg.lower():
            raise UserError("该 PDF 已加密，请先解密后再转换")
        if "no text" in msg.lower() or "image" in msg.lower():
            raise UserError("该 PDF 可能是纯扫描件（图片型），无法提取文字，建议使用 OCR 工具")
        raise UserError(f"转换失败：{msg}")
    note = "pdf2docx 离线引擎"
    try:
        out_mb = os.path.getsize(dst) / 1e6
        if out_mb > 500:   # 图片型大 PDF 会整页嵌图进 Word，提前告知用户更省盘的选择
            note += (f"（输出较大 {out_mb:.0f}MB：此 PDF 以图片为主，Word 版会内嵌整页图片。"
                     f"建议用「页码范围」只转需要的页，扫描件改用 OCR 提取纯文字）")
    except OSError:
        pass
    return dst, note


# ---------------------------------------------------------------- Office → PDF

def office_to_pdf(src: str, dst_dir: str, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    ext = os.path.splitext(src)[1].lower()
    if ext not in (".xlsx", ".xls", ".pptx", ".ppt"):
        raise UserError("仅支持 Excel (.xlsx/.xls) 与 PowerPoint (.pptx/.ppt) 文件")
    if sys.platform != "win32":
        raise UserError("此功能需要 Windows + Microsoft Office")
    dst = resolve_conflict(os.path.join(dst_dir, os.path.splitext(os.path.basename(src))[0] + ".pdf"), conflict)
    try:
        import pythoncom
        import win32com.client
    except ImportError:
        raise UserError("缺少 Office 组件支持，请重新安装本程序")
    try:
        pythoncom.CoInitialize()
        if ext in (".xlsx", ".xls"):
            app = win32com.client.DispatchEx("Excel.Application")
            app.Visible = False
            app.DisplayAlerts = False
            wb = None
            try:
                wb = app.Workbooks.Open(src, ReadOnly=True)
                wb.ExportAsFixedFormat(0, dst)  # 0 = xlTypePDF
            finally:
                if wb is not None:
                    wb.Close(False)
                app.Quit()
        else:
            app = win32com.client.DispatchEx("PowerPoint.Application")
            pres = None
            try:
                pres = app.Presentations.Open(src, ReadOnly=True, Untitled=False, WithWindow=False)
                pres.SaveAs(dst, 32)  # 32 = ppSaveAsPDF
            finally:
                if pres is not None:
                    pres.Close()
                app.Quit()
    except UserError:
        raise
    except Exception as e:
        msg = str(e)
        if "0x80040154" in msg or "无效的类" in msg or "Invalid class" in msg:
            raise UserError("未检测到 Microsoft Office，此功能需要本机安装 Office（或改用 Word 转 PDF 页面）")
        raise UserError(f"Office 导出 PDF 失败：{msg}")
    finally:
        try:
            pythoncom.CoUninitialize()
        except Exception:
            pass
    return dst, "Microsoft Office COM"
