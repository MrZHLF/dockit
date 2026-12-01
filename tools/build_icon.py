# -*- coding: utf-8 -*-
"""正式生成 DocKit 图标（方案 A）：从 1024 高清原图降采样出全套尺寸 + 多帧 ICO。"""
from PIL import Image
from pathlib import Path
import shutil
import sys

sys.path.insert(0, str(Path(__file__).parent))
from gen_icon_candidates import plan_a

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
BACKUP = ROOT / "tools" / "icon_backup"
SIZES = [16, 24, 32, 48, 64, 128, 256]


def main():
    BACKUP.mkdir(parents=True, exist_ok=True)
    ico_old = ASSETS / "dockit.ico"
    if ico_old.exists() and not (BACKUP / "dockit.ico").exists():
        shutil.copy2(ico_old, BACKUP / "dockit.ico")
        print("已备份原 ico 到", BACKUP / "dockit.ico")

    hi = plan_a()   # 1024x1024 RGBA
    print("高清原图:", hi.size)

    frames = []
    for s in SIZES:
        im = hi.resize((s, s), Image.LANCZOS)
        im.save(ASSETS / f"icon_{s}.png")
        frames.append(im)

    # 多帧 ICO：以最大图为源，sizes 让 PIL 自动降采样生成每一帧
    ico_path = ASSETS / "dockit.ico"
    frames[-1].save(
        ico_path, format="ICO",
        sizes=[(s, s) for s in SIZES],
    )

    chk = Image.open(ico_path)
    print("新 ico:", ico_path, "| 帧尺寸:", sorted(chk.ico.sizes()))


if __name__ == "__main__":
    main()
