# -*- coding: utf-8 -*-
"""二维码生成（纯本地，基于 qrcode + Pillow）"""
import qrcode
from PIL import Image
from qrcode.constants import ERROR_CORRECT_H, ERROR_CORRECT_L, ERROR_CORRECT_M, ERROR_CORRECT_Q

LEVELS = {"L（低，容错 7%）": ERROR_CORRECT_L, "M（中，容错 15%）": ERROR_CORRECT_M,
          "Q（较高，容错 25%）": ERROR_CORRECT_Q, "H（高，容错 30%）": ERROR_CORRECT_H}


def make_qr(text: str, px: int = 512, level=ERROR_CORRECT_M,
            fg: str = "#111111", bg: str = "#FFFFFF"):
    if not text.strip():
        raise ValueError("请输入二维码内容")
    qr = qrcode.QRCode(version=None, error_correction=level, box_size=12, border=3)
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color=fg, back_color=bg).convert("RGB")
    if img.size[0] != px:
        img = img.resize((px, px), Image.LANCZOS)
    return img
