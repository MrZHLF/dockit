# -*- coding: utf-8 -*-
"""文本类转换：PDF/Word→TXT · TXT/Markdown/HTML→PDF（内置排版引擎）。"""
import os
import re

from .common import UserError, _norm, resolve_conflict

from .common import fitz


def pdf_to_text(src: str, out_dir: str, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    try:
        doc = fitz.open(src)
    except Exception:
        raise UserError("无法打开该 PDF，文件可能已损坏")
    if doc.needs_pass:
        doc.close()
        raise UserError("该 PDF 已加密，请先解密")
    try:
        parts = []
        for i, page in enumerate(doc, 1):
            parts.append(f"----- 第 {i} 页 -----\n" + page.get_text("text").strip())
        text = "\n\n".join(parts)
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = resolve_conflict(os.path.join(out_dir, stem + ".txt"), conflict)
        with open(dst, "w", encoding="utf-8") as f:
            f.write(text)
        return dst, f"共 {doc.page_count} 页"
    finally:
        doc.close()


def docx_to_text(src: str, out_dir: str, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    ext = os.path.splitext(src)[1].lower()
    if ext not in (".docx", ".docm"):
        raise UserError("仅支持 .docx 文件（旧版 .doc 需先另存为 .docx）")
    from docx import Document
    try:
        doc = Document(src)
    except Exception:
        raise UserError("无法打开该文档，文件可能已损坏或受密码保护")
    lines = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells]
            if any(cells):
                lines.append(" | ".join(cells))
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = resolve_conflict(os.path.join(out_dir, stem + ".txt"), conflict)
    with open(dst, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return dst, f"共 {len(lines)} 段"


_HTML_CSS = ("body{font-family:'Microsoft YaHei','SimSun',sans-serif;font-size:11pt;"
             "line-height:1.6;} h1{font-size:20pt;} h2{font-size:16pt;} h3{font-size:13pt;}"
             "pre,code{font-family:Consolas,monospace;font-size:10pt;} "
             "table{border-collapse:collapse;width:100%;} td,th{border:0.5pt solid #999;padding:3pt;}"
             "img{max-width:100%;} blockquote{color:#555;border-left:3pt solid #ccc;padding-left:8pt;}")


def _story_to_pdf(html: str, dst: str):
    if not hasattr(fitz, "Story"):
        raise UserError("当前 PyMuPDF 版本不支持排版引擎，请更新程序")
    try:
        story = fitz.Story(html=html, user_css=_HTML_CSS)
    except Exception as e:
        raise UserError(f"内容解析失败：{e}")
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
        raise UserError("排版输出为空")


def _escape_html(s: str) -> str:
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def txt_to_pdf(src: str, out_dir: str, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    try:
        with open(src, "r", encoding="utf-8-sig") as f:
            text = f.read()
    except UnicodeDecodeError:
        try:
            with open(src, "r", encoding="gbk") as f:
                text = f.read()
        except Exception:
            raise UserError("无法识别文件编码（请使用 UTF-8 或 GBK 编码的文本）")
    except Exception:
        raise UserError("无法读取该文件")
    paras = [_escape_html(p).replace("\n", "<br/>") for p in text.split("\n\n")]
    html = "<body>" + "".join(f"<p>{p}</p>" for p in paras) + "</body>"
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = resolve_conflict(os.path.join(out_dir, stem + ".pdf"), conflict)
    _story_to_pdf(html, dst)
    return dst, "A4 · 内置排版引擎"


def html_to_pdf(src: str, out_dir: str, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    try:
        with open(src, "r", encoding="utf-8-sig") as f:
            html = f.read()
    except UnicodeDecodeError:
        with open(src, "r", encoding="gbk") as f:
            html = f.read()
    # 去掉外层完整 HTML 骨架中的 head（Story 只支持 body 内容）
    m = re.search(r"<body[^>]*>(.*)</body>", html, re.S | re.I)
    if m:
        html = m.group(1)
    html = re.sub(r"<script.*?</script>", "", html, flags=re.S | re.I)
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = resolve_conflict(os.path.join(out_dir, stem + ".pdf"), conflict)
    _story_to_pdf(html, dst)
    return dst, "A4 · 内置排版引擎"


def markdown_to_pdf(src: str, out_dir: str, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    try:
        import markdown as mdlib
    except ImportError:
        raise UserError("缺少 Markdown 组件")
    try:
        with open(src, "r", encoding="utf-8-sig") as f:
            text = f.read()
    except UnicodeDecodeError:
        with open(src, "r", encoding="gbk") as f:
            text = f.read()
    try:
        html = mdlib.markdown(text, extensions=["tables", "fenced_code", "nl2br"])
    except Exception as e:
        raise UserError(f"Markdown 解析失败：{e}")
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = resolve_conflict(os.path.join(out_dir, stem + ".pdf"), conflict)
    _story_to_pdf(html, dst)
    return dst, "A4 · 内置排版引擎"
