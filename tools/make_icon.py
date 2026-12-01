# -*- coding: utf-8 -*-
"""生成应用 .ico 图标（多种尺寸，基于 brand_pixmap 程序化绘制）"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtWidgets import QApplication

ASSETS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def main():
    app = QApplication([])
    from app.ui.appicon import brand_pixmap
    from PySide6.QtCore import Qt

    os.makedirs(ASSETS, exist_ok=True)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    from PIL import Image
    imgs = []
    for s in sizes:
        pm = brand_pixmap(s)
        pm.save(os.path.join(ASSETS, f"icon_{s}.png"), "PNG")
        # Qt pixmap → PNG bytes → PIL
        from PySide6.QtCore import QBuffer, QByteArray
        ba = QByteArray()
        buf = QBuffer(ba)
        buf.open(QBuffer.WriteOnly)
        pm.save(buf, "PNG")
        import io
        img = Image.open(io.BytesIO(bytes(ba))).convert("RGBA")
        imgs.append(img)
    ico_path = os.path.join(ASSETS, "dockit.ico")
    imgs[0].save(ico_path, format="ICO",
                 sizes=[(s, s) for s in sizes], append_images=imgs[1:])
    print(f"icon written: {ico_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
