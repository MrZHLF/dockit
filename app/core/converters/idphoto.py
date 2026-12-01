# -*- coding: utf-8 -*-
"""证件照引擎（全离线，开源实现）：
换底色 —— 角部采样背景色 + 颜色距离阈值 + 连通域限定（只换与边框相连的背景，
不伤同色衣服）+ 高斯羽化边缘；标准尺寸排版上 6 寸照纸（含裁剪线）。"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

try:
    import cv2
except ImportError:            # pragma: no cover
    cv2 = None

from .common import UserError

# 标准证件照尺寸（mm）与输出 DPI
PHOTO_SIZES = {
    "一寸 25×35mm": (25, 35),
    "二寸 35×49mm": (35, 49),
    "小一寸 22×32mm": (22, 32),
    "大一寸 33×48mm": (33, 48),
}
DPI = 350
PRINT_DPI = 300
SIX_INCH_MM = (152.0, 102.0)   # 6 寸照纸


def _corner_bg(bgr: np.ndarray) -> tuple:
    """从四角 12px 区域取背景色中位数"""
    h, w = bgr.shape[:2]
    k = 12
    patches = [bgr[:k, :k], bgr[:k, w - k:], bgr[h - k:, :k], bgr[h - k:, w - k:]]
    all_px = np.concatenate([p.reshape(-1, 3) for p in patches])
    med = np.median(all_px, axis=0)
    return tuple(float(x) for x in med)


_SEG_SESSION = None


def _model_path() -> str:
    """定位 u2netp 模型（开发环境 / 打包环境均可）"""
    import sys
    cand = []
    if hasattr(sys, "_MEIPASS"):
        cand.append(os.path.join(sys._MEIPASS, "assets", "models", "u2netp.onnx"))
    cand.append(os.path.join(os.path.dirname(__file__), "..", "..", "..",
                             "assets", "models", "u2netp.onnx"))
    for c in cand:
        if os.path.exists(c):
            return os.path.normpath(c)
    return ""


def person_mask(img: Image.Image) -> Image.Image:
    """U²-Net 人像显著性分割（开源模型 u2netp，4.5MB 随软件内置，全离线）。
    返回 L 模式 alpha 图（0=背景 255=人物），已平滑。"""
    global _SEG_SESSION
    import onnxruntime as ort
    model = _model_path()
    if not model:
        raise UserError("人像分割模型缺失（assets/models/u2netp.onnx）")
    if _SEG_SESSION is None:
        _SEG_SESSION = ort.InferenceSession(model, providers=["CPUExecutionProvider"])
    w, h = img.size
    inp = img.convert("RGB").resize((320, 320), Image.BILINEAR)
    x = np.asarray(inp, np.float32) / 255.0
    x = (x - np.array([0.485, 0.456, 0.406], np.float32)) /         np.array([0.229, 0.224, 0.225], np.float32)
    x = x.transpose(2, 0, 1)[None]
    out = _SEG_SESSION.run(None, {"input.1": x})[0][0, 0]
    m = (out - out.min()) / max(1e-6, out.max() - out.min())
    mask = Image.fromarray((m * 255).astype(np.uint8), "L").resize((w, h), Image.BILINEAR)
    return mask.filter(ImageFilter.GaussianBlur(1.0))


def replace_background_ai(img: Image.Image, color: str, feather: float = 2.0,
                          edge: float = 0.10) -> Image.Image:
    """AI 抠图换底：U²-Net 提取人像 alpha → 边缘收紧 → 颜色去溢出 → 与目标底色合成。
    发丝等半透明边缘混有原背景色（如蓝底发蓝边），此处按 alpha 反解真实前景色，
    从数学上消除背景残色，而非简单覆盖。edge 为边缘收紧量（越大发丝越干净）。"""
    if cv2 is None:
        raise UserError("图像处理组件（OpenCV）不可用")
    mask = person_mask(img)
    if feather > 0.05:
        mask = mask.filter(ImageFilter.GaussianBlur(max(0.3, feather)))
    alpha = np.asarray(mask, np.float32)[..., None] / 255.0
    rgb = np.asarray(img.convert("RGB"), np.float32)
    # 原始背景色（角部采样，RGB 顺序）
    bgr_bg = _corner_bg(cv2.cvtColor(rgb.astype(np.uint8), cv2.COLOR_RGB2BGR))
    bg = np.array(bgr_bg[::-1], np.float32)
    # ① 边缘收紧：去掉低置信度边缘，压掉扩散的残色带
    a = np.clip((alpha - edge) / max(0.05, 1.0 - edge), 0.0, 1.0)
    # ② 颜色去溢出：observed = a*fg + (1-a)*bg  →  fg = (observed - (1-a)*bg) / a
    a3 = np.clip(a, 0.03, 1.0)          # (h, w, 1)
    fg = np.clip((rgb - (1 - a3) * bg[None, None, :]) / a3, 0, 255)
    # ③ 合成：边缘带用去溢出后的真实前景，纯背景直接换目标色
    hex_c = color.lstrip("#")
    target = np.array([int(hex_c[0:2], 16), int(hex_c[2:4], 16), int(hex_c[4:6], 16)],
                      np.float32)
    out = fg * a3 + target[None, None, :] * (1 - a3)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def replace_background(img: Image.Image, color: str, tolerance: int = 42,
                       feather: float = 2.0) -> Image.Image:
    """把与边框相连的纯色背景替换为目标颜色，边缘高斯羽化。"""
    if cv2 is None:
        raise UserError("图像处理组件（OpenCV）不可用")
    bgr = cv2.cvtColor(np.array(img.convert("RGB")), cv2.COLOR_RGB2BGR)
    h, w = bgr.shape[:2]
    bg = _corner_bg(bgr)
    # 颜色距离阈值 → 背景 mask
    diff = np.linalg.norm(bgr.astype(np.float32) - np.array(bg, np.float32), axis=2)
    mask = (diff < tolerance).astype(np.uint8)          # 1 = 疑似背景
    # 只保留与边框连通的背景（人物身上的同色区域不替换）
    n, labels, _stats, _cent = cv2.connectedComponentsWithStats(mask, 8)
    keep = np.zeros_like(mask)
    border_labels = set()
    border_labels.update(labels[0, :].tolist())
    border_labels.update(labels[-1, :].tolist())
    border_labels.update(labels[:, 0].tolist())
    border_labels.update(labels[:, -1].tolist())
    border_labels.discard(0)
    for lb in border_labels:
        keep[labels == lb] = 1
    # 羽化：mask 边缘高斯模糊生成 alpha（0..1）
    alpha = cv2.GaussianBlur(keep.astype(np.float32), (0, 0), max(0.1, feather))
    alpha = np.clip(alpha, 0.0, 1.0)[..., None]
    rgb = np.array(img.convert("RGB"), np.float32)
    hex_c = color.lstrip("#")
    target = np.array([int(hex_c[0:2], 16), int(hex_c[2:4], 16), int(hex_c[4:6], 16)],
                      np.float32)
    out = rgb * (1 - alpha) + target[None, None, :] * alpha
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def crop_to_size(img: Image.Image, size_mm: tuple, dpi: int = DPI,
                 focus_y: float = 0.42) -> Image.Image:
    """居中裁剪到标准比例（人脸略偏上：纵向焦点在 42% 高度）"""
    tw, th = size_mm
    target_ratio = tw / th
    w, h = img.size
    ratio = w / h
    if abs(ratio - target_ratio) < 1e-3:
        return img
    if ratio > target_ratio:      # 太宽 → 裁左右
        nw = int(h * target_ratio)
        x0 = (w - nw) // 2
        box = (x0, 0, x0 + nw, h)
    else:                          # 太高 → 裁上下（保头部）
        nh = int(w / target_ratio)
        cy = int(h * focus_y)
        y0 = max(0, min(h - nh, cy - nh // 2))
        box = (0, y0, w, y0 + nh)
    return img.crop(box)


def resize_for_print(img: Image.Image, size_mm: tuple, dpi: int = DPI) -> Image.Image:
    tw, th = size_mm
    px = (max(1, round(tw / 25.4 * dpi)), max(1, round(th / 25.4 * dpi)))
    return img.resize(px, Image.LANCZOS)


def layout_sheet(photos: list, sheet_mm: tuple = SIX_INCH_MM, gap_mm: float = 2.0,
                 cut_lines: bool = True, dpi: int = PRINT_DPI) -> Image.Image:
    """把同一张证件照铺满 6 寸照纸（自动行列数 + 2mm 裁剪间隙 + 裁剪线）"""
    pw, ph = photos[0].size
    sw = round(sheet_mm[0] / 25.4 * dpi)
    sh = round(sheet_mm[1] / 25.4 * dpi)
    gap = round(gap_mm / 25.4 * dpi)
    cols = max(1, int((sw + gap) // (pw + gap)))
    rows = max(1, int((sh + gap) // (ph + gap)))
    if cols * rows == 0:
        raise UserError("照片尺寸过大，无法排版")
    used_w = cols * pw + (cols - 1) * gap
    used_h = rows * ph + (rows - 1) * gap
    if used_w > sw or used_h > sh:
        cols = max(1, cols - 1)
        rows = max(1, rows - 1)
        used_w = cols * pw + (cols - 1) * gap
        used_h = rows * ph + (rows - 1) * gap
    sheet = Image.new("RGB", (sw, sh), "white")
    ox = (sw - used_w) // 2
    oy = (sh - used_h) // 2
    for r in range(rows):
        for c in range(cols):
            x = ox + c * (pw + gap)
            y = oy + r * (ph + gap)
            sheet.paste(photos[0], (x, y))
    if cut_lines:
        d = ImageDraw.Draw(sheet)
        line_c = (200, 200, 205)
        for c in range(cols + 1):
            x = ox + c * (pw + gap) - (gap // 2 if c else 0)
            if c == cols:
                x = ox + used_w + gap // 2
            d.line([(x, max(0, oy - gap)), (x, min(sh - 1, oy + used_h + gap))],
                   fill=line_c, width=1)
        for r in range(rows + 1):
            y = oy + r * (ph + gap) - (gap // 2 if r else 0)
            if r == rows:
                y = oy + used_h + gap // 2
            d.line([(max(0, ox - gap), y), (min(sw - 1, ox + used_w + gap), y)],
                   fill=line_c, width=1)
    return sheet


def save_pdf(sheets: list, path: str):
    """多张 6 寸排版图合成打印 PDF（页面尺寸=纸张 mm）"""
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    doc = fitz.open()
    for sheet in sheets:
        w_pt = sheet.width / PRINT_DPI * 72
        h_pt = sheet.height / PRINT_DPI * 72
        page = doc.new_page(width=w_pt, height=h_pt)
        import tempfile
        tmp = path + f".tmp{math.floor(sheet.width * sheet.height)}.png"
        sheet.save(tmp)
        try:
            page.insert_image(fitz.Rect(0, 0, w_pt, h_pt), filename=tmp)
        finally:
            try:
                os.remove(tmp)
            except OSError:
                pass
    doc.save(path)
    doc.close()


def make_id_photo(src: str, out_dir: str, color: str, size_name: str,
                  tolerance: int = 42, feather: float = 2.0,
                  with_sheet: bool = True, conflict: str = "rename",
                  mode: str = "ai", edge: float = 0.10) -> tuple[str, str]:
    """一键证件照：抠图换底 → 裁剪 → 单张 + 排版图 + 打印 PDF。
    mode: "ai"=U²-Net 人像抠图（推荐，复杂背景可用）；"color"=颜色识别（纯色底快速）"""
    from .common import resolve_conflict
    if size_name not in PHOTO_SIZES:
        raise UserError(f"未知尺寸：{size_name}")
    size_mm = PHOTO_SIZES[size_name]
    if not os.path.exists(src):
        raise UserError(f"文件不存在：{src}")
    try:
        img = Image.open(src)
    except Exception as e:
        raise UserError(f"无法打开图片：{e}")
    stem = os.path.splitext(os.path.basename(src))[0]
    tag = size_name.split(" ")[0]
    bg_mode_used = mode
    try:
        if mode == "ai":
            try:
                bg_swapped = replace_background_ai(img, color, feather, edge)
            except UserError:
                raise
            except Exception:
                bg_mode_used = "color"      # 模型异常时自动回退颜色识别
                bg_swapped = replace_background(img, color, tolerance, feather)
        else:
            bg_swapped = replace_background(img, color, tolerance, feather)
    except UserError:
        raise
    except Exception as e:
        raise UserError(f"换底色失败：{e}")
    cropped = crop_to_size(bg_swapped, size_mm)
    single = resize_for_print(cropped, size_mm)
    p1 = resolve_conflict(os.path.join(out_dir, f"{stem}_{tag}_{color.lstrip('#')}.png"),
                          conflict)
    single.save(p1)
    mode_txt = "AI 抠图" if bg_mode_used == "ai" else "颜色识别"
    main, msg = p1, f"单张 {single.width}×{single.height}px · {mode_txt}"
    if with_sheet:
        sheet = layout_sheet([single])
        p2 = resolve_conflict(os.path.join(out_dir, f"{stem}_{tag}_6寸排版.png"),
                              conflict)
        sheet.save(p2)
        p3 = resolve_conflict(os.path.join(out_dir, f"{stem}_{tag}_打印.pdf"), conflict)
        save_pdf([sheet], p3)
        msg += f" · 6寸排版（{single.width}×{single.height}px 网格）· 打印 PDF"
    return main, msg
