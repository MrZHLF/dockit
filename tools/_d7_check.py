# -*- coding: utf-8 -*-
import os, sys
os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["APPDATA"] = os.path.abspath("tools/_tmp_appdata")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PySide6.QtWidgets import QApplication
app = QApplication([])
from app.core.doodle_templates import CATEGORIES, line_layer
names = [n for lst in CATEGORIES.values() for n in lst]
bad = [n for n in names if line_layer(n).isNull()]
dupes = [n for n in set(names) if names.count(n) > 1]
print(f"模板 {len(names)} 张 / {len(CATEGORIES)} 类, 失败: {bad}, 重复: {dupes}")
from PIL import Image
new_names = ["海豚", "骆驼", "猴子", "狐狸", "绵羊", "海星", "蜘蛛",
             "出租车", "轮船", "拖拉机", "柳树", "稻草人", "雪山",
             "冰箱", "洗衣机", "沙发", "礼物盒", "嫩芽", "银杏叶", "雪花"]
cw, chh = 170, 236
import math
rows_n = math.ceil(len(new_names) / 5)
sheet = Image.new("RGB", (5*cw, rows_n*chh), (255,255,255))
for i, n in enumerate(new_names):
    img = line_layer(n)
    f = f"tools/_d7_{n}.png"
    img.save(f)
    im2 = Image.open(f).convert("RGBA").resize((cw-10, chh-10))
    bg = Image.new("RGBA", im2.size, (255,255,255,255))
    bg.alpha_composite(im2)
    sheet.paste(bg.convert("RGB"), ((i%5)*cw+5, (i//5)*chh+5))
sheet.save("tools/_d7_new.png")
print("新模板拼图完成")
