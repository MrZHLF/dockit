# -*- coding: utf-8 -*-
"""生成 DocKit 图标候选方案（高分辨率超采样绘制，保证小尺寸清晰）。"""
from PIL import Image, ImageDraw
import math
from pathlib import Path

OUT = Path(__file__).parent
BASE = 256
SS = 4                      # 超采样倍数
S = BASE * SS

BLUE1 = (46, 107, 230, 255)   # #2E6BE6
BLUE2 = (30, 79, 191, 255)    # #1E4FBF
WHITE = (255, 255, 255, 255)
PAPER = (255, 255, 255, 255)
FOLD = (183, 209, 250, 255)
LINE = (138, 179, 240, 255)
ORANGE = (255, 138, 61, 255)
ORANGE_D = (232, 97, 28, 255)


def gradient_rounded(size, c1, c2, radius):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=255)
    grad = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for y in range(size):
        t = y / (size - 1)
        gd.line([(0, y), (size, y)], fill=tuple(int(c1[i] * (1 - t) + c2[i] * t) for i in range(4)))
    img.paste(grad, (0, 0), mask)
    return img


def doc(draw, x, y, w, h, fold, color=PAPER, fold_color=FOLD, lines=3):
    pts = [(x, y), (x + w - fold, y), (x + w, y + fold), (x + w, y + h), (x, y + h)]
    draw.polygon(pts, fill=color)
    draw.polygon([(x + w - fold, y), (x + w, y + fold), (x + w - fold, y + fold)], fill=fold_color)
    if lines:
        lx = x + int(w * 0.20)
        lw = int(w * 0.58)
        top = y + int(h * 0.34)
        gap = int(h * 0.155)
        lh = max(4, int(h * 0.055))
        for i in range(lines):
            yy = top + i * gap
            draw.rounded_rectangle([lx, yy, lx + lw, yy + lh], radius=lh // 2, fill=LINE)


def gear(draw, cx, cy, ro, ri, teeth, fill, hole_color):
    pts = []
    for i in range(teeth):
        a0 = 2 * math.pi * i / teeth
        for frac, r in ((0.00, ri), (0.14, ro), (0.52, ro), (0.66, ri)):
            a = a0 + frac * 2 * math.pi / teeth
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    draw.polygon(pts, fill=fill)
    hr = int(ri * 0.42)
    draw.ellipse([cx - hr, cy - hr, cx + hr, cy + hr], fill=hole_color)


def base():
    return gradient_rounded(S, BLUE1, BLUE2, int(S * 0.22))


def plan_a():
    """方案 A：文档 + 折角 + 三条粗线 + 右下橙色对勾（经典，线条加粗）。"""
    img = base()
    d = ImageDraw.Draw(img)
    dw, dh = int(S * 0.50), int(S * 0.60)
    dx, dy = int(S * 0.24), int(S * 0.20)
    doc(d, dx, dy, dw, dh, int(S * 0.11), lines=3)
    cx, cy, r = int(S * 0.70), int(S * 0.70), int(S * 0.19)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ORANGE)
    d.line([(cx - r // 2, cy), (cx - r // 6, cy + r // 2), (cx + r // 2, cy - r // 2)],
           fill=WHITE, width=int(S * 0.045), joint="curve")
    return img


def plan_b():
    """方案 B：三张错落叠放的文档，最上层带折角与一条粗线（层次辨识度高）。"""
    img = base()
    d = ImageDraw.Draw(img)
    dw, dh = int(S * 0.46), int(S * 0.55)
    # 后两张（浅蓝）
    back = (170, 205, 252, 255)
    for off, col in ((0.30, (150, 190, 248, 255)), (0.24, (198, 221, 253, 255))):
        x = int(S * off)
        y = int(S * (0.20 - (off - 0.24) * 0.5))
        doc(d, x, y, dw, dh, int(S * 0.09), color=col, fold_color=(225, 238, 255, 255), lines=0)
    # 最上层白文档
    doc(d, int(S * 0.18), int(S * 0.24), dw, dh, int(S * 0.10), lines=2)
    return img


def plan_c():
    """方案 C：文档 + 橙色齿轮（工具箱意象，粗线条）。"""
    img = base()
    d = ImageDraw.Draw(img)
    dw, dh = int(S * 0.52), int(S * 0.60)
    dx, dy = int(S * 0.23), int(S * 0.19)
    doc(d, dx, dy, dw, dh, int(S * 0.11), lines=2)
    gear(d, int(S * 0.66), int(S * 0.66), int(S * 0.185), int(S * 0.135), 8, ORANGE, BLUE2)
    return img


def make_preview(imgs):
    """拼一张对比图：每方案 256 大图 + 16/32/48 小尺寸放大模拟桌面。"""
    cell_w, cell_h = 340, 640
    canvas = Image.new("RGB", (cell_w * 3, cell_h), (245, 246, 250))
    d = ImageDraw.Draw(canvas)
    labels = {"A 文档+对勾": "A  Doc + Check", "B 叠层文档": "B  Stacked Docs", "C 文档+齿轮": "C  Doc + Gear"}
    for i, (name, im) in enumerate(imgs.items()):
        ox = i * cell_w
        big = im.resize((256, 256), Image.LANCZOS).convert("RGB")
        canvas.paste(big, (ox + 42, 36))
        d.text((ox + 42, 14), labels[name], fill=(30, 35, 45))
        y = 316
        for px, zoom in ((16, 12), (32, 6), (48, 4)):
            small = im.resize((px, px), Image.LANCZOS).convert("RGB")
            big_small = small.resize((px * zoom, px * zoom), Image.NEAREST)
            canvas.paste(big_small, (ox + 42, y))
            d.text((ox + 42 + px * zoom + 8, y + 20), f"{px}px", fill=(90, 96, 108))
            y += px * zoom + 26
    canvas.save(OUT / "icon_candidates.png")
    print("候选对比图:", OUT / "icon_candidates.png")


if __name__ == "__main__":
    plans = {"A 文档+对勾": plan_a, "B 叠层文档": plan_b, "C 文档+齿轮": plan_c}
    imgs = {}
    for name, fn in plans.items():
        im = fn()
        imgs[name] = im
        im.resize((BASE, BASE), Image.LANCZOS).save(OUT / f"candidate_{name[0].lower()}_256.png")
    make_preview(imgs)
