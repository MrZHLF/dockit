# -*- coding: utf-8 -*-
"""PDF 工具箱：合并 · 拆分 · 转图片 · 删页 · 旋转 · 加密解密 · 压缩。"""
import os

from .common import human_size, UserError, _norm, parse_ranges, resolve_conflict

from .common import fitz   # 惰性代理（启动不加载 pymupdf）


def _open_pdf(src: str):
    try:
        doc = fitz.open(src)
    except Exception:
        raise UserError("无法打开该 PDF，文件可能已损坏")
    if doc.needs_pass:
        doc.close()
        raise UserError("该 PDF 已加密，请先解密")
    return doc


def pdf_merge(paths: list, dst: str) -> tuple[str, str]:
    if len(paths) < 2:
        raise UserError("请至少选择 2 个 PDF 文件进行合并")
    out = fitz.open()
    for p in paths:
        p = _norm(p)
        if not os.path.exists(p):
            raise UserError(f"文件不存在：{os.path.basename(p)}")
        doc = _open_pdf(p)
        out.insert_pdf(doc)
        doc.close()
    out.save(dst, garbage=3, deflate=True)
    out.close()
    return dst, "PyMuPDF"


def pdf_split(src: str, out_dir: str, mode: str, spec: str, conflict: str = "rename") -> tuple[list, str]:
    """mode: ranges=按页码范围分组拆分; every=每 N 页拆一个文件"""
    src = _norm(src)
    doc = _open_pdf(src)
    total = doc.page_count
    stem = os.path.splitext(os.path.basename(src))[0]
    groups: list[list[int]] = []
    if mode == "every":
        try:
            n = max(1, int(spec))
        except ValueError:
            doc.close()
            raise UserError("每份页数必须是正整数")
        for i in range(0, total, n):
            groups.append(list(range(i, min(i + n, total))))
    else:
        groups = parse_ranges(spec, total)
    outs = []
    try:
        for idx, pages in enumerate(groups, 1):
            part = fitz.open()
            part.insert_pdf(doc, from_page=pages[0], to_page=pages[-1])
            dst = os.path.join(out_dir, f"{stem}_第{idx}部分_{pages[0]+1}-{pages[-1]+1}页.pdf")
            dst = resolve_conflict(dst, conflict)
            part.save(dst, garbage=3, deflate=True)
            part.close()
            outs.append(dst)
    finally:
        doc.close()
    return outs, "PyMuPDF"


def pdf_to_images(src: str, out_dir: str, dpi: int = 150, fmt: str = "png") -> tuple[str, str]:
    """整本 PDF 导出为图片，返回输出文件夹"""
    src = _norm(src)
    doc = _open_pdf(src)
    sub = os.path.join(out_dir, os.path.splitext(os.path.basename(src))[0] + "_图片")
    os.makedirs(sub, exist_ok=True)
    n = doc.page_count
    try:
        for i, page in enumerate(doc):
            pix = page.get_pixmap(dpi=int(dpi), alpha=False)
            f = os.path.join(sub, f"{os.path.splitext(os.path.basename(src))[0]}_第{i+1}页.{fmt}")
            with open(f, "wb") as fh:
                fh.write(pix.tobytes(fmt if fmt == "png" else "jpg"))
    finally:
        doc.close()
    return sub, f"PyMuPDF · {n} 页"


def pdf_delete_pages(src: str, out_dir: str, spec: str, conflict: str = "rename") -> tuple[str, str]:
    """删除指定页码，返回新文件路径"""
    src = _norm(src)
    doc = _open_pdf(src)
    try:
        groups = parse_ranges(spec, doc.page_count)
        kill = sorted({p for g in groups for p in g}, reverse=True)
        if len(kill) >= doc.page_count:
            raise UserError("不能删除全部页面")
        doc.delete_pages(kill)
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = resolve_conflict(os.path.join(out_dir, f"{stem}_已删页.pdf"), conflict)
        doc.save(dst, garbage=3, deflate=True)
    finally:
        doc.close()
    return dst, f"已删除 {len(kill)} 页"


def pdf_rotate(src: str, out_dir: str, spec: str, angle: int = 90,
               conflict: str = "rename") -> tuple[str, str]:
    """顺时针旋转指定页"""
    src = _norm(src)
    doc = _open_pdf(src)
    try:
        groups = parse_ranges(spec, doc.page_count)
        pages = sorted({p for g in groups for p in g})
        for p in pages:
            page = doc[p]
            page.set_rotation((page.rotation + angle) % 360)
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = resolve_conflict(os.path.join(out_dir, f"{stem}_已旋转.pdf"), conflict)
        doc.save(dst, garbage=3, deflate=True)
    finally:
        doc.close()
    return dst, f"已旋转 {len(pages)} 页（{angle}°）"


def pdf_encrypt(src: str, out_dir: str, password: str, conflict: str = "rename") -> tuple[str, str]:
    if not password:
        raise UserError("请输入要设置的打开密码")
    src = _norm(src)
    doc = _open_pdf(src)
    try:
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = resolve_conflict(os.path.join(out_dir, f"{stem}_已加密.pdf"), conflict)
        doc.save(dst, encryption=fitz.PDF_ENCRYPT_AES_256,
                 user_pw=password, owner_pw=password + "_owner")
    finally:
        doc.close()
    return dst, "AES-256 加密"


def pdf_decrypt(src: str, out_dir: str, password: str, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    try:
        doc = fitz.open(src)
    except Exception:
        raise UserError("无法打开该 PDF，文件可能已损坏")
    if doc.needs_pass:
        if not password:
            doc.close()
            raise UserError("该 PDF 已加密，请输入打开密码")
        if not doc.authenticate(password):
            doc.close()
            raise UserError("密码错误，无法解密")
    elif password:
        doc.close()
        raise UserError("该 PDF 未加密，无需解密")
    try:
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = resolve_conflict(os.path.join(out_dir, f"{stem}_已解密.pdf"), conflict)
        doc.save(dst, encryption=fitz.PDF_ENCRYPT_NONE, garbage=3, deflate=True)
    finally:
        doc.close()
    return dst, "已移除密码"


def pdf_compress(src: str, out_dir: str, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    before = os.path.getsize(src)
    doc = _open_pdf(src)
    try:
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = resolve_conflict(os.path.join(out_dir, f"{stem}_已压缩.pdf"), conflict)
        tmp = dst + ".tmp"
        doc.save(tmp, garbage=4, deflate=True, clean=True, deflate_images=True,
                 deflate_fonts=True)
        doc.close()
        if os.path.getsize(tmp) < before:
            os.replace(tmp, dst)
            after = os.path.getsize(dst)
            pct = (1 - after / before) * 100
            return dst, f"{human_size(before)} → {human_size(after)}（减小 {pct:.0f}%）"
        else:
            os.remove(tmp)
            raise UserError("该 PDF 已充分优化，压缩不再减小体积")
    except UserError:
        raise
    except Exception as e:
        try:
            doc.close()
        except Exception:
            pass
        if os.path.exists(dst + ".tmp"):
            os.remove(dst + ".tmp")
        raise UserError(f"压缩失败：{e}")


# ---------------------------------------------------------------- 水印 / 页码


def pdf_watermark(src: str, out_dir: str, text: str, fontsize: int = 40,
                  opacity_pct: int = 12, angle: int = 45,
                  conflict: str = "rename") -> tuple[str, str]:
    """平铺文字水印（开源 PyMuPDF 内置 CJK 字体，斜角铺满整页）"""
    import math
    if not (text or "").strip():
        raise UserError("请输入水印文字")
    opacity = max(0.03, min(0.6, opacity_pct / 100.0))
    src = _norm(src)
    doc = _open_pdf(src)
    n_pages = 0
    try:
        rad = math.radians(angle)
        mat = fitz.Matrix(math.cos(rad), math.sin(rad), -math.sin(rad), math.cos(rad), 0, 0)
        color = (0.35, 0.42, 0.55)
        n_pages = len(doc)
        for page in doc:
            w, h = page.rect.width, page.rect.height
            text_w = fontsize * max(2, len(text)) * 1.1
            step_x = max(160, text_w * 0.8)
            step_y = max(150, fontsize * 4.2)
            shape = page.new_shape()
            y = -h * 0.15
            while y < h * 1.15:
                x = -w * 0.2
                while x < w * 1.15:
                    rect = fitz.Rect(x, y, x + text_w * 1.4, y + fontsize * 2.2)
                    shape.insert_textbox(rect, text, fontname="china-s", fontsize=fontsize,
                                         fill=color, fill_opacity=opacity, align=0,
                                         morph=(fitz.Point(x, y + fontsize), mat))
                    x += step_x
                y += step_y
            shape.commit()
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = resolve_conflict(os.path.join(out_dir, f"{stem}_水印.pdf"), conflict)
        doc.save(dst, garbage=3, deflate=True)
    finally:
        doc.close()
    return dst, f"水印「{text}」· {n_pages} 页"


def pdf_page_numbers(src: str, out_dir: str, style: str = "{n} / {N}",
                     pos: str = "底部居中", start: int = 1, fontsize: int = 9,
                     conflict: str = "rename") -> tuple[str, str]:
    """批量加页码（{n}=当前页，{N}/{total}=总页数），支持中文样式"""
    src = _norm(src)
    doc = _open_pdf(src)
    try:
        n_pages = len(doc)
        for i, page in enumerate(doc):
            cur = int(start) + i
            text = (style.replace("{n}", str(cur)).replace("{N}", str(n_pages))
                    .replace("{total}", str(n_pages)))
            w, h = page.rect.width, page.rect.height
            tw = fitz.get_text_length(text, fontname="china-s", fontsize=fontsize)
            m = 24.0
            if "右" in pos:
                x = w - tw - m
            elif "左" in pos:
                x = m
            else:
                x = (w - tw) / 2
            y = m + fontsize if "顶" in pos else h - m
            page.insert_text(fitz.Point(x, y), text, fontname="china-s",
                             fontsize=fontsize, fill=(0.30, 0.33, 0.40))
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = resolve_conflict(os.path.join(out_dir, f"{stem}_页码.pdf"), conflict)
        doc.save(dst, garbage=3, deflate=True)
    finally:
        doc.close()
    return dst, f"{n_pages} 页 · {style}"


# ---------------------------------------------------------------- 多页合一


NUP_LAYOUTS = {"2合1": (1, 2), "4合1": (2, 2), "6合1": (2, 3), "9合1": (3, 3)}


def pdf_nup(src: str, out_dir: str, mode: str = "4合1", margin_pt: float = 8.0,
            border: bool = True, conflict: str = "rename") -> tuple[str, str]:
    """多页合一（矢量拼接，质量无损）：2/4/6/9 页合并到一张 A4"""
    if mode not in NUP_LAYOUTS:
        raise UserError(f"不支持的合并模式：{mode}")
    cols, rows = NUP_LAYOUTS[mode]
    src = _norm(src)
    doc = _open_pdf(src)
    try:
        W, H = 595.0, 842.0          # A4 竖版 pt
        cell_w, cell_h = W / cols, H / rows
        out = fitz.open()
        total = len(doc)
        made = 0
        for start in range(0, total, cols * rows):
            sheet = out.new_page(width=W, height=H)
            for k, pno in enumerate(range(start, min(start + cols * rows, total))):
                r, c = divmod(k, cols)
                x0 = c * cell_w + (margin_pt if c else 0)
                x1 = (c + 1) * cell_w - (margin_pt if c < cols - 1 else 0)
                y0 = r * cell_h + (margin_pt if r else 0)
                y1 = (r + 1) * cell_h - (margin_pt if r < rows - 1 else 0)
                rect = fitz.Rect(x0, y0, x1, y1)
                sheet.show_pdf_page(rect, doc, pno)   # 矢量嵌入，无损
                if border:
                    shape = sheet.new_shape()
                    shape.draw_rect(rect)
                    shape.finish(color=(0.75, 0.78, 0.83), width=0.6)
                    shape.commit()
            made += 1
        stem = os.path.splitext(os.path.basename(src))[0]
        dst = resolve_conflict(os.path.join(out_dir, f"{stem}_{mode}.pdf"), conflict)
        out.save(dst, garbage=3, deflate=True)
        out.close()
    finally:
        doc.close()
    return dst, f"{mode} · {total} 页合并为 {made} 页"
