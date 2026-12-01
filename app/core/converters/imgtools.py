# -*- coding: utf-8 -*-
"""图片工具：格式互转与压缩 · 多图合成 PDF。"""
import io
import os

from .common import UserError, _norm, resolve_conflict, fitz

from PIL import Image

PIL_FORMATS = {"png": "PNG", "jpg": "JPEG", "jpeg": "JPEG", "webp": "WEBP", "bmp": "BMP", "ico": "ICO", "tiff": "TIFF"}


def convert_image(src: str, dst_dir: str, target: str = "png", quality: int = 90,
                  max_width: int = 0, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    try:
        img = Image.open(src)
    except Exception:
        raise UserError(f"无法打开图片：{os.path.basename(src)}")
    target = target.lower().lstrip(".")
    dst = resolve_conflict(
        os.path.join(dst_dir, os.path.splitext(os.path.basename(src))[0] + "." + target), conflict)
    if max_width and max_width > 0 and img.width > max_width:
        h = round(img.height * max_width / img.width)
        img = img.resize((max_width, h), Image.LANCZOS)
    fmt = PIL_FORMATS.get(target, "PNG")
    if fmt == "JPEG":
        if img.mode in ("RGBA", "P", "LA"):
            bg = Image.new("RGB", img.size, (255, 255, 255))
            bg.paste(img.convert("RGBA"), mask=img.convert("RGBA").split()[-1])
            img = bg
        elif img.mode != "RGB":
            img = img.convert("RGB")
        img.save(dst, fmt, quality=int(quality))
    elif fmt == "WEBP":
        img.save(dst, fmt, quality=int(quality))
    else:
        if img.mode == "P":
            img = img.convert("RGBA")
        img.save(dst, fmt)
    return dst, "Pillow"


def images_to_pdf(paths: list, dst: str, page_size: str = "auto", dpi: int = 200,
                  conflict: str = "rename") -> tuple[str, str]:
    """多图合成 PDF：逐张流式写入（峰值内存仅一张图）。

    JPEG/PNG 直接嵌入原始字节（零重编码、无损、快）；其余格式与
    带透明通道的图经 Pillow 压平/转码后再嵌入。auto 页面尺寸按
    图片像素与 dpi 换算，a4 模式等比缩放居中（0.4 英寸页边距）。
    """
    if not paths:
        raise UserError("请先添加图片")
    dst = resolve_conflict(dst, conflict)
    A4_W, A4_H, MARGIN = 595.28, 841.89, 28.8   # A4 pt + 0.4 英寸页边距
    doc = fitz.open()
    try:
        for p in paths:
            p = _norm(p)
            try:
                with Image.open(p) as im:
                    w_px, h_px = im.size
                    if p.lower().endswith((".jpg", ".jpeg", ".png")) and im.mode in ("RGB", "RGBA", "L"):
                        with open(p, "rb") as f:
                            data = f.read()          # 原字节直嵌，不重编码
                    else:
                        if im.mode == "RGBA":        # 白底压平（与旧实现行为一致）
                            bg = Image.new("RGB", im.size, (255, 255, 255))
                            bg.paste(im, mask=im.split()[-1])
                            im = bg
                        elif im.mode != "RGB":
                            im = im.convert("RGB")
                        buf = io.BytesIO()
                        im.save(buf, "PNG")
                        data = buf.getvalue()
            except UserError:
                raise
            except Exception:
                raise UserError(f"无法打开图片：{os.path.basename(p)}")
            if page_size == "a4":
                page_w, page_h = A4_W, A4_H
                max_w, max_h = page_w - MARGIN * 2, page_h - MARGIN * 2
                ratio = min(max_w / w_px, max_h / h_px, 1.0)
                draw_w, draw_h = w_px * ratio, h_px * ratio
                x0, y0 = (page_w - draw_w) / 2, (page_h - draw_h) / 2
            else:
                page_w, page_h = w_px * 72.0 / dpi, h_px * 72.0 / dpi
                x0, y0, draw_w, draw_h = 0.0, 0.0, page_w, page_h
            page = doc.new_page(width=page_w, height=page_h)
            page.insert_image(fitz.Rect(x0, y0, x0 + draw_w, y0 + draw_h), stream=data)
        doc.save(dst, deflate=False)   # 图片本身已压缩，无需再 deflate 大文件
        return dst, "PyMuPDF 流式合成"
    finally:
        doc.close()
