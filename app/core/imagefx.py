# -*- coding: utf-8 -*-
"""图片特效处理：文字/图片水印、图片与 Base64 互转（全部本地）"""
import base64
import os

from PIL import Image, ImageDraw, ImageFont

from app.core.converters import resolve_conflict, UserError

_FONT_CANDIDATES = ["C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/msyh.ttf",
                    "C:/Windows/Fonts/simhei.ttf", "C:/Windows/Fonts/arial.ttf"]

POSITIONS = ["平铺（斜向）", "左上", "右上", "左下", "右下", "正中"]


def _load_font(size: int):
    for path in _FONT_CANDIDATES:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except Exception:
                continue
    return ImageFont.load_default()


def _hex_rgba(color: str, opacity: int) -> tuple[int, int, int, int]:
    color = color.lstrip("#")
    r, g, b = int(color[0:2], 16), int(color[2:4], 16), int(color[4:6], 16)
    return r, g, b, max(0, min(255, round(opacity / 100 * 255)))


def add_text_watermark(src: str, dst_dir: str, text: str, font_size: int = 36,
                       color: str = "#808080", opacity: int = 35,
                       position: str = POSITIONS[0], conflict: str = "rename") -> tuple[str, str]:
    if not text.strip():
        raise UserError("请输入水印文字")
    try:
        img = Image.open(src)
    except Exception:
        raise UserError(f"无法打开图片：{os.path.basename(src)}")
    out_img = compose_text_watermark(img, text, font_size, color, opacity, position)
    ext = os.path.splitext(src)[1].lower().lstrip(".")
    if ext in ("jpg", "jpeg"):
        out_img = out_img.convert("RGB")
    dst = resolve_conflict(os.path.join(dst_dir, os.path.splitext(os.path.basename(src))[0] + "_水印." + ext), conflict)
    out_img.save(dst)
    return dst, "文字水印"


def compose_text_watermark(img: Image.Image, text: str, font_size: int = 36,
                           color: str = "#808080", opacity: int = 35,
                           position: str = POSITIONS[0]) -> Image.Image:
    """内存版文字水印合成（预览与落盘共用同一套逻辑）"""
    img = img.convert("RGBA")
    font = _load_font(font_size)
    rgba = _hex_rgba(color, opacity)

    # 文字图层
    tmp = Image.new("RGBA", (10, 10))
    d = ImageDraw.Draw(tmp)
    box = d.textbbox((0, 0), text, font=font)
    tw, th = box[2] - box[0] + 8, box[3] - box[1] + 8

    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    if position == POSITIONS[0]:  # 平铺斜向
        tile = Image.new("RGBA", (tw + 80, th + 80), (0, 0, 0, 0))
        td = ImageDraw.Draw(tile)
        td.text((4, 4), text, font=font, fill=rgba)
        tile = tile.rotate(30, expand=True, resample=Image.BICUBIC)
        big = Image.new("RGBA", (img.width + tile.width * 2, img.height + tile.height * 2), (0, 0, 0, 0))
        for y in range(0, big.height, tile.height):
            for x in range(0, big.width, tile.width):
                big.paste(tile, (x, y), tile)
        layer.alpha_composite(big.crop((big.width // 2 - img.width // 2,
                                        big.height // 2 - img.height // 2,
                                        big.width // 2 + img.width // 2,
                                        big.height // 2 + img.height // 2)))
    else:
        margin = max(12, round(min(img.width, img.height) * 0.04))
        pos_map = {
            "左上": (margin, margin), "右上": (img.width - tw - margin, margin),
            "左下": (margin, img.height - th - margin),
            "右下": (img.width - tw - margin, img.height - th - margin),
            "正中": ((img.width - tw) // 2, (img.height - th) // 2),
        }
        ld.text(pos_map[position], text, font=font, fill=rgba)

    return Image.alpha_composite(img, layer)


def add_image_watermark(src: str, dst_dir: str, mark_path: str, scale_pct: int = 20,
                        opacity: int = 70, position: str = "右下", conflict: str = "rename") -> tuple[str, str]:
    try:
        img = Image.open(src).convert("RGBA")
    except Exception:
        raise UserError(f"无法打开图片：{os.path.basename(src)}")
    try:
        mark = Image.open(mark_path).convert("RGBA")
    except Exception:
        raise UserError("无法打开水印图片（建议使用 PNG 透明底）")
    out_img = compose_image_watermark(img, mark, scale_pct, opacity, position)
    ext = os.path.splitext(src)[1].lower().lstrip(".")
    if ext in ("jpg", "jpeg"):
        out_img = out_img.convert("RGB")
    dst = resolve_conflict(os.path.join(dst_dir, os.path.splitext(os.path.basename(src))[0] + "_水印." + ext), conflict)
    out_img.save(dst)
    return dst, "图片水印"


def compose_image_watermark(img: Image.Image, mark: Image.Image,
                            scale_pct: int = 20, opacity: int = 70,
                            position: str = "右下") -> Image.Image:
    """内存版图片水印合成"""
    w = max(24, round(img.width * scale_pct / 100))
    h = max(24, round(mark.height * w / max(mark.width, 1)))
    if h > img.height * 0.9:
        h = round(img.height * 0.9)
        w = round(mark.width * h / max(mark.height, 1))
    mark = mark.resize((w, h), Image.LANCZOS)
    if opacity < 100:
        alpha = mark.split()[-1].point(lambda a: round(a * opacity / 100))
        mark.putalpha(alpha)

    margin = max(12, round(min(img.width, img.height) * 0.04))
    pos_map = {
        "左上": (margin, margin), "右上": (img.width - w - margin, margin),
        "左下": (margin, img.height - h - margin),
        "右下": (img.width - w - margin, img.height - h - margin),
        "正中": ((img.width - w) // 2, (img.height - h) // 2),
    }
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    layer.paste(mark, pos_map.get(position, pos_map["右下"]), mark)
    return Image.alpha_composite(img, layer)


def image_to_base64(src: str, with_data_uri: bool = True) -> tuple[str, str]:
    """返回 (base64 文本, mime)"""
    ext = os.path.splitext(src)[1].lower().lstrip(".")
    mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
            "webp": "image/webp", "gif": "image/gif", "bmp": "image/bmp",
            "ico": "image/x-icon"}.get(ext, "application/octet-stream")
    try:
        with open(src, "rb") as f:
            data = f.read()
    except Exception:
        raise UserError(f"无法读取图片：{os.path.basename(src)}")
    b64 = base64.b64encode(data).decode("ascii")
    if with_data_uri:
        b64 = f"data:{mime};base64,{b64}"
    return b64, mime


def base64_to_image(text: str, dst_path: str) -> str:
    import base64 as _b64
    import re
    text = text.strip()
    m = re.match(r"^data:([\w/+.-]+);base64,(.*)$", text, re.S)
    if m:
        mime, payload = m.group(1), m.group(2).strip()
    else:
        mime, payload = "image/png", re.sub(r"\s+", "", text)
    try:
        data = _b64.b64decode(payload, validate=True)
    except Exception as e:
        raise UserError(f"Base64 解码失败：{e}")
    ext = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp",
           "image/gif": "gif", "image/bmp": "bmp"}.get(mime, "png")
    dst_path = dst_path if dst_path.lower().endswith("." + ext) else dst_path + "." + ext
    try:
        with open(dst_path, "wb") as f:
            f.write(data)
    except Exception as e:
        raise UserError(f"保存失败：{e}")
    return dst_path


# ---------------------------------------------------------------- EXIF

def read_exif(src: str) -> dict:
    """读取图片 EXIF 元数据，返回 {标签: 值} 字典"""
    from PIL import Image
    from PIL.ExifTags import TAGS
    try:
        img = Image.open(src)
    except Exception as e:
        raise UserError(f"无法打开图片：{e}")
    exif = img.getexif()
    out = {}
    for tag_id, val in exif.items():
        tag = TAGS.get(tag_id, tag_id)
        out[str(tag)] = str(val)
    img.close()
    return out


def strip_exif(src: str, out_dir: str, conflict: str = "rename") -> tuple[str, str]:
    """清除全部 EXIF 元数据并另存（体积通常也会减小）"""
    from app.core.converters.common import resolve_conflict
    from PIL import Image
    try:
        img = Image.open(src)
    except Exception as e:
        raise UserError(f"无法打开图片：{e}")
    data = list(img.getdata())   # 取纯像素（丢弃全部元数据）
    clean = Image.new(img.mode, img.size)
    clean.putdata(data)
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = resolve_conflict(os.path.join(out_dir, f"{stem}_无EXIF.png"), conflict)
    clean.save(dst)
    img.close()
    return dst, f"已清除 {len(read_exif(src)) if os.path.exists(src) else 0} 条 EXIF"
