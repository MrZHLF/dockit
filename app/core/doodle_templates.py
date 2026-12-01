# -*- coding: utf-8 -*-
"""涂鸦涂色本：内置线稿模板库（程序化生成，无需外部素材）。

设计约定：
- 每张模板 = 白底 + 深灰粗线条（QPainterPath），适合儿童涂色与打印；
- 线稿单独以「带透明度的线层」导出（line_layer），画布合成顺序：
  白纸 → 涂色层 → 线稿层，保证涂色不会盖住轮廓；
- 油漆桶填色以线稿为边界（见 ui/pages/doodle.py 的 flood fill）。
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen

CANVAS_W, CANVAS_H = 1080, 1528         # 逻辑分辨率（A4 比例近似）
LOGIC_W, LOGIC_H = 720, 1000            # 模板绘制用的逻辑坐标空间
_TPL_SCALE = CANVAS_W / LOGIC_W         # 1.5
INK = QColor("#3A3F47")                 # 线稿颜色（深灰，比纯黑柔和）
PEN_W = 6.0                             # 线宽（逻辑像素）

# 分类 → 模板名列表（顺序即展示顺序）
CATEGORIES: dict[str, list[str]] = {
    "动物": ["小猫", "金鱼", "蝴蝶", "小兔", "小鸡", "小狗", "熊猫", "螃蟹",
             "小熊", "小猪", "青蛙", "企鹅", "蜗牛", "狮子", "猫头鹰",
             "海龟", "小鹿", "大象", "章鱼", "蜜蜂", "刺猬", "小鼠",
             "海豚", "骆驼", "猴子", "狐狸", "绵羊", "海星", "蜘蛛",
             "恐龙", "小马", "松鼠", "鲸鱼", "瓢虫", "河马"],
    "交通": ["小汽车", "火箭", "小船", "飞机",
             "火车", "公交车", "自行车", "直升机",
             "热气球", "潜水艇", "摩托车", "货车",
             "出租车", "轮船", "拖拉机",
             "挖掘机", "消防车", "帆船"],
    "自然": ["大树", "太阳", "花朵", "蘑菇", "彩虹",
             "云朵", "山峰", "郁金香", "松树",
             "椰子树", "荷花", "竹子", "仙人掌",
             "柳树", "稻草人", "雪山",
             "向日葵", "海浪"],
    "生活": ["房子", "蛋糕", "爱心", "星星", "冰淇淋", "雨伞",
             "机器人", "闹钟", "气球", "茶杯", "书本",
             "电视", "台灯", "荷包蛋", "帽子",
             "冰箱", "洗衣机", "沙发",
             "甜甜圈", "汉堡", "铅笔", "书包"],
    "节日": ["圣诞树", "灯笼", "圣诞袜", "烟花", "月亮",
             "红包", "汤圆", "粽子", "礼物盒",
             "月饼", "铃铛", "糖葫芦"],
    "四季": ["风筝", "西瓜", "南瓜", "雪人", "冰棍", "枫叶", "手套",
             "燕子", "汽水", "麦穗", "嫩芽", "银杏叶", "雪花",
             "樱花", "雪橇"],
}


def _pen() -> QPen:
    pen = QPen(INK, PEN_W)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def _path() -> QPainterPath:
    return QPainterPath()


# ---------------------------------------------------------------- 各模板绘制
# 统一在 720x1000 逻辑坐标系内作画，画在中央 ~640x760 区域

def _cat(p: QPainter):
    # 头
    p.drawEllipse(QPointF(360, 480), 200, 185)
    # 耳朵（三角）
    for sx in (-1, 1):
        ear = _path()
        ear.moveTo(360 + sx * 78, 350)
        ear.lineTo(360 + sx * 165, 262)
        ear.lineTo(360 + sx * 178, 400)
        p.drawPath(ear)
    # 眼睛
    for sx in (-1, 1):
        p.save()
        p.setBrush(INK)
        p.drawEllipse(QPointF(360 + sx * 74, 455), 16, 20)
        p.restore()
    # 鼻子
    nose = _path()
    nose.moveTo(345, 522)
    nose.lineTo(375, 522)
    nose.lineTo(360, 542)
    nose.closeSubpath()
    p.drawPath(nose)
    # 嘴（w 形）
    mouth = _path()
    mouth.moveTo(360, 542)
    mouth.quadTo(330, 570, 302, 552)
    mouth.moveTo(360, 542)
    mouth.quadTo(390, 570, 418, 552)
    p.drawPath(mouth)
    # 胡须
    for sy in (-1, 1):
        for dy in (-14, 6, 26):
            w = _path()
            w.moveTo(360 - sy * 108, 520 + dy * sy)
            w.lineTo(360 - sy * 205, 508 + dy * sy * 1.6)
            p.drawPath(w)
    # 腮红圈
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 138, 520), 22, 14)


def _fish(p: QPainter):
    # 身体（椭圆）
    p.drawEllipse(QPointF(340, 500), 175, 110)
    # 尾巴（三角燕尾）
    tail = _path()
    tail.moveTo(505, 500)
    tail.lineTo(615, 420)
    tail.lineTo(590, 500)
    tail.lineTo(615, 580)
    tail.closeSubpath()
    p.drawPath(tail)
    # 嘴
    p.drawArc(QRectF(160, 495, 30, 26), 90 * 16, 180 * 16)
    # 眼睛
    p.save()
    p.setBrush(INK)
    p.drawEllipse(QPointF(232, 470), 14, 16)
    p.restore()
    # 鱼鳍
    fin = _path()
    fin.moveTo(320, 415)
    fin.quadTo(360, 350, 420, 408)
    p.drawPath(fin)
    fin2 = _path()
    fin2.moveTo(330, 588)
    fin2.quadTo(370, 650, 430, 592)
    p.drawPath(fin2)
    # 鳞片（三排小弧）
    for row, y in enumerate((470, 510, 550)):
        for i in range(4):
            x = 300 + i * 62 + row * 16
            p.drawArc(QRectF(x, y, 44, 30), 180 * 16, 180 * 16)
    # 气泡
    for bx, by, r in ((640, 330, 18), (668, 270, 12), (630, 225, 9)):
        p.drawEllipse(QPointF(bx, by), r, r)


def _butterfly(p: QPainter):
    # 翅膀（上大下小，左右对称）
    for sx in (-1, 1):
        wing = QPainterPath()
        wing.addEllipse(QPointF(360 + sx * 130, 420), 150, 120)
        p.drawPath(wing)
        wing2 = QPainterPath()
        wing2.addEllipse(QPointF(360 + sx * 100, 610), 110, 92)
        p.drawPath(wing2)
        # 翅膀斑点
        p.save()
        p.drawEllipse(QPointF(360 + sx * 140, 415), 34, 28)
        p.drawEllipse(QPointF(360 + sx * 100, 615), 24, 20)
        p.restore()
    # 身体
    body = QPainterPath()
    body.addRoundedRect(QRectF(342, 400, 36, 290), 18, 18)
    p.drawPath(body)
    # 头 + 触角
    p.drawEllipse(QPointF(360, 372), 26, 26)
    for sx in (-1, 1):
        ant = _path()
        ant.moveTo(360 + sx * 12, 352)
        ant.quadTo(360 + sx * 60, 280, 360 + sx * 96, 258)
        p.drawPath(ant)
        p.save()
        p.setBrush(INK)
        p.drawEllipse(QPointF(360 + sx * 96, 258), 9, 9)
        p.restore()


def _car(p: QPainter):
    # 车身
    body = QPainterPath()
    body.addRoundedRect(QRectF(150, 520, 420, 130), 34, 34)
    p.drawPath(body)
    # 车舱
    cab = _path()
    cab.moveTo(235, 520)
    cab.lineTo(285, 410)
    cab.lineTo(470, 410)
    cab.lineTo(520, 520)
    p.drawPath(cab)
    # 车窗
    p.drawLine(360, 415, 360, 518)
    p.drawLine(300, 520, 300, 445)
    p.drawLine(430, 520, 430, 445)
    # 车灯
    p.drawEllipse(QPointF(178, 552), 20, 14)
    p.drawRect(QRectF(528, 540, 34, 18))
    # 车轮
    for wx in (255, 480):
        p.drawEllipse(QPointF(wx, 668), 52, 52)
        p.drawEllipse(QPointF(wx, 668), 24, 24)
    # 地面线
    p.drawLine(120, 726, 620, 726)


def _rocket(p: QPainter):
    # 箭体（圆头柱）
    body = _path()
    body.moveTo(300, 560)
    body.lineTo(300, 350)
    body.quadTo(360, 205, 420, 350)
    body.lineTo(420, 560)
    p.drawPath(body)
    p.drawLine(300, 560, 420, 560)
    # 舷窗
    p.drawEllipse(QPointF(360, 380), 34, 34)
    # 尾翼
    for sx in (-1, 1):
        fin = _path()
        fin.moveTo(300 + (0 if sx < 0 else 120), 470)
        fin.lineTo(300 + sx * 92, 620)
        fin.lineTo(300 + (0 if sx < 0 else 120), 600)
        p.drawPath(fin)
    # 喷口 + 火焰
    p.drawRect(QRectF(322, 560, 76, 26))
    flame = _path()
    flame.moveTo(322, 592)
    flame.quadTo(360, 700, 398, 592)
    p.drawPath(flame)
    inner = _path()
    inner.moveTo(344, 592)
    inner.quadTo(360, 655, 376, 592)
    p.drawPath(inner)
    # 星星点缀
    for x, y, r in ((232, 300, 12), (505, 330, 9), (215, 480, 8), (520, 500, 12)):
        p.drawEllipse(QPointF(x, y), r, r)


def _tree(p: QPainter):
    # 树冠（云朵形：三个圆弧拼接）
    crown = _path()
    crown.addEllipse(QPointF(360, 400), 190, 165)
    p.drawPath(crown)
    p.drawEllipse(QPointF(255, 470), 110, 100)
    p.drawEllipse(QPointF(465, 470), 110, 100)
    # 树干
    trunk = _path()
    trunk.moveTo(330, 560)
    trunk.lineTo(322, 780)
    trunk.lineTo(398, 780)
    trunk.lineTo(390, 560)
    p.drawPath(trunk)
    # 地面
    p.drawLine(150, 786, 570, 786)
    # 苹果
    for x, y in ((300, 395), (430, 430), (360, 320)):
        p.drawEllipse(QPointF(x, y), 26, 24)
        p.drawLine(x, y - 24, x, y - 38)


def _sun(p: QPainter):
    p.drawEllipse(QPointF(360, 480), 150, 150)
    # 光芒（8 向，短线）
    import math
    for i in range(8):
        a = math.pi / 4 * i
        x1 = 360 + math.cos(a) * 175
        y1 = 480 + math.sin(a) * 175
        x2 = 360 + math.cos(a) * 240
        y2 = 480 + math.sin(a) * 240
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
    # 笑脸
    p.save()
    p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 52, 445), 12, 16)
    p.restore()
    smile = _path()
    smile.moveTo(300, 515)
    smile.quadTo(360, 575, 420, 515)
    p.drawPath(smile)


def _flower(p: QPainter):
    import math
    # 花瓣（8 椭圆环绕）
    for i in range(8):
        a = math.pi / 4 * i
        cx = 360 + math.cos(a) * 118
        cy = 430 + math.sin(a) * 118
        p.save()
        p.translate(cx, cy)
        p.rotate(math.degrees(a) + 90)
        p.drawEllipse(QPointF(0, 0), 62, 40)
        p.restore()
    # 花芯
    p.drawEllipse(QPointF(360, 430), 58, 58)
    # 花芯网点
    for dx, dy in ((-18, -14), (16, -16), (0, 0), (-16, 18), (18, 16)):
        p.drawEllipse(QPointF(360 + dx, 430 + dy), 6, 6)
    # 茎与叶
    stem = _path()
    stem.moveTo(360, 548)
    stem.quadTo(345, 680, 362, 800)
    p.drawPath(stem)
    leaf = _path()
    leaf.moveTo(358, 660)
    leaf.quadTo(280, 620, 262, 700)
    leaf.quadTo(320, 730, 358, 672)
    p.drawPath(leaf)
    leaf2 = _path()
    leaf2.moveTo(362, 730)
    leaf2.quadTo(440, 690, 458, 770)
    leaf2.quadTo(400, 800, 362, 742)
    p.drawPath(leaf2)


def _house(p: QPainter):
    # 屋身
    p.drawRect(QRectF(200, 500, 320, 260))
    # 屋顶
    roof = _path()
    roof.moveTo(168, 500)
    roof.lineTo(360, 340)
    roof.lineTo(552, 500)
    p.drawPath(roof)
    # 门
    door = QPainterPath()
    door.addRoundedRect(QRectF(330, 620, 74, 140), 8, 8)
    p.drawPath(door)
    p.drawEllipse(QPointF(392, 692), 6, 6)
    # 窗户 + 十字
    p.drawRect(QRectF(238, 560, 84, 84))
    p.drawLine(280, 560, 280, 644)
    p.drawLine(238, 602, 322, 602)
    # 烟囱
    p.drawRect(QRectF(452, 366, 44, 84))
    # 炊烟
    for i, dy in enumerate((0, -26, -52)):
        sm = _path()
        sm.moveTo(474, 356 + dy)
        sm.quadTo(458, 336 + dy, 474, 316 + dy)
        p.drawPath(sm)
    # 地面
    p.drawLine(140, 760, 590, 760)


def _cake(p: QPainter):
    # 两层蛋糕
    layer1 = QPainterPath()
    layer1.addRoundedRect(QRectF(210, 560, 300, 120), 16, 16)
    p.drawPath(layer1)
    layer2 = QPainterPath()
    layer2.addRoundedRect(QRectF(255, 440, 210, 120), 16, 16)
    p.drawPath(layer2)
    # 奶油波浪
    for i in range(4):
        x = 222 + i * 72
        wave = _path()
        wave.moveTo(x, 560)
        wave.quadTo(x + 18, 538, x + 36, 560)
        p.drawPath(wave)
    for i in range(3):
        x = 266 + i * 62
        wave = _path()
        wave.moveTo(x, 440)
        wave.quadTo(x + 16, 420, x + 32, 440)
        p.drawPath(wave)
    # 蜡烛 + 火苗
    for i in range(3):
        x = 292 + i * 68
        p.drawLine(x, 440, x, 382)
        p.drawEllipse(QPointF(x, 366), 11, 14)
    # 顶部樱桃
    p.drawEllipse(QPointF(360, 416), 16, 16)
    # 盘子
    p.drawEllipse(QPointF(360, 702), 190, 26)
    p.drawEllipse(QPointF(360, 702), 120, 16)


def _heart(p: QPainter):
    path = _path()
    path.moveTo(360, 720)
    path.quadTo(150, 560, 150, 415)
    path.quadTo(150, 280, 270, 280)
    path.quadTo(330, 280, 360, 340)
    path.quadTo(390, 280, 450, 280)
    path.quadTo(570, 280, 570, 415)
    path.quadTo(570, 560, 360, 720)
    p.drawPath(path)
    # 内层小心
    inner = _path()
    inner.moveTo(360, 640)
    inner.quadTo(215, 530, 215, 425)
    inner.quadTo(215, 330, 300, 330)
    inner.quadTo(338, 330, 360, 372)
    inner.quadTo(382, 330, 420, 330)
    inner.quadTo(505, 330, 505, 425)
    inner.quadTo(505, 530, 360, 640)
    p.drawPath(inner)


def _star(p: QPainter):
    import math
    cx, cy, r1, r2 = 360, 500, 210, 92
    pts = []
    for i in range(10):
        a = -math.pi / 2 + math.pi / 5 * i
        r = r1 if i % 2 == 0 else r2
        pts.append(QPointF(cx + math.cos(a) * r, cy + math.sin(a) * r))
    path = _path()
    path.moveTo(pts[0])
    for pt in pts[1:]:
        path.lineTo(pt)
    path.closeSubpath()
    p.drawPath(path)
    # 内部小星星
    r1b, r2b = 105, 46
    pts2 = []
    for i in range(10):
        a = -math.pi / 2 + math.pi / 5 * i
        r = r1b if i % 2 == 0 else r2b
        pts2.append(QPointF(cx + math.cos(a) * r, cy + math.sin(a) * r))
    path2 = _path()
    path2.moveTo(pts2[0])
    for pt in pts2[1:]:
        path2.lineTo(pt)
    path2.closeSubpath()
    p.drawPath(path2)


# ---------------- v1.45 新增模板 ----------------

def _bunny(p: QPainter):
    p.drawEllipse(QPointF(360, 520), 175, 160)
    for sx in (-1, 1):
        ear = QPainterPath()
        ear.addEllipse(QPointF(360 + sx * 82, 300), 46, 118)
        p.drawPath(ear)
        ear_in = QPainterPath()
        ear_in.addEllipse(QPointF(360 + sx * 82, 305), 24, 82)
        p.drawPath(ear_in)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 66, 498), 14, 18)
    p.restore()
    nose = _path()
    nose.moveTo(346, 560); nose.lineTo(374, 560); nose.lineTo(360, 580)
    nose.closeSubpath(); p.drawPath(nose)
    mouth = _path()
    mouth.moveTo(360, 580); mouth.quadTo(332, 606, 306, 590)
    mouth.moveTo(360, 580); mouth.quadTo(388, 606, 414, 590)
    p.drawPath(mouth)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 122, 566), 22, 14)
    tooth = _path()
    tooth.moveTo(348, 596); tooth.lineTo(348, 622)
    tooth.lineTo(372, 622); tooth.lineTo(372, 596)
    p.drawPath(tooth)


def _chick(p: QPainter):
    p.drawEllipse(QPointF(360, 520), 165, 158)
    hair = _path()
    hair.moveTo(338, 366); hair.quadTo(360, 320, 386, 362)
    p.drawPath(hair)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 60, 490), 13, 17)
    p.restore()
    beak = _path()
    beak.moveTo(340, 535); beak.lineTo(380, 535); beak.lineTo(360, 568)
    beak.closeSubpath(); p.drawPath(beak)
    wing = _path()
    wing.moveTo(232, 520); wing.quadTo(180, 560, 240, 606)
    wing.quadTo(268, 570, 250, 528)
    p.drawPath(wing)
    belly = _path()
    belly.moveTo(300, 640); belly.quadTo(360, 668, 424, 638)
    p.drawPath(belly)
    for sx in (-1, 1):
        f = _path()
        f.moveTo(360 + sx * 40, 678); f.lineTo(360 + sx * 40, 726)
        f.moveTo(360 + sx * 40, 726); f.lineTo(360 + sx * 18, 746)
        f.moveTo(360 + sx * 40, 726); f.lineTo(360 + sx * 40, 750)
        f.moveTo(360 + sx * 40, 726); f.lineTo(360 + sx * 62, 746)
        p.drawPath(f)
    p.drawArc(QRectF(180, 736, 360, 60), 180 * 16, 180 * 16)


def _dog(p: QPainter):
    p.drawEllipse(QPointF(360, 500), 180, 165)
    for sx in (-1, 1):
        ear = QPainterPath()
        ear.addEllipse(QPointF(360 + sx * 172, 462), 52, 96)
        p.drawPath(ear)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 72, 470), 14, 18)
    p.restore()
    nose = QPainterPath()
    nose.addEllipse(QPointF(360, 540), 26, 20)
    p.drawPath(nose)
    mouth = _path()
    mouth.moveTo(360, 560); mouth.quadTo(334, 592, 306, 574)
    mouth.moveTo(360, 560); mouth.quadTo(386, 592, 414, 574)
    p.drawPath(mouth)
    tongue = QPainterPath()
    tongue.addEllipse(QPointF(360, 606), 20, 26)
    p.drawPath(tongue)
    p.drawEllipse(QPointF(292, 430), 26, 20)
    p.drawEllipse(QPointF(440, 580), 22, 16)


def _panda(p: QPainter):
    p.drawEllipse(QPointF(360, 510), 190, 172)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 148, 372), 52, 52)
    for sx in (-1, 1):
        p.save()
        p.translate(360 + sx * 82, 490); p.rotate(sx * 22)
        p.drawEllipse(QPointF(0, 0), 46, 58)
        p.restore()
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 82, 492), 13, 16)
    p.restore()
    nose = QPainterPath()
    nose.addEllipse(QPointF(360, 566), 24, 18)
    p.drawPath(nose)
    mouth = _path()
    mouth.moveTo(360, 584); mouth.quadTo(334, 614, 306, 596)
    mouth.moveTo(360, 584); mouth.quadTo(386, 614, 414, 596)
    p.drawPath(mouth)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 130, 574), 22, 14)


def _boat(p: QPainter):
    hull = _path()
    hull.moveTo(170, 600); hull.lineTo(230, 700); hull.lineTo(490, 700)
    hull.lineTo(550, 600); hull.closeSubpath(); p.drawPath(hull)
    p.drawLine(360, 600, 360, 300)
    sail = _path()
    sail.moveTo(375, 320); sail.lineTo(540, 560); sail.lineTo(375, 560)
    sail.closeSubpath(); p.drawPath(sail)
    sail2 = _path()
    sail2.moveTo(345, 340); sail2.lineTo(230, 555); sail2.lineTo(345, 555)
    sail2.closeSubpath(); p.drawPath(sail2)
    flag = _path()
    flag.moveTo(360, 300); flag.lineTo(430, 322); flag.lineTo(360, 344)
    p.drawPath(flag)
    for y in (730, 776):
        wave = _path()
        wave.moveTo(160, y)
        for k in range(4):
            x0 = 160 + k * 118
            wave.quadTo(x0 + 30, y - 24, x0 + 59, y)
            wave.moveTo(x0 + 59, y)
        p.drawPath(wave)
    p.drawArc(QRectF(520, 240, 90, 90), 90 * 16, 90 * 16)


def _plane(p: QPainter):
    body = QPainterPath()
    body.addEllipse(QPointF(360, 500), 230, 62)
    p.drawPath(body)
    p.drawArc(QRectF(150, 455, 60, 60), 90 * 16, 180 * 16)
    for sy in (-1, 1):
        wing = _path()
        wing.moveTo(370, 500 + sy * 30)
        wing.lineTo(470, 500 + sy * 190)
        wing.lineTo(360, 500 + sy * 44)
        p.drawPath(wing)
    tail = _path()
    tail.moveTo(540, 478); tail.lineTo(604, 400); tail.lineTo(585, 490)
    p.drawPath(tail)
    p.save(); p.setBrush(INK)
    for i in range(5):
        p.drawEllipse(QPointF(262 + i * 56, 486), 10, 10)
    p.restore()
    cloud = _path()
    cloud.addEllipse(QPointF(250, 660), 80, 42)
    cloud.addEllipse(QPointF(330, 640), 70, 48)
    p.drawPath(cloud)
    p.drawLine(190, 700, 400, 700)


def _mushroom(p: QPainter):
    cap = _path()
    cap.moveTo(190, 520)
    cap.quadTo(190, 330, 360, 330)
    cap.quadTo(530, 330, 530, 520)
    cap.closeSubpath(); p.drawPath(cap)
    stem = _path()
    stem.moveTo(300, 520); stem.quadTo(292, 660, 268, 760)
    stem.lineTo(452, 760); stem.quadTo(428, 660, 420, 520)
    p.drawPath(stem)
    for x, y, r in ((282, 440, 26), (368, 396, 32), (452, 452, 24), (322, 480, 16), (414, 496, 14)):
        p.drawEllipse(QPointF(x, y), r, r * 0.82)
    p.drawArc(QRectF(300, 600, 120, 90), 190 * 16, 160 * 16)
    p.drawLine(140, 766, 580, 766)
    for x in (200, 268, 480, 545):
        g = _path()
        g.moveTo(x, 766); g.quadTo(x - 12, 726, x - 4, 706)
        g.moveTo(x, 766); g.quadTo(x + 12, 726, x + 6, 710)
        p.drawPath(g)


def _rainbow(p: QPainter):
    for r in (250, 218, 186, 154):
        p.drawArc(QRectF(360 - r, 560 - r, r * 2, r * 2), 0 * 16, 180 * 16)
    p.drawLine(360 - 250, 560, 360 - 154, 560)
    p.drawLine(360 + 154, 560, 360 + 250, 560)
    for sx in (-1, 1):
        cloud = _path()
        cx = 360 + sx * 202
        cloud.addEllipse(QPointF(cx - 40, 566), 52, 34)
        cloud.addEllipse(QPointF(cx + 6, 572), 44, 40)
        cloud.addEllipse(QPointF(cx - 66, 580), 38, 28)
        p.drawPath(cloud)


def _icecream(p: QPainter):
    cone = _path()
    cone.moveTo(268, 520); cone.lineTo(360, 800); cone.lineTo(452, 520)
    p.drawPath(cone)
    p.drawLine(268, 520, 452, 520)
    for i in range(3):
        p.drawLine(292 + i * 44, 560 + i * 8, 420 - i * 30, 700)
        p.drawLine(300 + i * 40, 700 - i * 10, 428 - i * 44, 556 + i * 6)
    p.drawEllipse(QPointF(300, 452), 82, 76)
    p.drawEllipse(QPointF(430, 470), 76, 70)
    p.drawEllipse(QPointF(372, 340), 20, 18)
    drizzle = _path()
    drizzle.moveTo(240, 430)
    drizzle.quadTo(280, 452, 318, 428)
    drizzle.moveTo(392, 420)
    drizzle.quadTo(428, 446, 470, 420)
    p.drawPath(drizzle)
    for x, y in ((270, 400), (340, 380), (452, 416), (302, 350)):
        p.drawLine(x, y, x + 16, y + 8)


def _umbrella(p: QPainter):
    dome = _path()
    dome.moveTo(150, 520)
    dome.quadTo(150, 260, 360, 250)
    dome.quadTo(570, 260, 570, 520)
    p.drawPath(dome)
    for i in range(4):
        x0 = 150 + i * 105
        sc = _path()
        sc.moveTo(x0, 520)
        sc.quadTo(x0 + 52, 566, x0 + 105, 520)
        p.drawPath(sc)
    for dx in (-105, 0, 105):
        p.drawLine(360, 258, 360 + dx, 518)
    p.drawLine(360, 250, 360, 196)
    p.drawEllipse(QPointF(360, 186), 12, 12)
    handle = _path()
    handle.moveTo(360, 566); handle.lineTo(360, 760)
    handle.quadTo(360, 810, 310, 810); handle.quadTo(272, 810, 272, 772)
    p.drawPath(handle)
    for x, y in ((120, 320), (100, 420), (620, 300), (640, 400)):
        drop = _path()
        drop.moveTo(x, y)
        drop.quadTo(x - 14, y + 30, x, y + 42)
        drop.quadTo(x + 14, y + 30, x, y)
        p.drawPath(drop)


def _tree_christmas(p: QPainter):
    for top_y, half_w, base_y in ((300, 60, 470), (400, 95, 600), (510, 130, 720)):
        tier = _path()
        tier.moveTo(360, top_y)
        tier.lineTo(360 - half_w, base_y)
        tier.lineTo(360 + half_w, base_y)
        tier.closeSubpath()
        p.drawPath(tier)
    p.drawRect(QRectF(330, 720, 60, 66))
    import math
    pts = []
    for i in range(10):
        a = -math.pi / 2 + math.pi / 5 * i
        r = 46 if i % 2 == 0 else 20
        pts.append(QPointF(360 + math.cos(a) * r, 262 + math.sin(a) * r))
    st = _path(); st.moveTo(pts[0])
    for pt in pts[1:]:
        st.lineTo(pt)
    st.closeSubpath(); p.drawPath(st)
    for x, y in ((300, 440), (424, 452), (360, 520), (280, 590), (444, 600), (360, 648)):
        p.drawEllipse(QPointF(x, y), 20, 20)
    p.drawLine(170, 790, 550, 790)


def _lantern(p: QPainter):
    p.drawRect(QRectF(300, 250, 120, 36))
    p.drawRect(QRectF(318, 760, 84, 30))
    body = QPainterPath()
    body.addEllipse(QPointF(360, 505), 170, 235)
    p.drawPath(body)
    for rx in (60, 120):
        p.drawArc(QRectF(360 - rx, 270, rx * 2, 470), 90 * 16, 180 * 16)
    p.drawLine(360, 270, 360, 740)
    handle = _path()
    handle.moveTo(312, 250)
    handle.quadTo(360, 170, 408, 250)
    p.drawPath(handle)
    for dx in (-24, 0, 24):
        f = _path()
        f.moveTo(360 + dx, 790); f.lineTo(360 + dx, 868)
        p.drawPath(f)
    p.drawEllipse(QPointF(360, 878), 34, 12)
    for x, y in ((300, 430), (420, 430), (360, 560), (300, 640), (420, 640)):
        p.drawEllipse(QPointF(x, y), 18, 18)


# ---------------- v1.46 新增模板（四季） ----------------

def _crab(p: QPainter):
    body = QPainterPath()
    body.addEllipse(QPointF(360, 540), 170, 130)
    p.drawPath(body)
    for sx in (-1, 1):
        p.drawLine(360 + sx * 60, 428, 360 + sx * 76, 362)
        p.drawEllipse(QPointF(360 + sx * 76, 340), 26, 26)
        p.save(); p.setBrush(INK)
        p.drawEllipse(QPointF(360 + sx * 76, 342), 10, 12)
        p.restore()
    mouth = _path()
    mouth.moveTo(322, 566); mouth.quadTo(360, 606, 398, 566)
    p.drawPath(mouth)
    for sx in (-1, 1):
        arm = _path()
        arm.moveTo(360 + sx * 168, 500)
        arm.quadTo(360 + sx * 250, 470, 360 + sx * 268, 396)
        p.drawPath(arm)
        claw = QPainterPath()
        claw.addEllipse(QPointF(360 + sx * 268, 362), 44, 40)
        p.drawPath(claw)
        notch = _path()
        notch.moveTo(360 + sx * 268, 330)
        notch.lineTo(360 + sx * 246, 366)
        notch.lineTo(360 + sx * 268, 402)
        p.drawPath(notch)
    for sx in (-1, 1):
        for dy in (30, 74, 118):
            leg = _path()
            leg.moveTo(360 + sx * 150, 500 + dy)
            leg.quadTo(360 + sx * 215, 520 + dy, 360 + sx * 240, 578 + dy)
            p.drawPath(leg)
    p.drawLine(150, 770, 570, 770)
    for x in (205, 300, 430, 520):
        p.drawEllipse(QPointF(x, 782), 7, 5)


def _snowman(p: QPainter):
    p.drawEllipse(QPointF(360, 640), 150, 120)
    p.drawEllipse(QPointF(360, 452), 105, 92)
    p.drawEllipse(QPointF(360, 318), 76, 70)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 30, 296), 10, 13)
    p.restore()
    nose = _path()
    nose.moveTo(360, 316); nose.lineTo(396, 336); nose.lineTo(360, 340)
    nose.closeSubpath(); p.drawPath(nose)
    for y in (600, 645, 690):
        p.drawEllipse(QPointF(360, y), 13, 13)
    for sx in (-1, 1):
        arm = _path()
        arm.moveTo(360 + sx * 102, 470)
        arm.lineTo(360 + sx * 190, 400)
        arm.moveTo(360 + sx * 158, 424)
        arm.lineTo(360 + sx * 178, 380)
        p.drawPath(arm)
    p.drawArc(QRectF(296, 250, 128, 26), 0 * 16, 180 * 16)
    p.drawRect(QRectF(318, 196, 84, 58))
    p.drawRect(QRectF(292, 244, 136, 14))
    scarf = QPainterPath()
    scarf.addRoundedRect(QRectF(286, 372, 148, 30), 12, 12)
    p.drawPath(scarf)
    tail = _path()
    tail.moveTo(420, 398); tail.lineTo(452, 462); tail.lineTo(416, 470)
    p.drawPath(tail)
    import math
    for x, y in ((170, 300), (565, 330), (135, 520), (590, 560), (200, 205)):
        for a2 in range(3):
            ang = math.pi / 3 * a2
            p.drawLine(QPointF(x - math.cos(ang) * 16, y - math.sin(ang) * 16),
                       QPointF(x + math.cos(ang) * 16, y + math.sin(ang) * 16))


def _watermelon(p: QPainter):
    half = _path()
    half.moveTo(140, 620)
    half.quadTo(360, 850, 580, 620)
    half.quadTo(580, 622, 578, 624)
    half.lineTo(140, 624)
    half.closeSubpath()
    p.drawPath(half)
    rind = _path()
    rind.moveTo(170, 622)
    rind.quadTo(360, 822, 550, 622)
    p.drawPath(rind)
    p.save(); p.setBrush(INK)
    for x, y, sx in ((300, 668, 1), (380, 680, -1), (450, 664, 1),
                     (345, 722, -1), (420, 716, 1)):
        p.save()
        p.translate(x, y); p.rotate(sx * 28)
        p.drawEllipse(QPointF(0, 0), 8, 13)
        p.restore()
    p.restore()
    cut = _path()
    cut.moveTo(540, 380); cut.lineTo(660, 380); cut.lineTo(660, 520)
    cut.closeSubpath(); p.drawPath(cut)
    p.drawLine(546, 374, 546, 516)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(612, 448), 9, 12)
    p.restore()


def _pumpkin(p: QPainter):
    p.drawEllipse(QPointF(360, 540), 90, 130)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 92, 540), 84, 122)
        p.drawEllipse(QPointF(360 + sx * 168, 540), 56, 104)
    stem = _path()
    stem.moveTo(346, 398); stem.quadTo(356, 356, 344, 330)
    stem.moveTo(344, 330); stem.quadTo(368, 334, 374, 356)
    p.drawPath(stem)
    vine = _path()
    vine.moveTo(374, 356); vine.quadTo(430, 320, 452, 356)
    vine.quadTo(468, 382, 446, 392)
    p.drawPath(vine)
    leaf = _path()
    leaf.moveTo(280, 380); leaf.quadTo(230, 330, 262, 288)
    leaf.quadTo(320, 300, 300, 366)
    p.drawPath(leaf)
    p.drawLine(160, 700, 560, 700)


def _kite(p: QPainter):
    kite = _path()
    kite.moveTo(360, 240); kite.lineTo(500, 460); kite.lineTo(360, 700)
    kite.lineTo(220, 460); kite.closeSubpath(); p.drawPath(kite)
    p.drawLine(360, 240, 360, 700)
    p.drawLine(220, 460, 500, 460)
    p.drawEllipse(QPointF(360, 460), 56, 56)
    p.drawEllipse(QPointF(360, 460), 26, 26)
    line = _path()
    line.moveTo(360, 700); line.quadTo(420, 790, 380, 860)
    p.drawPath(line)
    for x, y, sx in ((396, 776, 1), (398, 826, -1)):
        bow = _path()
        bow.moveTo(x, y); bow.lineTo(x - 34 * sx, y - 20)
        bow.moveTo(x, y); bow.lineTo(x + 34 * sx, y - 20)
        bow.moveTo(x, y); bow.lineTo(x - 30 * sx, y + 18)
        p.drawPath(bow)
    cloud = _path()
    cloud.addEllipse(QPointF(205, 330), 62, 36)
    cloud.addEllipse(QPointF(268, 308), 52, 42)
    p.drawPath(cloud)
    p.drawLine(140, 366, 330, 366)


# ---------------- v1.48 新增模板 ----------------

def _bear(p: QPainter):
    p.drawEllipse(QPointF(360, 500), 175, 160)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 138, 378), 48, 48)
        p.drawEllipse(QPointF(360 + sx * 138, 380), 24, 24)
    muzzle = QPainterPath()
    muzzle.addEllipse(QPointF(360, 562), 92, 62)
    p.drawPath(muzzle)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(360, 542), 20, 14)
    p.restore()
    mouth = _path()
    mouth.moveTo(360, 556); mouth.quadTo(332, 584, 306, 566)
    mouth.moveTo(360, 556); mouth.quadTo(388, 584, 414, 566)
    p.drawPath(mouth)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 72, 462), 13, 17)
    p.restore()


def _pig(p: QPainter):
    p.drawEllipse(QPointF(360, 500), 175, 158)
    for sx in (-1, 1):
        ear = _path()
        ear.moveTo(360 + sx * 105, 378)
        ear.lineTo(360 + sx * 168, 300)
        ear.lineTo(360 + sx * 172, 412)
        ear.closeSubpath()
        p.drawPath(ear)
    snout = QPainterPath()
    snout.addEllipse(QPointF(360, 548), 80, 52)
    p.drawPath(snout)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 28, 548), 9, 14)
    p.restore()
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 88, 452), 12, 16)
    p.restore()
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 128, 552), 22, 14)


def _frog(p: QPainter):
    p.drawEllipse(QPointF(360, 540), 205, 148)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 108, 382), 48, 48)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 108, 388), 16, 20)
    p.restore()
    smile = _path()
    smile.moveTo(240, 520)
    smile.quadTo(360, 640, 480, 520)
    p.drawPath(smile)
    belly = _path()
    belly.moveTo(262, 590)
    belly.quadTo(360, 668, 458, 590)
    p.drawPath(belly)
    for sx in (-1, 1):
        f = _path()
        f.moveTo(360 + sx * 150, 668); f.lineTo(360 + sx * 168, 730)
        f.lineTo(360 + sx * 120, 730)
        p.drawPath(f)


def _penguin(p: QPainter):
    body = QPainterPath()
    body.addEllipse(QPointF(360, 520), 150, 225)
    p.drawPath(body)
    belly = QPainterPath()
    belly.addEllipse(QPointF(360, 570), 100, 160)
    p.drawPath(belly)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 45, 398), 11, 14)
    p.restore()
    beak = _path()
    beak.moveTo(338, 428); beak.lineTo(382, 428); beak.lineTo(360, 458)
    beak.closeSubpath(); p.drawPath(beak)
    for sx in (-1, 1):
        wing = _path()
        wing.moveTo(360 + sx * 148, 470)
        wing.quadTo(360 + sx * 205, 560, 360 + sx * 138, 660)
        p.drawPath(wing)
    feet = QPainterPath()
    feet.addEllipse(QPointF(310, 742), 42, 16)
    feet.addEllipse(QPointF(410, 742), 42, 16)
    p.drawPath(feet)


def _snail(p: QPainter):
    shell = _path()
    shell.moveTo(508, 520)
    shell.quadTo(508, 380, 400, 380)
    shell.quadTo(310, 380, 310, 460)
    shell.quadTo(310, 520, 368, 520)
    shell.quadTo(418, 520, 418, 470)
    shell.quadTo(418, 430, 384, 430)
    shell.quadTo(356, 430, 356, 458)
    p.drawPath(shell)
    shell_out = _path()
    shell_out.addEllipse(QPointF(424, 455), 128, 122)
    p.drawPath(shell_out)
    body_base = _path()
    body_base.moveTo(540, 585)
    body_base.quadTo(420, 610, 300, 592)
    body_base.quadTo(230, 584, 208, 560)
    p.drawPath(body_base)
    head = QPainterPath()
    head.addEllipse(QPointF(196, 520), 62, 58)
    p.drawPath(head)
    for sx in (-1, 1):
        ant = _path()
        ant.moveTo(180 + (14 if sx > 0 else -8), 466)
        ant.quadTo(168 + sx * 20, 408, 188 + sx * 24, 382)
        p.drawPath(ant)
        p.save(); p.setBrush(INK)
        p.drawEllipse(QPointF(188 + sx * 24, 378), 9, 9)
        p.restore()
    eye = _path()
    eye.moveTo(178, 520); eye.quadTo(196, 534, 214, 520)
    p.drawPath(eye)


def _lion(p: QPainter):
    mane = _path()
    mane.addEllipse(QPointF(360, 500), 215, 200)
    p.drawPath(mane)
    face = QPainterPath()
    face.addEllipse(QPointF(360, 510), 138, 128)
    p.drawPath(face)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 92, 366), 34, 34)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 62, 480), 13, 17)
    p.restore()
    nose = _path()
    nose.moveTo(344, 536); nose.lineTo(376, 536); nose.lineTo(360, 556)
    nose.closeSubpath(); p.drawPath(nose)
    mouth = _path()
    mouth.moveTo(360, 556); mouth.quadTo(334, 584, 308, 566)
    mouth.moveTo(360, 556); mouth.quadTo(386, 584, 412, 566)
    p.drawPath(mouth)


def _owl(p: QPainter):
    body = QPainterPath()
    body.addEllipse(QPointF(360, 520), 165, 205)
    p.drawPath(body)
    for sx in (-1, 1):
        ear = _path()
        ear.moveTo(360 + sx * 100, 372)
        ear.lineTo(360 + sx * 148, 300)
        ear.lineTo(360 + sx * 130, 390)
        ear.closeSubpath()
        p.drawPath(ear)
        ring = QPainterPath()
        ring.addEllipse(QPointF(360 + sx * 74, 440), 62, 66)
        p.drawPath(ring)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 74, 444), 20, 22)
    p.restore()
    beak = _path()
    beak.moveTo(342, 500); beak.lineTo(378, 500); beak.lineTo(360, 532)
    beak.closeSubpath(); p.drawPath(beak)
    for sx in (-1, 1):
        wing = _path()
        wing.moveTo(360 + sx * 160, 470)
        wing.quadTo(360 + sx * 205, 570, 360 + sx * 140, 665)
        p.drawPath(wing)
    belly_arc = _path()
    belly_arc.moveTo(290, 590)
    belly_arc.quadTo(360, 640, 430, 590)
    p.drawPath(belly_arc)
    p.drawLine(200, 745, 520, 745)
    for sx in (-1, 1):
        f = _path()
        f.moveTo(360 + sx * 66, 712); f.lineTo(360 + sx * 66, 744)
        f.moveTo(360 + sx * 66 - 18, 744); f.lineTo(360 + sx * 66, 744)
        f.moveTo(360 + sx * 66 + 18, 744); f.lineTo(360 + sx * 66, 744)
        p.drawPath(f)


# ---------------- v1.48 新增模板（交通/自然） ----------------

def _train(p: QPainter):
    engine = QPainterPath()
    engine.addRoundedRect(QRectF(190, 470, 220, 170), 22, 22)
    p.drawPath(engine)
    cab = _path()
    cab.moveTo(190, 470); cab.lineTo(190, 350); cab.lineTo(320, 350)
    cab.lineTo(320, 470)
    p.drawPath(cab)
    win = _path()
    win.addRoundedRect(QRectF(212, 372, 84, 74), 8, 8)
    p.drawPath(win)
    chimney = _path()
    chimney.moveTo(340, 470); chimney.lineTo(340, 396)
    chimney.lineTo(396, 396); chimney.lineTo(396, 470)
    p.drawPath(chimney)
    smoke = _path()
    smoke.moveTo(368, 380); smoke.quadTo(350, 340, 372, 310)
    smoke.moveTo(372, 380); smoke.quadTo(390, 344, 376, 318)
    p.drawPath(smoke)
    car = _path()
    car.addRoundedRect(QRectF(420, 520, 210, 120), 14, 14)
    p.drawPath(car)
    cargo = _path()
    cargo.moveTo(420, 560); cargo.lineTo(630, 560)
    p.drawPath(cargo)
    p.drawLine(150, 700, 660, 700)
    for x in (186, 262, 340, 560):
        p.drawEllipse(QPointF(x, 668), 38, 38)
        p.drawEllipse(QPointF(x, 668), 16, 16)
    p.drawLine(150, 726, 660, 726)


def _bus(p: QPainter):
    body = QPainterPath()
    body.addRoundedRect(QRectF(150, 400, 420, 240), 26, 26)
    p.drawPath(body)
    for i in range(4):
        win = _path()
        win.addRoundedRect(QRectF(176 + i * 88, 430, 68, 66), 8, 8)
        p.drawPath(win)
    door = _path()
    door.addRoundedRect(QRectF(500, 470, 52, 170), 8, 8)
    p.drawPath(door)
    sign = _path()
    sign.addRoundedRect(QRectF(260, 376, 200, 30), 10, 10)
    p.drawPath(sign)
    p.drawLine(150, 520, 570, 520)
    for x in (232, 480):
        p.drawEllipse(QPointF(x, 668), 44, 44)
        p.drawEllipse(QPointF(x, 668), 18, 18)


def _bicycle(p: QPainter):
    for wx in (240, 480):
        p.drawEllipse(QPointF(wx, 620), 74, 74)
        p.drawEllipse(QPointF(wx, 620), 10, 10)
    frame = _path()
    frame.moveTo(240, 620); frame.lineTo(330, 480); frame.lineTo(452, 480)
    frame.lineTo(480, 620)
    frame.moveTo(330, 480); frame.lineTo(398, 620); frame.lineTo(480, 620)
    frame.moveTo(240, 620); frame.lineTo(398, 620)
    p.drawPath(frame)
    p.drawLine(452, 480, 508, 420)
    handle = _path()
    handle.moveTo(478, 418); handle.quadTo(508, 400, 538, 418)
    p.drawPath(handle)
    seat = _path()
    seat.moveTo(296, 462); seat.lineTo(354, 462)
    p.drawPath(seat)
    seat_post = _path()
    seat_post.moveTo(330, 480); seat_post.lineTo(326, 464)
    p.drawPath(seat_post)
    pedal = _path()
    pedal.addEllipse(QPointF(398, 620), 24, 24)
    pedal.moveTo(398, 596); pedal.lineTo(398, 644)
    pedal.moveTo(374, 620); pedal.lineTo(422, 620)
    p.drawPath(pedal)


def _heli(p: QPainter):
    cabin = QPainterPath()
    cabin.addEllipse(QPointF(330, 520), 155, 100)
    p.drawPath(cabin)
    win = _path()
    win.addEllipse(QPointF(272, 500), 56, 44)
    p.drawPath(win)
    p.drawLine(330, 402, 330, 356)
    rotor = _path()
    rotor.moveTo(150, 356); rotor.lineTo(510, 356)
    p.drawPath(rotor)
    tail = _path()
    tail.moveTo(482, 500); tail.lineTo(590, 488); tail.lineTo(592, 512)
    tail.lineTo(482, 528)
    p.drawPath(tail)
    trotor = _path()
    trotor.moveTo(592, 448); trotor.lineTo(592, 520)
    trotor.moveTo(556, 452); trotor.lineTo(628, 452)
    p.drawPath(trotor)
    skid = _path()
    skid.moveTo(240, 640); skid.lineTo(430, 640)
    skid.moveTo(280, 606); skid.lineTo(272, 640)
    skid.moveTo(390, 606); skid.lineTo(396, 640)
    p.drawPath(skid)


def _cloud(p: QPainter):
    cloud = _path()
    cloud.addEllipse(QPointF(280, 460), 110, 78)
    cloud.addEllipse(QPointF(420, 430), 120, 92)
    cloud.addEllipse(QPointF(360, 510), 130, 80)
    p.drawPath(cloud)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 52, 448), 12, 15)
    p.restore()
    smile = _path()
    smile.moveTo(322, 492); smile.quadTo(360, 526, 398, 492)
    p.drawPath(smile)
    small = _path()
    small.addEllipse(QPointF(556, 300), 66, 44)
    small.addEllipse(QPointF(618, 288), 52, 38)
    p.drawPath(small)


def _mountain(p: QPainter):
    m1 = _path()
    m1.moveTo(120, 720); m1.lineTo(330, 380); m1.lineTo(540, 720)
    p.drawPath(m1)
    m2 = _path()
    m2.moveTo(430, 720); m2.lineTo(560, 500); m2.lineTo(660, 660)
    p.drawPath(m2)
    snow = _path()
    snow.moveTo(288, 470); snow.lineTo(310, 500); snow.lineTo(330, 470)
    snow.lineTo(352, 502); snow.lineTo(372, 470)
    p.drawPath(snow)
    sun = QPainterPath()
    sun.addEllipse(QPointF(560, 300), 52, 52)
    p.drawPath(sun)
    for i in range(6):
        import math
        a = math.pi / 6 * i + math.pi / 12
        p.drawLine(QPointF(560 + math.cos(a) * 66, 300 - abs(math.sin(a)) * 66),
                   QPointF(560 + math.cos(a) * 88, 300 - abs(math.sin(a)) * 88))
    p.drawLine(100, 726, 620, 726)


def _tulip(p: QPainter):
    cup = _path()
    cup.moveTo(270, 400)
    cup.quadTo(270, 300, 300, 268)
    cup.lineTo(310, 330)
    cup.lineTo(360, 250)
    cup.lineTo(410, 330)
    cup.lineTo(420, 268)
    cup.quadTo(450, 300, 450, 400)
    cup.quadTo(450, 470, 360, 470)
    cup.quadTo(270, 470, 270, 400)
    p.drawPath(cup)
    stem = _path()
    stem.moveTo(360, 470); stem.quadTo(348, 620, 362, 780)
    p.drawPath(stem)
    leaf = _path()
    leaf.moveTo(356, 620); leaf.quadTo(280, 580, 262, 660)
    leaf.quadTo(320, 692, 356, 636)
    p.drawPath(leaf)
    leaf2 = _path()
    leaf2.moveTo(362, 700); leaf2.quadTo(438, 660, 456, 740)
    leaf2.quadTo(400, 772, 362, 716)
    p.drawPath(leaf2)


def _pine(p: QPainter):
    for top_y, half_w, base_y in ((280, 70, 480), (390, 105, 620), (510, 140, 750)):
        tier = _path()
        tier.moveTo(360, top_y)
        tier.lineTo(360 - half_w, base_y)
        tier.lineTo(360 + half_w, base_y)
        tier.closeSubpath()
        p.drawPath(tier)
    p.drawRect(QRectF(334, 750, 52, 60))
    p.drawLine(150, 815, 570, 815)


def _robot(p: QPainter):
    antenna = _path()
    antenna.moveTo(360, 320); antenna.lineTo(360, 250)
    p.drawPath(antenna)
    p.drawEllipse(QPointF(360, 236), 18, 18)
    head = _path()
    head.addRoundedRect(QRectF(240, 320, 240, 190), 26, 26)
    p.drawPath(head)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 62, 396), 20, 24)
    p.restore()
    grill = _path()
    grill.addRoundedRect(QRectF(318, 446, 84, 34), 8, 8)
    p.drawPath(grill)
    for i in range(3):
        p.drawLine(334 + i * 22, 446, 334 + i * 22, 480)
    neck = _path()
    neck.moveTo(340, 510); neck.lineTo(340, 542)
    neck.moveTo(380, 510); neck.lineTo(380, 542)
    p.drawPath(neck)
    body = _path()
    body.addRoundedRect(QRectF(250, 542, 220, 200), 22, 22)
    p.drawPath(body)
    panel = _path()
    panel.addRoundedRect(QRectF(292, 574, 60, 60), 10, 10)
    p.drawPath(panel)
    p.drawEllipse(QPointF(322, 604), 16, 16)
    p.drawLine(386, 584, 438, 584)
    p.drawLine(386, 606, 438, 606)
    p.drawLine(386, 628, 438, 628)
    for sx in (-1, 1):
        arm = _path()
        arm.moveTo(250 + (0 if sx < 0 else 220), 570)
        arm.lineTo(360 + sx * 190, 570)
        arm.lineTo(360 + sx * 190, 660)
        p.drawPath(arm)
        p.drawEllipse(QPointF(360 + sx * 190, 676), 24, 24)
    for sx in (-1, 1):
        leg = _path()
        leg.moveTo(310 + (52 if sx > 0 else 0), 742)
        leg.lineTo(310 + (52 if sx > 0 else 0), 806)
        p.drawPath(leg)
        foot = _path()
        foot.moveTo(310 + (52 if sx > 0 else 0), 806)
        foot.lineTo(310 + (52 if sx > 0 else 96), 806)
        p.drawPath(foot)


def _alarm(p: QPainter):
    for sx in (-1, 1):
        bell = _path()
        bell.addEllipse(QPointF(360 + sx * 108, 300), 40, 34)
        p.drawPath(bell)
    hammer = _path()
    hammer.moveTo(360, 296); hammer.lineTo(360, 268)
    hammer.moveTo(344, 268); hammer.lineTo(376, 268)
    p.drawPath(hammer)
    face = QPainterPath()
    face.addEllipse(QPointF(360, 500), 168, 168)
    p.drawPath(face)
    for ang, ln in ((0, 26), (90, 26), (180, 26), (270, 26)):
        import math
        a = math.pi / 180 * ang
        p.drawLine(QPointF(360 + math.cos(a) * (150 - ln), 500 - math.sin(a) * (150 - ln)),
                   QPointF(360 + math.cos(a) * 142, 500 - math.sin(a) * 142))
    hand = _path()
    hand.moveTo(360, 500); hand.lineTo(360, 402)
    hand.moveTo(360, 500); hand.lineTo(434, 530)
    p.drawPath(hand)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(360, 500), 12, 12)
    p.restore()
    for sx in (-1, 1):
        leg = _path()
        leg.moveTo(360 + sx * 118, 646); leg.lineTo(360 + sx * 148, 706)
        p.drawPath(leg)
        p.drawEllipse(QPointF(360 + sx * 152, 714), 10, 10)


def _balloons(p: QPainter):
    for x, y, r in ((250, 380, 82), (430, 330, 90), (500, 520, 74)):
        b = QPainterPath()
        b.addEllipse(QPointF(x, y), r, r * 1.14)
        p.drawPath(b)
        k = _path()
        k.moveTo(x, y + r * 1.14 - 4); k.lineTo(x, y + r * 1.14 + 12)
        p.drawPath(k)
    string = _path()
    string.moveTo(250, 502); string.quadTo(320, 640, 382, 780)
    string.moveTo(430, 440); string.quadTo(430, 620, 396, 776)
    string.moveTo(500, 608); string.quadTo(480, 700, 408, 782)
    p.drawPath(string)
    shine = _path()
    shine.moveTo(212, 342); shine.quadTo(238, 318, 272, 316)
    p.drawPath(shine)


def _cup(p: QPainter):
    cup = _path()
    cup.moveTo(240, 480)
    cup.quadTo(240, 640, 380, 640)
    cup.quadTo(520, 640, 520, 480)
    p.drawPath(cup)
    p.drawLine(244, 520, 516, 520)
    handle = _path()
    handle.moveTo(520, 510)
    handle.quadTo(610, 510, 610, 560)
    handle.quadTo(610, 614, 520, 606)
    p.drawPath(handle)
    saucer = _path()
    saucer.addEllipse(QPointF(380, 672), 168, 24)
    p.drawPath(saucer)
    steam = _path()
    for dx in (-36, 0, 36):
        st = _path()
        st.moveTo(380 + dx - 14, 440)
        st.quadTo(380 + dx + 10, 404, 380 + dx - 12, 368)
        st.quadTo(380 + dx - 30, 334, 380 + dx - 8, 302)
        p.drawPath(st)


def _book(p: QPainter):
    left = _path()
    left.moveTo(360, 380)
    left.quadTo(240, 340, 130, 372)
    left.lineTo(130, 680)
    left.quadTo(240, 650, 360, 690)
    left.closeSubpath()
    p.drawPath(left)
    right = _path()
    right.moveTo(360, 380)
    right.quadTo(480, 340, 590, 372)
    right.lineTo(590, 680)
    right.quadTo(480, 650, 360, 690)
    right.closeSubpath()
    p.drawPath(right)
    p.drawLine(360, 380, 360, 690)
    for i in range(4):
        y = 420 + i * 60
        p.drawLine(160, y, 336, y - 22)
        p.drawLine(384, y - 22, 560, y)


# ---------------- v1.48 新增模板（节日/四季） ----------------

def _stocking(p: QPainter):
    body = _path()
    body.moveTo(300, 280)
    body.quadTo(300, 260, 320, 260)
    body.lineTo(420, 260)
    body.quadTo(440, 260, 440, 280)
    body.lineTo(438, 560)
    body.quadTo(436, 620, 500, 660)
    body.quadTo(540, 686, 520, 720)
    body.quadTo(498, 748, 452, 730)
    body.quadTo(390, 704, 330, 690)
    body.quadTo(300, 682, 300, 640)
    body.lineTo(300, 280)
    p.drawPath(body)
    cuff = QPainterPath()
    cuff.addRoundedRect(QRectF(284, 238, 172, 52), 14, 14)
    p.drawPath(cuff)
    for i in range(3):
        p.drawLine(304 + i * 44, 252, 304 + i * 44, 276)
    zig = _path()
    zig.moveTo(320, 320)
    for k in range(5):
        x0 = 320 + k * 26
        zig.lineTo(x0 + 13, 346)
        zig.lineTo(x0 + 26, 320)
    p.drawPath(zig)
    loop = _path()
    loop.addEllipse(QPointF(370, 220), 22, 16)
    p.drawPath(loop)


def _fireworks(p: QPainter):
    import math
    for cx, cy, r, n in ((250, 400, 130, 14), (520, 300, 100, 11), (430, 620, 80, 9)):
        for i in range(n):
            a = 2 * math.pi / n * i + (0.3 if n % 2 else 0)
            x1 = cx + math.cos(a) * r * 0.42
            y1 = cy + math.sin(a) * r * 0.42
            x2 = cx + math.cos(a) * r
            y2 = cy + math.sin(a) * r
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
            p.drawEllipse(QPointF(x2, y2), 7, 7)
        p.drawEllipse(QPointF(cx, cy), 12, 12)
    for x, y, r in ((120, 220, 10), (640, 480, 9), (170, 640, 8), (600, 190, 11)):
        p.drawEllipse(QPointF(x, y), r, r)


def _moon(p: QPainter):
    outer = _path()
    outer.addEllipse(QPointF(380, 500), 190, 190)
    inner = _path()
    inner.addEllipse(QPointF(450, 440), 170, 170)
    p.save()
    p.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    p.drawPath(inner)
    p.restore()
    p.drawPath(outer)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(310, 440), 10, 13)
    p.restore()
    smile = _path()
    smile.moveTo(288, 500); smile.quadTo(312, 530, 340, 516)
    p.drawPath(smile)
    import math
    for x, y, r in ((580, 360, 12), (640, 480, 9), (560, 580, 10), (680, 620, 12)):
        pts = []
        for i in range(10):
            a = -math.pi / 2 + math.pi / 5 * i
            rr = r if i % 2 == 0 else r * 0.44
            pts.append(QPointF(x + math.cos(a) * rr, y + math.sin(a) * rr))
        st = _path(); st.moveTo(pts[0])
        for pt in pts[1:]:
            st.lineTo(pt)
        st.closeSubpath(); p.drawPath(st)


def _popsicle(p: QPainter):
    body = QPainterPath()
    body.addRoundedRect(QRectF(288, 260, 144, 300), 66, 66)
    p.drawPath(body)
    p.drawLine(288, 400, 432, 400)
    bite = _path()
    bite.addEllipse(QPointF(300, 330), 34, 30)
    p.save()
    p.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    p.drawPath(bite)
    p.restore()
    stick = _path()
    stick.addRoundedRect(QRectF(340, 556, 40, 160), 18, 18)
    p.drawPath(stick)
    drip = _path()
    drip.moveTo(336, 536)
    drip.quadTo(336, 574, 336, 590)
    p.drawPath(drip)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 34, 470), 10, 12)
    p.restore()
    smile = _path()
    smile.moveTo(330, 508); smile.quadTo(360, 534, 390, 508)
    p.drawPath(smile)


def _maple(p: QPainter):
    stem = _path()
    stem.moveTo(360, 800); stem.lineTo(360, 600)
    p.drawPath(stem)
    pts = [
        (360, 380), (432, 420), (414, 470), (516, 500), (462, 556),
        (536, 620), (448, 614), (474, 700), (394, 656), (360, 760),
        (326, 656), (246, 700), (272, 614), (184, 620), (258, 556),
        (204, 500), (306, 470), (288, 420),
    ]
    leaf = _path()
    leaf.moveTo(pts[0][0], pts[0][1])
    for x, y in pts[1:]:
        leaf.lineTo(x, y)
    leaf.closeSubpath()
    p.drawPath(leaf)
    veins = _path()
    veins.moveTo(360, 720); veins.lineTo(360, 420)
    veins.moveTo(360, 600); veins.lineTo(260, 520)
    veins.moveTo(360, 600); veins.lineTo(462, 520)
    veins.moveTo(360, 660); veins.lineTo(300, 640)
    veins.moveTo(360, 660); veins.lineTo(430, 640)
    p.drawPath(veins)


def _mitten(p: QPainter):
    palm = _path()
    palm.moveTo(300, 400)
    palm.quadTo(300, 300, 380, 300)
    palm.quadTo(460, 300, 460, 400)
    palm.lineTo(460, 560)
    palm.quadTo(458, 620, 400, 620)
    palm.lineTo(320, 620)
    palm.quadTo(300, 620, 300, 560)
    palm.lineTo(300, 400)
    p.drawPath(palm)
    thumb = QPainterPath()
    thumb.addEllipse(QPointF(268, 470), 42, 62)
    thumb2 = QPainterPath()
    thumb2.addEllipse(QPointF(288, 470), 36, 52)
    p.drawPath(thumb)
    p.drawPath(thumb2)
    cuff = QPainterPath()
    cuff.addRoundedRect(QRectF(282, 620, 196, 66), 14, 14)
    p.drawPath(cuff)
    for i in range(3):
        p.drawLine(310 + i * 50, 632, 310 + i * 50, 674)
    snow = _path()
    snow.moveTo(340, 400)
    snow.quadTo(380, 380, 420, 400)
    p.drawPath(snow)
    for x, y in ((350, 460), (398, 440), (372, 520)):
        p.drawEllipse(QPointF(x, y), 10, 10)


# ---------------- v1.51 新增模板（动物） ----------------

def _turtle(p: QPainter):
    shell_top = _path()
    shell_top.moveTo(230, 560)
    shell_top.quadTo(230, 350, 380, 350)
    shell_top.quadTo(530, 350, 530, 560)
    p.drawPath(shell_top)
    p.drawLine(230, 560, 530, 560)
    shell_bottom = _path()
    shell_bottom.moveTo(230, 560)
    shell_bottom.quadTo(380, 610, 530, 560)
    p.drawPath(shell_bottom)
    for y in (430, 490):
        p.drawLine(240 + (0 if y == 430 else 30), y, 520 - (0 if y == 430 else 30), y)
    for x in (300, 380, 460):
        p.drawLine(x, 360, x, 558)
    head = QPainterPath()
    head.addEllipse(QPointF(590, 520), 46, 40)
    p.drawPath(head)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(606, 508), 8, 10)
    p.restore()
    for x, y in ((205, 590), (300, 615), (455, 615), (548, 596)):
        flip = QPainterPath()
        flip.addEllipse(QPointF(x, y), 42, 24)
        p.drawPath(flip)
    tail = _path()
    tail.moveTo(196, 570); tail.quadTo(160, 560, 150, 580)
    p.drawPath(tail)


def _deer(p: QPainter):
    p.drawEllipse(QPointF(360, 520), 160, 150)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 120, 400), 34, 26)
        ant = _path()
        ant.moveTo(360 + sx * 70, 402)
        ant.lineTo(360 + sx * 96, 300)
        ant.moveTo(360 + sx * 84, 350)
        ant.lineTo(360 + sx * 130, 330)
        ant.moveTo(360 + sx * 92, 310)
        ant.lineTo(360 + sx * 132, 282)
        p.drawPath(ant)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 66, 494), 13, 17)
    p.restore()
    nose = _path()
    nose.moveTo(344, 566); nose.lineTo(376, 566); nose.lineTo(360, 588)
    nose.closeSubpath(); p.drawPath(nose)
    mouth = _path()
    mouth.moveTo(360, 588); mouth.quadTo(334, 612, 308, 594)
    mouth.moveTo(360, 588); mouth.quadTo(386, 612, 412, 594)
    p.drawPath(mouth)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 118, 566), 22, 14)


def _elephant(p: QPainter):
    p.drawEllipse(QPointF(360, 500), 170, 162)
    for sx in (-1, 1):
        ear = QPainterPath()
        ear.addEllipse(QPointF(360 + sx * 158, 470), 82, 108)
        p.drawPath(ear)
        ear_in = QPainterPath()
        ear_in.addEllipse(QPointF(360 + sx * 158, 478), 52, 78)
        p.drawPath(ear_in)
    trunk = _path()
    trunk.moveTo(330, 600)
    trunk.quadTo(322, 680, 350, 740)
    trunk.quadTo(368, 780, 340, 810)
    p.drawPath(trunk)
    trunk_r = _path()
    trunk_r.moveTo(390, 600)
    trunk_r.quadTo(392, 672, 372, 738)
    p.drawPath(trunk_r)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 74, 462), 13, 17)
    p.restore()
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 118, 566), 22, 14)


def _octopus(p: QPainter):
    head = _path()
    head.moveTo(220, 470)
    head.quadTo(220, 300, 360, 300)
    head.quadTo(500, 300, 500, 470)
    head.quadTo(500, 540, 470, 560)
    head.lineTo(250, 560)
    head.quadTo(220, 540, 220, 470)
    p.drawPath(head)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 72, 400), 16, 20)
    p.restore()
    smile = _path()
    smile.moveTo(310, 470); smile.quadTo(360, 510, 410, 470)
    p.drawPath(smile)
    for i, (x0, cx, x1) in enumerate(((215, 170, 130), (300, 260, 235),
                                      (385, 360, 355), (465, 465, 480),
                                      (520, 545, 560))):
        y0 = 560 if i in (0, 4) else 578
        t = _path()
        t.moveTo(x0, y0)
        t.quadTo(cx, y0 + 110, x1, y0 + 190 - (18 if i % 2 else 0))
        p.drawPath(t)


def _bee(p: QPainter):
    body = QPainterPath()
    body.addEllipse(QPointF(360, 540), 150, 118)
    p.drawPath(body)
    for x in (300, 360, 420):
        stripe = _path()
        stripe.moveTo(x, 424 + abs(x - 360) // 8)
        stripe.quadTo(x + 8, 540, x, 656 - abs(x - 360) // 8)
        p.drawPath(stripe)
    for sx in (-1, 1):
        wing = QPainterPath()
        wing.addEllipse(QPointF(360 + sx * 60, 380), 78, 52)
        p.save()
        p.translate(360 + sx * 60, 380)
        p.rotate(sx * -32)
        p.drawEllipse(QPointF(0, 0), 78, 52)
        p.restore()
    for sx in (-1, 1):
        ant = _path()
        ant.moveTo(340 + (44 if sx > 0 else 0), 428)
        ant.quadTo(360 + sx * 40, 362, 360 + sx * 66, 356)
        p.drawPath(ant)
        p.save(); p.setBrush(INK)
        p.drawEllipse(QPointF(360 + sx * 66, 354), 8, 8)
        p.restore()
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(298, 520), 12, 14)
    p.restore()
    sting = _path()
    sting.moveTo(208, 546); sting.lineTo(178, 566); sting.lineTo(212, 578)
    p.drawPath(sting)
    smile = _path()
    smile.moveTo(322, 586); smile.quadTo(344, 606, 368, 590)
    p.drawPath(smile)


def _hedgehog(p: QPainter):
    spikes = _path()
    spikes.moveTo(170, 600)
    for i in range(9):
        x0 = 170 + i * 44
        spikes.quadTo(x0 + 10, 470 - (24 if i % 2 == 0 else 0), x0 + 40, 520 - (14 if i % 2 == 0 else 0))
        spikes.lineTo(x0 + 46, 560)
    spikes.lineTo(170, 600)
    p.drawPath(spikes)
    face = _path()
    face.moveTo(214, 620)
    face.quadTo(300, 560, 420, 590)
    face.quadTo(452, 620, 440, 660)
    face.quadTo(320, 700, 226, 650)
    face.closeSubpath()
    p.drawPath(face)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(226, 628), 11, 11)
    p.restore()
    eye = _path()
    eye.moveTo(298, 616); eye.quadTo(318, 604, 336, 618)
    p.drawPath(eye)
    p.drawLine(150, 745, 570, 745)


def _mouse(p: QPainter):
    p.drawEllipse(QPointF(360, 540), 148, 138)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 128, 392), 62, 60)
        p.drawEllipse(QPointF(360 + sx * 128, 394), 36, 34)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 58, 508), 11, 15)
    p.restore()
    nose = QPainterPath()
    nose.addEllipse(QPointF(360, 578), 18, 14)
    p.drawPath(nose)
    mouth = _path()
    mouth.moveTo(360, 594); mouth.quadTo(334, 618, 310, 600)
    mouth.moveTo(360, 594); mouth.quadTo(386, 618, 410, 600)
    p.drawPath(mouth)
    for sx in (-1, 1):
        for dy in (-8, 10):
            w = _path()
            w.moveTo(360 + sx * 30, 586)
            w.lineTo(360 + sx * 128, 552 + dy)
            p.drawPath(w)


# ---------------- v1.51 新增模板（交通） ----------------

def _airballoon(p: QPainter):
    balloon = _path()
    balloon.moveTo(360, 190)
    balloon.quadTo(530, 210, 530, 380)
    balloon.quadTo(530, 470, 428, 560)
    balloon.lineTo(292, 560)
    balloon.quadTo(190, 470, 190, 380)
    balloon.quadTo(190, 210, 360, 190)
    p.drawPath(balloon)
    for dx in (-86, -44, 0, 44, 86):
        gore = _path()
        gore.moveTo(360 + dx * 0.86, 208)
        gore.quadTo(360 + dx * 1.05, 380, 360 + dx * 0.72, 552)
        p.drawPath(gore)
    p.drawLine(292, 560, 296, 640)
    p.drawLine(428, 560, 424, 640)
    basket = _path()
    basket.addRoundedRect(QRectF(288, 640, 148, 100), 12, 12)
    p.drawPath(basket)
    weave = _path()
    for y in (672, 704):
        weave.moveTo(292, y); weave.lineTo(432, y)
    for x in (316, 360, 404):
        weave.moveTo(x, 644); weave.lineTo(x, 736)
    p.drawPath(weave)


def _submarine(p: QPainter):
    body = QPainterPath()
    body.addEllipse(QPointF(360, 520), 230, 105)
    p.drawPath(body)
    p.drawLine(190, 520, 130, 520)
    sail = _path()
    sail.moveTo(330, 418); sail.quadTo(340, 360, 400, 366)
    sail.lineTo(430, 418)
    p.drawPath(sail)
    peri = _path()
    peri.moveTo(430, 400); peri.lineTo(430, 320)
    peri.lineTo(486, 320)
    p.drawPath(peri)
    prop = _path()
    prop.moveTo(130, 520); prop.lineTo(96, 520)
    prop.moveTo(96, 490); prop.lineTo(74, 470)
    prop.moveTo(96, 550); prop.lineTo(74, 570)
    p.drawPath(prop)
    p.save(); p.setBrush(INK)
    for x in (280, 360, 440):
        p.drawEllipse(QPointF(x, 510), 22, 22)
    p.restore()
    fin = _path()
    fin.moveTo(430, 622); fin.quadTo(452, 646, 430, 668)
    p.drawPath(fin)
    for x, y in ((560, 400), (600, 460), (570, 540)):
        p.drawEllipse(QPointF(x, y), 12, 12)


def _motorcycle(p: QPainter):
    for wx in (230, 500):
        p.drawEllipse(QPointF(wx, 620), 78, 78)
        p.drawEllipse(QPointF(wx, 620), 14, 14)
        p.drawEllipse(QPointF(wx, 620), 46, 46)
    body = _path()
    body.moveTo(230, 620); body.lineTo(330, 500); body.lineTo(452, 470)
    body.lineTo(500, 620)
    body.moveTo(330, 500); body.lineTo(420, 620)
    p.drawPath(body)
    handle = _path()
    handle.moveTo(452, 470); handle.lineTo(500, 408)
    handle.moveTo(468, 404); handle.lineTo(532, 412)
    p.drawPath(handle)
    seat = _path()
    seat.moveTo(300, 478); seat.lineTo(410, 452)
    p.drawPath(seat)
    light = QPainterPath()
    light.addEllipse(QPointF(538, 470), 20, 20)
    p.drawPath(light)


def _truck(p: QPainter):
    cab = _path()
    cab.addRoundedRect(QRectF(430, 430, 170, 200), 14, 14)
    p.drawPath(cab)
    win = _path()
    win.addRoundedRect(QRectF(452, 452, 92, 70), 8, 8)
    p.drawPath(win)
    box = _path()
    box.addRoundedRect(QRectF(150, 420, 280, 210), 10, 10)
    p.drawPath(box)
    box_line = _path()
    box_line.moveTo(150, 500); box_line.lineTo(430, 500)
    p.drawPath(box_line)
    for x in (222, 378, 510):
        p.drawEllipse(QPointF(x, 668), 46, 46)
        p.drawEllipse(QPointF(x, 668), 18, 18)
    p.drawLine(130, 720, 620, 720)


# ---------------- v1.51 新增模板（自然/生活） ----------------

def _palm(p: QPainter):
    trunk = _path()
    trunk.moveTo(300, 790)
    trunk.quadTo(330, 610, 400, 470)
    trunk.moveTo(356, 788)
    trunk.quadTo(380, 610, 424, 474)
    p.drawPath(trunk)
    for y in (600, 640, 680, 720):
        p.drawLine(330 + (y - 470) * 0.12, y, 372 + (y - 470) * 0.10, y)
    top = QPointF(412, 470)
    for dx, dy in ((-150, -20), (-90, -110), (0, -150), (95, -100), (150, 10)):
        frond = _path()
        frond.moveTo(top.x(), top.y())
        frond.quadTo(top.x() + dx * 0.55, top.y() + dy * 0.75,
                     top.x() + dx, top.y() + dy)
        frond.quadTo(top.x() + dx * 0.5, top.y() + dy * 0.5,
                     top.x(), top.y())
        p.drawPath(frond)
    for x, y in ((398, 470), (424, 486)):
        p.drawEllipse(QPointF(x, y), 16, 14)
    p.drawLine(160, 800, 560, 800)


def _lotus(p: QPainter):
    water = _path()
    water.moveTo(140, 700)
    water.quadTo(240, 730, 360, 706)
    water.quadTo(500, 730, 590, 706)
    p.drawPath(water)
    stem = _path()
    stem.moveTo(360, 700); stem.quadTo(352, 560, 362, 470)
    p.drawPath(stem)
    for i, (dx, rot) in enumerate(((0, 0), (-58, -38), (58, 38))):
        petal = QPainterPath()
        petal.addEllipse(QPointF(360 + dx, 380), 52, 88)
        p.save()
        p.translate(360 + dx, 380); p.rotate(rot)
        p.drawEllipse(QPointF(0, 0), 52, 88)
        p.restore()
    center = QPainterPath()
    center.addEllipse(QPointF(360, 452), 34, 30)
    p.drawPath(center)
    p.save(); p.setBrush(INK)
    for dx in (-14, 0, 14):
        p.drawEllipse(QPointF(360 + dx, 452), 5, 5)
    p.restore()
    lleaf = QPainterPath()
    lleaf.addEllipse(QPointF(230, 726), 90, 22)
    p.drawPath(lleaf)
    notch = _path()
    notch.moveTo(230, 712); notch.lineTo(262, 726)
    p.drawPath(notch)


def _bamboo(p: QPainter):
    for dx in (-52, 0, 52):
        stalk = _path()
        stalk.moveTo(360 + dx - 12, 810)
        stalk.quadTo(360 + dx - 8, 550, 360 + dx + 4, 300)
        stalk.lineTo(360 + dx + 16, 300)
        stalk.quadTo(360 + dx + 6, 550, 360 + dx + 14, 810)
        stalk.closeSubpath()
        p.drawPath(stalk)
        for y in (400, 520, 640, 740):
            p.drawLine(360 + dx - 10 + (810 - y) * 0.012, y,
                       360 + dx + 14 - (810 - y) * 0.01, y)
    for dx, dy, a in ((-70, 380, -34), (66, 350, 30), (-64, 500, -28),
                      (74, 470, 26), (-58, 260, -40)):
        leaf = _path()
        leaf.moveTo(360 + dx, dy)
        leaf.quadTo(360 + dx + 40 * (1 if a > 0 else -1), dy - 14,
                    360 + dx + 86 * (1 if a > 0 else -1), dy + a * 0.4)
        leaf.quadTo(360 + dx + 44 * (1 if a > 0 else -1), dy + 12,
                    360 + dx, dy)
        p.drawPath(leaf)


def _cactus(p: QPainter):
    pot = _path()
    pot.moveTo(280, 730)
    pot.lineTo(300, 810)
    pot.lineTo(430, 810)
    pot.lineTo(450, 730)
    pot.closeSubpath()
    p.drawPath(pot)
    pot_rim = _path()
    pot_rim.addRoundedRect(QRectF(264, 706, 202, 32), 8, 8)
    p.drawPath(pot_rim)
    main = _path()
    main.addRoundedRect(QRectF(316, 360, 98, 350), 48, 48)
    p.drawPath(main)
    arm_l = _path()
    arm_l.addRoundedRect(QRectF(216, 460, 70, 120), 34, 34)
    p.drawPath(arm_l)
    arm_l2 = _path()
    arm_l2.addRoundedRect(QRectF(216, 520, 100, 60), 30, 30)
    p.drawPath(arm_l2)
    arm_r = _path()
    arm_r.addRoundedRect(QRectF(444, 400, 70, 120), 34, 34)
    p.drawPath(arm_r)
    arm_r2 = _path()
    arm_r2.addRoundedRect(QRectF(414, 520, 100, 60), 30, 30)
    p.drawPath(arm_r2)
    flower = _path()
    flower.addEllipse(QPointF(365, 344), 26, 20)
    p.drawPath(flower)
    for x, y in ((334, 420), (392, 480), (350, 550), (398, 620),
                 (240, 500), (240, 560), (480, 440), (480, 500)):
        p.drawEllipse(QPointF(x, y), 5, 5)


def _tv(p: QPainter):
    screen = _path()
    screen.addRoundedRect(QRectF(180, 360, 360, 290), 24, 24)
    p.drawPath(screen)
    inner = _path()
    inner.addRoundedRect(QRectF(206, 386, 308, 238), 14, 14)
    p.drawPath(inner)
    ant_l = _path()
    ant_l.moveTo(300, 360); ant_l.lineTo(214, 216)
    ant_r = _path()
    ant_r.moveTo(420, 360); ant_r.lineTo(506, 216)
    p.drawPath(ant_l)
    p.drawPath(ant_r)
    p.drawEllipse(QPointF(214, 216), 10, 10)
    p.drawEllipse(QPointF(506, 216), 10, 10)
    panel = _path()
    panel.addRoundedRect(QRectF(548, 380, 62, 250), 12, 12)
    p.drawPath(panel)
    p.save(); p.setBrush(INK)
    for y in (412, 442, 472, 502, 532):
        p.drawEllipse(QPointF(579, y), 9, 9)
    p.restore()
    p.drawLine(556, 566, 602, 566)
    stand_l = _path()
    stand_l.moveTo(280, 650); stand_l.lineTo(258, 710)
    stand_r = _path()
    stand_r.moveTo(440, 650); stand_r.lineTo(462, 710)
    p.drawPath(stand_l)
    p.drawPath(stand_r)


def _lamp(p: QPainter):
    shade = _path()
    shade.moveTo(230, 420); shade.lineTo(290, 250); shade.lineTo(430, 250)
    shade.lineTo(490, 420)
    shade.closeSubpath()
    p.drawPath(shade)
    p.drawLine(230, 420, 490, 420)
    stem = _path()
    stem.moveTo(360, 420); stem.lineTo(360, 640)
    p.drawPath(stem)
    base = QPainterPath()
    base.addRoundedRect(QRectF(250, 640, 220, 44), 16, 16)
    p.drawPath(base)
    light = _path()
    light.moveTo(300, 486)
    light.quadTo(280, 560, 300, 612)
    light.moveTo(420, 486)
    light.quadTo(440, 560, 420, 612)
    p.drawPath(light)


def _friedegg(p: QPainter):
    white = _path()
    white.moveTo(230, 420)
    white.quadTo(260, 340, 360, 330)
    white.quadTo(470, 322, 500, 420)
    white.quadTo(522, 480, 480, 560)
    white.quadTo(430, 640, 330, 620)
    white.quadTo(220, 600, 216, 510)
    white.quadTo(214, 460, 230, 420)
    p.drawPath(white)
    yolk = QPainterPath()
    yolk.addEllipse(QPointF(360, 480), 86, 82)
    p.drawPath(yolk)
    shine = _path()
    shine.moveTo(322, 442); shine.quadTo(348, 420, 384, 428)
    p.drawPath(shine)
    pan = _path()
    pan.addEllipse(QPointF(366, 480), 265, 240)
    pan.addEllipse(QPointF(366, 480), 238, 212)
    p.drawPath(pan)
    handle = _path()
    handle.moveTo(628, 440)
    handle.quadTo(672, 430, 668, 470)
    handle.quadTo(664, 508, 626, 522)
    p.drawPath(handle)


def _cap(p: QPainter):
    dome = _path()
    dome.moveTo(200, 520)
    dome.quadTo(200, 340, 360, 340)
    dome.quadTo(520, 340, 520, 520)
    p.drawPath(dome)
    brim = _path()
    brim.moveTo(200, 520)
    brim.quadTo(400, 580, 640, 520)
    brim.quadTo(660, 556, 640, 570)
    brim.quadTo(400, 618, 200, 546)
    p.drawPath(brim)
    seam_l = _path()
    seam_l.moveTo(280, 384); seam_l.quadTo(268, 460, 286, 532)
    seam_r = _path()
    seam_r.moveTo(440, 384); seam_r.quadTo(452, 460, 434, 532)
    seam_m = _path()
    seam_m.moveTo(360, 342); seam_m.lineTo(360, 522)
    p.drawPath(seam_l)
    p.drawPath(seam_r)
    p.drawPath(seam_m)
    button = QPainterPath()
    button.addEllipse(QPointF(360, 340), 20, 16)
    p.drawPath(button)


# ---------------- v1.51 新增模板（节日/四季） ----------------

def _redenv(p: QPainter):
    env = _path()
    env.addRoundedRect(QRectF(240, 280, 240, 440), 18, 18)
    p.drawPath(env)
    flap = _path()
    flap.moveTo(240, 300)
    flap.quadTo(240, 280, 260, 280)
    flap.lineTo(460, 280)
    flap.quadTo(480, 280, 480, 300)
    flap.lineTo(480, 420)
    flap.quadTo(400, 490, 360, 490)
    flap.quadTo(320, 490, 240, 420)
    flap.closeSubpath()
    p.drawPath(flap)
    coin = QPainterPath()
    coin.addEllipse(QPointF(360, 430), 44, 44)
    p.drawPath(coin)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(360, 430), 32, 32)
    p.restore()
    p.drawLine(240, 300, 480, 300)
    for y in (560, 600, 640):
        p.drawLine(240, y, 480, y)


def _tangyuan(p: QPainter):
    bowl = _path()
    bowl.moveTo(200, 520)
    bowl.quadTo(200, 700, 360, 700)
    bowl.quadTo(520, 700, 520, 520)
    p.drawPath(bowl)
    rim = _path()
    rim.addEllipse(QPointF(360, 520), 160, 24)
    p.drawPath(rim)
    for x, y, r in ((270, 468, 42), (372, 452, 46), (460, 474, 38)):
        t = QPainterPath()
        t.addEllipse(QPointF(x, y), r, r * 0.86)
        p.drawPath(t)
    shine = _path()
    shine.moveTo(244, 452); shine.quadTo(264, 432, 292, 436)
    p.drawPath(shine)
    spoon = QPainterPath()
    spoon.addEllipse(QPointF(500, 620), 34, 44)
    p.drawPath(spoon)
    handle = _path()
    handle.moveTo(500, 590); handle.quadTo(560, 520, 590, 500)
    p.drawPath(handle)
    steam = _path()
    st = _path()
    st.moveTo(340, 420)
    st.quadTo(356, 380, 340, 344)
    st.moveTo(400, 424)
    st.quadTo(416, 384, 400, 348)
    p.drawPath(st)


def _zongzi(p: QPainter):
    body = _path()
    body.moveTo(360, 280)
    body.quadTo(500, 380, 520, 640)
    body.quadTo(430, 720, 290, 720)
    body.quadTo(360, 640, 200, 640)
    body.quadTo(220, 380, 360, 280)
    p.drawPath(body)
    band = _path()
    band.moveTo(240, 560)
    band.quadTo(360, 500, 508, 600)
    band.moveTo(300, 720)
    band.quadTo(360, 560, 430, 340)
    p.drawPath(band)
    knot = QPainterPath()
    knot.addEllipse(QPointF(360, 520), 26, 20)
    p.drawPath(knot)
    leaf_edge = _path()
    leaf_edge.moveTo(360, 280); leaf_edge.quadTo(450, 330, 520, 640)
    p.drawPath(leaf_edge)


def _swallow(p: QPainter):
    body = _path()
    body.moveTo(180, 470)
    body.quadTo(300, 380, 450, 400)
    body.quadTo(520, 412, 545, 450)
    body.quadTo(520, 492, 450, 500)
    body.quadTo(300, 520, 180, 470)
    p.drawPath(body)
    tail = _path()
    tail.moveTo(180, 470)
    tail.lineTo(80, 400)
    tail.moveTo(180, 470)
    tail.lineTo(80, 545)
    tail.moveTo(80, 400); tail.quadTo(120, 470, 80, 545)
    p.drawPath(tail)
    head = QPainterPath()
    head.addEllipse(QPointF(545, 428), 46, 40)
    p.drawPath(head)
    beak = _path()
    beak.moveTo(588, 424); beak.lineTo(634, 438); beak.lineTo(588, 448)
    p.drawPath(beak)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(556, 420), 8, 10)
    p.restore()
    for sx in (-1, 1):
        wing = _path()
        wing.moveTo(400, 430)
        wing.quadTo(430, 290 + (60 if sx < 0 else 0), 560, 250 + (70 if sx < 0 else 0))
        wing.quadTo(470, 380, 400, 430)
        p.drawPath(wing)


def _soda(p: QPainter):
    cup = _path()
    cup.moveTo(250, 380)
    cup.quadTo(258, 640, 300, 760)
    cup.lineTo(460, 760)
    cup.quadTo(502, 640, 510, 380)
    p.drawPath(cup)
    lid = _path()
    lid.addRoundedRect(QRectF(236, 352, 288, 34), 10, 10)
    p.drawPath(lid)
    straw = _path()
    straw.moveTo(420, 356)
    straw.quadTo(470, 260, 540, 250)
    straw.moveTo(420, 356)
    straw.lineTo(396, 300)
    p.drawPath(straw)
    bubbles = _path()
    for x, y, r in ((300, 480, 16), (360, 560, 20), (420, 500, 14),
                    (330, 640, 12), (400, 680, 15), (450, 600, 11)):
        bubbles.addEllipse(QPointF(x, y), r, r)
    p.drawPath(bubbles)
    cherry = _path()
    cherry.addEllipse(QPointF(430, 320), 24, 22)
    p.drawPath(cherry)


def _wheat(p: QPainter):
    stalk = _path()
    stalk.moveTo(360, 830)
    stalk.quadTo(352, 620, 366, 380)
    p.drawPath(stalk)
    import math
    for level, (y0, y1) in enumerate(((380, 470), (470, 560), (560, 650))):
        for i in range(3):
            t = i / 2.5
            gy = y0 + (y1 - y0) * t
            g = _path()
            g.moveTo(366, gy + 30)
            g.quadTo(366 + 42 * (1 if i % 2 else -1), gy - 6,
                     366 + 58 * (1 if i % 2 else -1), gy - 34)
            p.drawPath(g)
            g2 = _path()
            g2.moveTo(366, gy + 30)
            g2.quadTo(366 + 20 * (1 if i % 2 else -1), gy - 20,
                      366 + 12 * (1 if i % 2 else -1), gy - 44)
            p.drawPath(g2)
    top = _path()
    top.moveTo(366, 380); top.lineTo(366, 300)
    top.moveTo(354, 330); top.lineTo(366, 296)
    top.moveTo(380, 336); top.lineTo(366, 296)
    p.drawPath(top)
    leaf = _path()
    leaf.moveTo(358, 700); leaf.quadTo(270, 640, 250, 540)
    p.drawPath(leaf)
    leaf2 = _path()
    leaf2.moveTo(362, 760); leaf2.quadTo(452, 700, 470, 600)
    p.drawPath(leaf2)


# ---------------- v1.55 新增模板（动物） ----------------

def _dolphin(p: QPainter):
    body = _path()
    body.moveTo(170, 470)
    body.quadTo(260, 330, 420, 360)
    body.quadTo(530, 385, 560, 470)
    body.quadTo(530, 520, 430, 540)
    body.quadTo(300, 560, 200, 530)
    body.quadTo(160, 515, 170, 470)
    p.drawPath(body)
    beak = _path()
    beak.moveTo(185, 490); beak.lineTo(130, 502); beak.lineTo(190, 516)
    p.drawPath(beak)
    dorsal = _path()
    dorsal.moveTo(370, 372); dorsal.quadTo(400, 290, 455, 320)
    p.drawPath(dorsal)
    tail = _path()
    tail.moveTo(560, 470); tail.quadTo(640, 400, 610, 350)
    tail.moveTo(560, 470); tail.quadTo(650, 470, 640, 420)
    p.drawPath(tail)
    fin = _path()
    fin.moveTo(330, 470); fin.quadTo(370, 545, 420, 510)
    p.drawPath(fin)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(255, 415), 11, 13)
    p.restore()
    smile = _path()
    smile.moveTo(210, 505); smile.quadTo(245, 522, 285, 514)
    p.drawPath(smile)
    for x, y, r in ((565, 300, 12), (610, 260, 9), (590, 220, 7)):
        p.drawEllipse(QPointF(x, y), r, r)


def _camel(p: QPainter):
    humps = _path()
    humps.moveTo(230, 560)
    humps.quadTo(260, 430, 360, 470)
    humps.quadTo(460, 500, 490, 470)
    humps.quadTo(560, 430, 580, 560)
    p.drawPath(humps)
    neck = _path()
    neck.moveTo(580, 560)
    neck.quadTo(600, 420, 585, 330)
    p.drawPath(neck)
    neck2 = _path()
    neck2.moveTo(545, 560)
    neck2.quadTo(555, 425, 545, 335)
    p.drawPath(neck2)
    head = _path()
    head.moveTo(545, 335)
    head.quadTo(542, 280, 585, 270)
    head.quadTo(640, 258, 655, 300)
    head.quadTo(668, 335, 640, 350)
    head.lineTo(560, 350)
    head.quadTo(548, 345, 545, 335)
    p.drawPath(head)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(612, 300), 9, 11)
    p.restore()
    ear = _path()
    ear.addEllipse(QPointF(568, 282), 16, 12)
    p.drawPath(ear)
    mouth = _path()
    mouth.moveTo(650, 322); mouth.quadTo(630, 336, 606, 330)
    p.drawPath(mouth)
    for sx in (-1, 1):
        for i, dx in enumerate((40, 118, 190)):
            leg = _path()
            leg.moveTo(280 + dx + sx * 8, 640)
            leg.lineTo(280 + dx + sx * 2, 790)
            p.drawPath(leg)
            hoof = _path()
            hoof.addEllipse(QPointF(280 + dx + sx * 2, 796), 18, 10)
            p.drawPath(hoof)
    tail = _path()
    tail.moveTo(232, 520); tail.quadTo(190, 500, 178, 430)
    p.drawPath(tail)


def _monkey(p: QPainter):
    head = QPainterPath()
    head.addEllipse(QPointF(360, 500), 165, 155)
    p.drawPath(head)
    inner = _path()
    inner.moveTo(360, 408)
    inner.quadTo(452, 408, 452, 520)
    inner.quadTo(452, 612, 360, 612)
    inner.quadTo(268, 612, 268, 520)
    inner.quadTo(268, 408, 360, 408)
    p.drawPath(inner)
    for sx in (-1, 1):
        ear = QPainterPath()
        ear.addEllipse(QPointF(360 + sx * 160, 428), 52, 52)
        p.drawPath(ear)
        ear_in = QPainterPath()
        ear_in.addEllipse(QPointF(360 + sx * 160, 428), 28, 28)
        p.drawPath(ear_in)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 62, 470), 13, 17)
    p.restore()
    nose = QPainterPath()
    nose.addEllipse(QPointF(360, 528), 14, 10)
    p.drawPath(nose)
    mouth = _path()
    mouth.moveTo(360, 540); mouth.quadTo(328, 574, 296, 550)
    mouth.moveTo(360, 540); mouth.quadTo(392, 574, 424, 550)
    p.drawPath(mouth)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 122, 566), 20, 13)


def _fox(p: QPainter):
    face = _path()
    face.moveTo(360, 640)
    face.quadTo(240, 560, 235, 430)
    face.quadTo(235, 340, 300, 335)
    face.quadTo(330, 333, 360, 360)
    face.quadTo(390, 333, 420, 335)
    face.quadTo(485, 340, 485, 430)
    face.quadTo(480, 560, 360, 640)
    p.drawPath(face)
    for sx in (-1, 1):
        ear = _path()
        ear.moveTo(360 + sx * 58, 380)
        ear.lineTo(360 + sx * 96, 262)
        ear.lineTo(360 + sx * 148, 368)
        ear.closeSubpath()
        p.drawPath(ear)
        ear_in = _path()
        ear_in.moveTo(360 + sx * 74, 384)
        ear_in.lineTo(360 + sx * 96, 310)
        ear_in.lineTo(360 + sx * 126, 372)
        ear.closeSubpath()
        p.drawPath(ear_in)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 68, 470), 12, 16)
    p.restore()
    nose = QPainterPath()
    nose.addEllipse(QPointF(360, 560), 18, 14)
    p.drawPath(nose)
    for sx in (-1, 1):
        fluff = _path()
        fluff.moveTo(360 + sx * 118, 500)
        fluff.quadTo(360 + sx * 142, 540, 360 + sx * 118, 578)
        p.drawPath(fluff)


def _sheep(p: QPainter):
    wool = _path()
    for dx, dy, r in ((-90, 480, 62), (0, 440, 78), (92, 480, 62),
                      (-60, 570, 66), (60, 570, 66), (0, 585, 76)):
        wool.addEllipse(QPointF(360 + dx, dy), r, r * 0.9)
    p.drawPath(wool)
    face = QPainterPath()
    face.addEllipse(QPointF(360, 350), 58, 66)
    p.drawPath(face)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 26, 336), 8, 11)
    p.restore()
    p.drawEllipse(QPointF(360, 382), 8, 6)
    mouth = _path()
    mouth.moveTo(360, 396); mouth.quadTo(348, 406, 338, 398)
    p.drawPath(mouth)
    for sx in (-1, 1):
        leg = _path()
        leg.moveTo(360 + sx * 60, 660); leg.lineTo(360 + sx * 60, 764)
        p.drawPath(leg)
        hoof = _path()
        hoof.addEllipse(QPointF(360 + sx * 60, 770), 16, 10)
        p.drawPath(hoof)


def _starfish(p: QPainter):
    import math
    cx, cy, r1, r2 = 360, 500, 205, 92
    pts = []
    for i in range(10):
        a = -math.pi / 2 + math.pi / 5 * i
        r = r1 if i % 2 == 0 else r2
        pts.append(QPointF(cx + math.cos(a) * r, cy + math.sin(a) * r))
    body = _path()
    body.moveTo(pts[0].x(), pts[0].y())
    for i in range(1, len(pts)):
        prev = pts[i - 1]
        pt = pts[i]
        body.quadTo((pt.x() + prev.x()) / 2,
                    (pt.y() + prev.y()) / 2 - 14,
                    pt.x(), pt.y())
    body.closeSubpath()
    p.drawPath(body)
    for dx, dy in ((0, -90), (0, 0), (-58, 48), (58, 48), (-42, -44), (42, -44)):
        p.drawEllipse(QPointF(360 + dx, 500 + dy), 9, 9)
    smile = _path()
    smile.moveTo(330, 560); smile.quadTo(360, 590, 392, 558)
    p.drawPath(smile)


def _spider(p: QPainter):
    body = QPainterPath()
    body.addEllipse(QPointF(360, 500), 120, 96)
    p.drawPath(body)
    head = QPainterPath()
    head.addEllipse(QPointF(360, 388), 62, 56)
    p.drawPath(head)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        for dy in (-8, 8):
            p.drawEllipse(QPointF(360 + sx * 20, 378 + dy), 8, 9)
    p.restore()
    for sx in (-1, 1):
        for i, dy in enumerate((30, 70, 110, 150)):
            leg = _path()
            leg.moveTo(360 + sx * 108, 480 + dy * 0.4)
            leg.quadTo(360 + sx * (210 - i * 14), 470 + dy,
                       360 + sx * (250 - i * 20), 520 + dy)
            leg.lineTo(360 + sx * (256 - i * 20), 560 + dy)
            p.drawPath(leg)


# ---------------- v1.55 新增模板（交通/自然） ----------------

def _taxi(p: QPainter):
    body = _path()
    body.addRoundedRect(QRectF(150, 520, 420, 130), 34, 34)
    p.drawPath(body)
    cab = _path()
    cab.moveTo(235, 520); cab.lineTo(285, 410); cab.lineTo(470, 410)
    cab.lineTo(520, 520)
    p.drawPath(cab)
    p.drawLine(360, 415, 360, 518)
    rooflight = _path()
    rooflight.addRoundedRect(QRectF(330, 384, 60, 30), 8, 8)
    p.drawPath(rooflight)
    checker = _path()
    for i in range(10):
        x0 = 170 + i * 40
        checker.moveTo(x0, 596)
        checker.lineTo(x0 + 20, 596); checker.lineTo(x0 + 20, 616)
        checker.lineTo(x0, 616); checker.closeSubpath()
    p.drawPath(checker)
    for x in (255, 480):
        p.drawEllipse(QPointF(x, 668), 52, 52)
        p.drawEllipse(QPointF(x, 668), 24, 24)
    p.drawLine(120, 726, 620, 726)


def _steamship(p: QPainter):
    hull = _path()
    hull.moveTo(150, 620); hull.quadTo(360, 690, 570, 620)
    hull.lineTo(540, 710); hull.quadTo(360, 760, 180, 710)
    hull.closeSubpath()
    p.drawPath(hull)
    bridge = _path()
    bridge.addRoundedRect(QRectF(280, 480, 160, 140), 12, 12)
    p.drawPath(bridge)
    for y in (520, 556, 590):
        p.drawLine(280, y, 440, y)
    chimney1 = _path()
    chimney1.addRoundedRect(QRectF(310, 400, 56, 80), 10, 10)
    p.drawPath(chimney1)
    chimney2 = _path()
    chimney2.addRoundedRect(QRectF(390, 400, 56, 80), 10, 10)
    p.drawPath(chimney2)
    smoke = _path()
    for dx, dy in ((338, 380), (418, 380)):
        smoke.moveTo(dx, dy)
        smoke.quadTo(dx + 26, dy - 30, dx, dy - 58)
        smoke.quadTo(dx - 20, dy - 80, dx + 8, dy - 104)
    p.drawPath(smoke)
    porthole = _path()
    for x in (230, 296, 362, 428, 494):
        porthole.addEllipse(QPointF(x, 640), 14, 14)
    p.drawPath(porthole)
    flag = _path()
    flag.moveTo(360, 480); flag.lineTo(330, 450); flag.lineTo(360, 424)
    p.drawPath(flag)
    waves = _path()
    waves.moveTo(140, 790)
    waves.quadTo(200, 764, 260, 790)
    waves.quadTo(320, 816, 380, 790)
    waves.quadTo(440, 764, 500, 790)
    waves.quadTo(560, 816, 620, 790)
    p.drawPath(waves)


def _tractor(p: QPainter):
    rear = _path()
    rear.addEllipse(QPointF(470, 610), 108, 108)
    p.drawPath(rear)
    rear_hub = _path()
    rear_hub.addEllipse(QPointF(470, 610), 40, 40)
    p.drawPath(rear_hub)
    for i in range(8):
        import math
        a = math.pi / 4 * i
        p.drawLine(QPointF(470 + math.cos(a) * 22, 610 + math.sin(a) * 22),
                   QPointF(470 + math.cos(a) * 100, 610 + math.sin(a) * 100))
    front = _path()
    front.addEllipse(QPointF(220, 640), 56, 56)
    p.drawPath(front)
    front_hub = _path()
    front_hub.addEllipse(QPointF(220, 640), 20, 20)
    p.drawPath(front_hub)
    engine = _path()
    engine.addRoundedRect(QRectF(180, 500, 190, 110), 14, 14)
    p.drawPath(engine)
    chimney = _path()
    chimney.addRoundedRect(QRectF(198, 420, 40, 84), 8, 8)
    p.drawPath(chimney)
    cab = _path()
    cab.moveTo(370, 610); cab.lineTo(370, 460); cab.lineTo(470, 460)
    cab.lineTo(560, 610)
    p.drawPath(cab)
    seat = _path()
    seat.moveTo(392, 466); seat.lineTo(444, 466)
    p.drawPath(seat)
    p.drawLine(150, 744, 620, 744)


def _willow(p: QPainter):
    trunk = _path()
    trunk.moveTo(330, 790); trunk.quadTo(336, 640, 320, 500)
    trunk.moveTo(384, 788); trunk.quadTo(378, 650, 386, 505)
    p.drawPath(trunk)
    crown = _path()
    crown.addEllipse(QPointF(360, 400), 170, 120)
    p.drawPath(crown)
    for dx in (-190, -120, -50, 30, 100, 170):
        strand = _path()
        strand.moveTo(360 + dx * 0.7, 430)
        strand.quadTo(360 + dx, 560, 360 + dx * 0.82, 740)
        p.drawPath(strand)
        for ly in (560, 620, 680, 730):
            lx = 360 + dx * 0.82 * (ly / 740) if abs(dx) > 100 else 360 + dx
            p.drawEllipse(QPointF(360 + dx * (0.55 + 0.35 * ly / 740), ly), 9, 5)


def _scarecrow(p: QPainter):
    pole = _path()
    pole.moveTo(360, 420); pole.lineTo(360, 790)
    pole.moveTo(330, 790); pole.lineTo(390, 790)
    p.drawPath(pole)
    arms = _path()
    arms.moveTo(200, 480); arms.lineTo(520, 480)
    p.drawPath(arms)
    for sx in (-1, 1):
        hand = _path()
        hand.moveTo(360 + sx * 158, 466); hand.lineTo(360 + sx * 158, 496)
        p.drawPath(hand)
    shirt = _path()
    shirt.moveTo(300, 420); shirt.lineTo(420, 420)
    shirt.lineTo(438, 560); shirt.lineTo(282, 560)
    shirt.closeSubpath()
    p.drawPath(shirt)
    patch = _path()
    patch.addRoundedRect(QRectF(370, 460, 44, 44), 6, 6)
    p.drawPath(patch)
    for x, y in ((382, 472), (408, 492), (382, 492)):
        p.drawEllipse(QPointF(x, y), 4, 4)
    head = QPainterPath()
    head.addEllipse(QPointF(360, 340), 74, 74)
    p.drawPath(head)
    p.save(); p.setBrush(INK)
    for sx in (-1, 1):
        p.drawEllipse(QPointF(360 + sx * 30, 322), 10, 12)
    p.restore()
    smile = _path()
    smile.moveTo(332, 368); smile.quadTo(360, 392, 388, 368)
    p.drawPath(smile)
    hat = _path()
    hat.addRoundedRect(QRectF(296, 238, 128, 30), 8, 8)
    hat.moveTo(320, 240); hat.lineTo(332, 190); hat.lineTo(388, 190)
    hat.lineTo(400, 240)
    p.drawPath(hat)
    straw_top = _path()
    straw_top.moveTo(360, 190); straw_top.lineTo(360, 156)
    straw_top.moveTo(340, 196); straw_top.lineTo(332, 166)
    straw_top.moveTo(382, 196); straw_top.lineTo(392, 166)
    p.drawPath(straw_top)
    bird = _path()
    bird.addEllipse(QPointF(518, 448), 26, 20)
    bird.moveTo(540, 438); bird.lineTo(560, 430)
    p.drawPath(bird)


def _snowmountain(p: QPainter):
    m1 = _path()
    m1.moveTo(130, 720); m1.lineTo(340, 330); m1.lineTo(550, 720)
    p.drawPath(m1)
    snow = _path()
    snow.moveTo(278, 425)
    snow.lineTo(300, 455); snow.lineTo(320, 425); snow.lineTo(340, 458)
    snow.lineTo(360, 425); snow.lineTo(380, 458); snow.lineTo(400, 425)
    p.drawPath(snow)
    m2 = _path()
    m2.moveTo(460, 720); m2.lineTo(570, 480); m2.lineTo(660, 660)
    p.drawPath(m2)
    pine = _path()
    for bx in (170, 590):
        pine.moveTo(bx, 720); pine.lineTo(bx + 34, 620); pine.lineTo(bx + 68, 720)
        pine.closeSubpath()
    p.drawPath(pine)
    ground = _path()
    ground.moveTo(100, 724); ground.quadTo(360, 748, 620, 724)
    p.drawPath(ground)


# ---------------- v1.55 新增模板（生活/节日/四季） ----------------

def _fridge(p: QPainter):
    body = _path()
    body.addRoundedRect(QRectF(280, 260, 160, 520), 16, 16)
    p.drawPath(body)
    divider = _path()
    divider.moveTo(280, 460); divider.lineTo(440, 460)
    p.drawPath(divider)
    handle_l = _path()
    handle_l.addRoundedRect(QRectF(412, 300, 14, 90), 7, 7)
    p.drawPath(handle_l)
    handle_b = _path()
    handle_b.addRoundedRect(QRectF(412, 490, 14, 80), 7, 7)
    p.drawPath(handle_b)
    for sx in (-1, 1):
        foot = _path()
        foot.moveTo(280 + (160 if sx > 0 else 0), 780)
        foot.lineTo(280 + (160 if sx > 0 else 0), 800)
        p.drawPath(foot)
    ice = _path()
    ice.addRoundedRect(QRectF(306, 300, 60, 40), 8, 8)
    p.drawPath(ice)
    p.drawLine(306, 340, 366, 340)


def _washer(p: QPainter):
    body = _path()
    body.addRoundedRect(QRectF(240, 280, 240, 480), 18, 18)
    p.drawPath(body)
    panel = _path()
    panel.addRoundedRect(QRectF(262, 304, 196, 74), 12, 12)
    p.drawPath(panel)
    knob = _path()
    knob.addEllipse(QPointF(300, 342), 22, 22)
    p.drawPath(knob)
    for i in range(3):
        p.drawLine(352 + i * 34, 328, 352 + i * 34, 356)
    door = _path()
    door.addEllipse(QPointF(360, 540), 88, 88)
    p.drawPath(door)
    door_in = _path()
    door_in.addEllipse(QPointF(360, 540), 66, 66)
    p.drawPath(door_in)
    powder = _path()
    powder.addRoundedRect(QRectF(262, 396, 88, 40), 8, 8)
    p.drawPath(powder)
    for sx in (-1, 1):
        foot = _path()
        foot.moveTo(240 + (240 if sx > 0 else 0), 760)
        foot.lineTo(240 + (240 if sx > 0 else 0), 786)
        p.drawPath(foot)


def _sofa(p: QPainter):
    back = _path()
    back.addRoundedRect(QRectF(190, 380, 340, 200), 34, 34)
    p.drawPath(back)
    seat = _path()
    seat.addRoundedRect(QRectF(190, 540, 340, 120), 22, 22)
    p.drawPath(seat)
    for sx in (-1, 1):
        arm = _path()
        arm.addRoundedRect(QRectF(160 + (240 if sx > 0 else 0), 440, 80, 210), 26, 26)
        p.drawPath(arm)
    cushion = _path()
    cushion.moveTo(360, 540); cushion.lineTo(360, 660)
    p.drawPath(cushion)
    for sx in (-1, 1):
        leg = _path()
        leg.moveTo(210 + (260 if sx > 0 else 0), 660)
        leg.lineTo(210 + (260 if sx > 0 else 0), 710)
        p.drawPath(leg)
    pillow = _path()
    pillow.addRoundedRect(QRectF(230, 440, 90, 90), 18, 18)
    p.drawPath(pillow)
    p.save(); p.setBrush(INK)
    for dx in (-12, 12):
        p.drawEllipse(QPointF(275 + dx, 485), 5, 5)
    p.restore()


def _giftbox(p: QPainter):
    box = _path()
    box.addRoundedRect(QRectF(240, 460, 240, 280), 14, 14)
    p.drawPath(box)
    lid = _path()
    lid.addRoundedRect(QRectF(220, 400, 280, 80), 14, 14)
    p.drawPath(lid)
    ribbon = _path()
    ribbon.moveTo(360, 400); ribbon.lineTo(360, 740)
    p.drawPath(ribbon)
    bow = _path()
    bow.moveTo(360, 400)
    bow.quadTo(280, 380, 300, 320)
    bow.quadTo(330, 296, 360, 356)
    bow.moveTo(360, 400)
    bow.quadTo(440, 380, 420, 320)
    bow.quadTo(390, 296, 360, 356)
    bow.addEllipse(QPointF(360, 372), 20, 14)
    p.drawPath(bow)
    dots = _path()
    for x, y in ((300, 520), (300, 620), (430, 540), (430, 660)):
        dots.addEllipse(QPointF(x, y), 16, 16)
    p.drawPath(dots)


def _sprout(p: QPainter):
    soil = _path()
    soil.moveTo(220, 780)
    soil.quadTo(360, 748, 500, 780)
    p.drawPath(soil)
    stem = _path()
    stem.moveTo(360, 772); stem.quadTo(356, 620, 362, 520)
    p.drawPath(stem)
    leaf_l = _path()
    leaf_l.moveTo(360, 640)
    leaf_l.quadTo(250, 620, 240, 500)
    leaf_l.quadTo(340, 500, 360, 610)
    leaf_l.closeSubpath()
    p.drawPath(leaf_l)
    leaf_r = _path()
    leaf_r.moveTo(362, 540)
    leaf_r.quadTo(470, 520, 480, 400)
    leaf_r.quadTo(380, 402, 362, 516)
    leaf_r.closeSubpath()
    p.drawPath(leaf_r)
    top = _path()
    top.moveTo(362, 520)
    top.quadTo(330, 440, 362, 380)
    top.quadTo(394, 440, 362, 520)
    p.drawPath(top)
    dew = _path()
    dew.addEllipse(QPointF(300, 480), 12, 14)
    p.drawPath(dew)


def _ginkgo(p: QPainter):
    fan = _path()
    fan.moveTo(360, 520)
    fan.quadTo(240, 500, 230, 380)
    fan.quadTo(250, 280, 360, 270)
    fan.quadTo(470, 280, 490, 380)
    fan.quadTo(480, 500, 360, 520)
    p.drawPath(fan)
    notch = _path()
    notch.moveTo(318, 330); notch.quadTo(360, 360, 402, 330)
    p.drawPath(notch)
    veins = _path()
    for dx in (-80, -44, 0, 44, 80):
        veins.moveTo(360, 500)
        veins.quadTo(360 + dx * 0.4, 380, 360 + dx, 300)
    p.drawPath(veins)
    stem = _path()
    stem.moveTo(360, 520); stem.quadTo(352, 660, 366, 780)
    p.drawPath(stem)


def _snowflake(p: QPainter):
    import math
    cx, cy = 360, 500
    for i in range(6):
        a = math.pi / 3 * i
        x1 = cx + math.cos(a) * 26
        y1 = cy + math.sin(a) * 26
        x2 = cx + math.cos(a) * 190
        y2 = cy + math.sin(a) * 190
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
        for tip in (0.66, 0.88):
            bx = cx + math.cos(a) * 190 * tip
            by = cy + math.sin(a) * 190 * tip
            for side in (-1, 1):
                a2 = a + side * math.pi / 5
                bx2 = bx + math.cos(a2) * 52
                by2 = by + math.sin(a2) * 52
                p.drawLine(QPointF(bx, by), QPointF(bx2, by2))
    center = QPainterPath()
    center.addEllipse(QPointF(cx, cy), 30, 30)
    p.drawPath(center)
    p.save(); p.setBrush(INK)
    for i in range(6):
        a = math.pi / 3 * i
        p.drawEllipse(QPointF(cx + math.cos(a) * 14, cy + math.sin(a) * 14), 5, 5)
    p.restore()


# ---------------- v1.58 新增模板（动物） ----------------
def _dino(p: QPainter):
    # 身体
    p.drawEllipse(QPointF(330, 620), 175, 110)
    # 背部小丘
    for x, y, w, h in ((270, 500, 60, 36), (335, 494, 62, 38), (400, 502, 58, 34)):
        p.drawArc(QRectF(x, y, w, h), 10 * 16, 160 * 16)
    # 脖子（两条弧线，上端接入头部）
    n1 = _path()
    n1.moveTo(425, 550)
    n1.quadTo(505, 470, 500, 372)
    p.drawPath(n1)
    n2 = _path()
    n2.moveTo(490, 650)
    n2.quadTo(575, 545, 575, 385)
    p.drawPath(n2)
    # 头
    p.drawEllipse(QPointF(548, 335), 60, 42)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(534, 320), 10, 12)
    p.restore()
    p.drawArc(QRectF(556, 345, 44, 32), 190 * 16, -150 * 16)
    p.drawEllipse(QPointF(592, 330), 5, 6)
    # 尾巴（两条渐收曲线，汇聚成尾尖）
    t1 = _path()
    t1.moveTo(165, 578)
    t1.quadTo(60, 645, 66, 768)
    p.drawPath(t1)
    t2 = _path()
    t2.moveTo(160, 648)
    t2.quadTo(105, 715, 70, 770)
    p.drawPath(t2)
    # 前后两条粗腿（两对）
    for x in (205, 390):
        leg = _path()
        leg.moveTo(x, 718)
        leg.lineTo(x - 2, 845)
        leg.quadTo(x + 27, 868, x + 56, 845)
        leg.lineTo(x + 54, 715)
        p.drawPath(leg)
    # 肚皮纹（两条，位于腿上方）
    for y in (655, 690):
        p.drawArc(QRectF(245, y, 180, 42), 180 * 16, 180 * 16)


def _horse(p: QPainter):
    # 身体
    p.drawEllipse(QPointF(330, 575), 160, 98)
    # 脖子
    n1 = _path()
    n1.moveTo(420, 520)
    n1.quadTo(470, 430, 468, 355)
    p.drawPath(n1)
    n2 = _path()
    n2.moveTo(482, 605)
    n2.quadTo(540, 480, 522, 375)
    p.drawPath(n2)
    # 头（斜置椭圆）
    p.save()
    p.translate(532, 330)
    p.rotate(35)
    p.drawEllipse(QPointF(0, 0), 58, 32)
    p.restore()
    # 耳朵
    e1 = _path()
    e1.moveTo(492, 292)
    e1.lineTo(478, 250)
    e1.lineTo(516, 278)
    p.drawPath(e1)
    e2 = _path()
    e2.moveTo(520, 282)
    e2.lineTo(516, 238)
    e2.lineTo(548, 272)
    p.drawPath(e2)
    # 眼睛 / 鼻孔 / 嘴
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(516, 316), 8, 10)
    p.restore()
    p.drawEllipse(QPointF(574, 306), 5, 6)
    p.drawArc(QRectF(560, 330, 34, 24), 200 * 16, 120 * 16)
    # 鬃毛（脖子后侧一排小弧）
    for dx, dy, w in ((455, 430, 46), (466, 480, 50), (478, 530, 54)):
        p.drawArc(QRectF(dx - w / 2, dy - 20, w, 44), 200 * 16, 140 * 16)
    # 尾巴（两条飘线）
    t1 = _path()
    t1.moveTo(178, 545)
    t1.quadTo(90, 600, 92, 730)
    p.drawPath(t1)
    t2 = _path()
    t2.moveTo(172, 585)
    t2.quadTo(120, 660, 132, 762)
    p.drawPath(t2)
    # 四条腿 + 蹄
    for x in (222, 282, 392, 448):
        leg = _path()
        leg.moveTo(x, 655)
        leg.lineTo(x - 2, 790)
        leg.quadTo(x + 24, 812, x + 48, 790)
        leg.lineTo(x + 46, 650)
        p.drawPath(leg)
        p.drawLine(QPointF(x - 2, 800), QPointF(x + 44, 800))
    # 鬃毛备用：鞍毯
    p.drawArc(QRectF(240, 480, 190, 130), 30 * 16, 120 * 16)


def _squirrel(p: QPainter):
    # 大尾巴（闭合的弯月形蓬松尾）
    tail = _path()
    tail.moveTo(402, 640)
    tail.quadTo(600, 620, 585, 420)
    tail.quadTo(575, 280, 450, 255)
    tail.quadTo(500, 330, 505, 420)
    tail.quadTo(510, 560, 405, 585)
    p.drawPath(tail)
    # 尾巴内侧两道纹
    p.drawArc(QRectF(470, 420, 100, 76), 190 * 16, 110 * 16)
    p.drawArc(QRectF(450, 510, 110, 78), 190 * 16, 110 * 16)
    # 身体
    p.drawEllipse(QPointF(320, 600), 115, 125)
    # 肚皮
    p.drawArc(QRectF(258, 570, 124, 110), 180 * 16, 180 * 16)
    # 头
    p.drawEllipse(QPointF(320, 430), 95, 82)
    # 耳朵
    e1 = _path()
    e1.moveTo(252, 375)
    e1.quadTo(238, 300, 288, 325)
    p.drawPath(e1)
    e2 = _path()
    e2.moveTo(388, 375)
    e2.quadTo(402, 300, 352, 325)
    p.drawPath(e2)
    # 眼睛 / 鼻 / 嘴 / 腮
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(288, 418), 10, 12)
    p.drawEllipse(QPointF(352, 418), 10, 12)
    p.drawEllipse(QPointF(320, 450), 7, 6)
    p.restore()
    p.drawArc(QRectF(296, 462, 48, 32), 200 * 16, 140 * 16)
    for dx in (-62, 62):
        p.drawArc(QRectF(320 + dx - 18, 440, 36, 24), 200 * 16, 140 * 16)
    # 手臂（伸向橡果）
    p.drawArc(QRectF(250, 528, 70, 62), 120 * 16, 130 * 16)
    p.drawArc(QRectF(320, 528, 70, 62), 290 * 16, 130 * 16)
    # 橡果（帽 + 果身 + 柄）
    p.drawEllipse(QPointF(320, 578), 27, 30)
    cap = _path()
    cap.moveTo(293, 566)
    cap.quadTo(320, 534, 347, 566)
    p.drawPath(cap)
    p.drawLine(QPointF(320, 536), QPointF(320, 522))
    # 脚
    p.drawEllipse(QPointF(288, 728), 30, 17)
    p.drawEllipse(QPointF(352, 728), 30, 17)


def _whale(p: QPainter):
    # 身体
    p.drawEllipse(QPointF(360, 600), 215, 120)
    # 尾巴（上下两片大叶形）
    f1 = _path()
    f1.moveTo(162, 585)
    f1.quadTo(80, 515, 58, 405)
    f1.quadTo(150, 455, 172, 555)
    p.drawPath(f1)
    f2 = _path()
    f2.moveTo(150, 625)
    f2.quadTo(85, 655, 72, 745)
    f2.quadTo(150, 700, 165, 635)
    p.drawPath(f2)
    # 水柱（两股）+ 水珠
    j1 = _path()
    j1.moveTo(298, 480)
    j1.quadTo(268, 415, 283, 368)
    p.drawPath(j1)
    j2 = _path()
    j2.moveTo(312, 480)
    j2.quadTo(348, 415, 331, 368)
    p.drawPath(j2)
    for dx, dy, r in ((283, 335, 11), (331, 338, 9), (307, 305, 8)):
        p.drawEllipse(QPointF(dx, dy), r, r)
    # 眼睛 / 大笑嘴
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(438, 556), 11, 13)
    p.restore()
    smile = _path()
    smile.moveTo(408, 640)
    smile.quadTo(480, 700, 556, 628)
    p.drawPath(smile)
    # 侧鳍
    p.save()
    p.translate(360, 655)
    p.rotate(18)
    p.drawEllipse(QPointF(0, 0), 46, 26)
    p.restore()
    # 肚皮纹
    for y in (640, 668):
        p.drawArc(QRectF(230, y, 190, 52), 180 * 16, 180 * 16)


def _ladybug(p: QPainter):
    import math
    # 身体
    p.drawEllipse(QPointF(360, 550), 172, 158)
    # 头（顶部半圆弧）
    p.drawArc(QRectF(292, 366, 136, 108), 0 * 16, 180 * 16)
    # 触角（两条 + 端点）
    a1 = _path()
    a1.moveTo(330, 372)
    a1.quadTo(306, 322, 282, 308)
    p.drawPath(a1)
    a2 = _path()
    a2.moveTo(390, 372)
    a2.quadTo(414, 322, 438, 308)
    p.drawPath(a2)
    p.drawEllipse(QPointF(280, 304), 8, 8)
    p.drawEllipse(QPointF(440, 304), 8, 8)
    # 眼睛 + 微笑
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(336, 412), 8, 10)
    p.drawEllipse(QPointF(384, 412), 8, 10)
    p.restore()
    p.drawArc(QRectF(338, 428, 44, 26), 210 * 16, 120 * 16)
    # 翅中线
    p.drawLine(QPointF(360, 470), QPointF(360, 706))
    # 翅膀圆点（左右各 4）
    for dx, dy, r in ((-95, 500, 21), (-52, 590, 17), (-112, 620, 15), (-55, 665, 13)):
        p.drawEllipse(QPointF(360 + dx, dy), r, r)
        p.drawEllipse(QPointF(360 - dx, dy), r, r)
    # 腿（每侧三条，折弯两段式）
    for sx in (-1, 1):
        for dy in (520, 580, 648):
            leg = _path()
            leg.moveTo(360 + sx * 155, dy)
            leg.quadTo(360 + sx * 232, dy - 14, 360 + sx * 222, dy + 34)
            leg.quadTo(360 + sx * 214, dy + 62, 360 + sx * 186, dy + 72)
            p.drawPath(leg)


def _hippo(p: QPainter):
    # 身体
    p.drawEllipse(QPointF(360, 645), 185, 112)
    # 大头
    p.drawEllipse(QPointF(360, 430), 152, 108)
    # 耳朵
    p.drawEllipse(QPointF(248, 332), 26, 22)
    p.drawEllipse(QPointF(472, 332), 26, 22)
    # 鼻孔
    p.drawEllipse(QPointF(318, 402), 7, 9)
    p.drawEllipse(QPointF(402, 402), 7, 9)
    # 大嘴
    p.drawArc(QRectF(268, 428, 184, 84), 200 * 16, 140 * 16)
    # 牙齿
    for x in (312, 382):
        tooth = _path()
        tooth.moveTo(x, 512)
        tooth.lineTo(x, 542)
        tooth.quadTo(x + 17, 560, x + 34, 542)
        tooth.lineTo(x + 34, 508)
        p.drawPath(tooth)
    # 眼睛
    for dx in (-58, 58):
        p.drawEllipse(QPointF(360 + dx, 372), 17, 17)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(302, 374), 7, 8)
    p.drawEllipse(QPointF(418, 374), 7, 8)
    p.restore()
    # 腿
    for x in (258, 438):
        leg = _path()
        leg.moveTo(x, 730)
        leg.lineTo(x - 2, 838)
        leg.quadTo(x + 28, 860, x + 56, 838)
        leg.lineTo(x + 54, 728)
        p.drawPath(leg)
    # 小尾巴
    p.drawArc(QRectF(540, 640, 60, 60), 60 * 16, 90 * 16)


# ---------------- v1.58 新增模板（交通） ----------------
def _excavator(p: QPainter):
    # 履带底盘
    p.drawRoundedRect(QRectF(130, 640, 370, 118), 56, 56)
    for cx in (196, 290, 384):
        p.drawEllipse(QPointF(cx, 700), 30, 30)
        p.drawEllipse(QPointF(cx, 700), 10, 10)
    # 驾驶室 + 车窗
    p.drawRoundedRect(QRectF(155, 398, 185, 242), 16, 16)
    p.drawRoundedRect(QRectF(180, 424, 135, 128), 10, 10)
    # 机身 + 烟囱
    p.drawRect(QRectF(340, 478, 145, 162))
    p.drawRect(QRectF(356, 438, 26, 40))
    # 大臂（两条）+ 关节
    b1 = _path()
    b1.moveTo(478, 505)
    b1.lineTo(556, 320)
    p.drawPath(b1)
    b2 = _path()
    b2.moveTo(516, 540)
    b2.lineTo(588, 355)
    p.drawPath(b2)
    p.drawEllipse(QPointF(494, 520), 15, 15)
    p.drawEllipse(QPointF(572, 338), 13, 13)
    # 小臂
    a1 = _path()
    a1.moveTo(560, 326)
    a1.lineTo(606, 425)
    p.drawPath(a1)
    a2 = _path()
    a2.moveTo(592, 358)
    a2.lineTo(636, 452)
    p.drawPath(a2)
    p.drawEllipse(QPointF(612, 438), 12, 12)
    # 铲斗 + 斗齿
    bucket = _path()
    bucket.moveTo(608, 444)
    bucket.quadTo(596, 530, 648, 552)
    bucket.quadTo(700, 566, 692, 500)
    bucket.lineTo(640, 452)
    p.drawPath(bucket)
    for i in range(3):
        x = 640 + i * 22
        p.drawLine(QPointF(x + 6, 560), QPointF(x, 578))


def _firetruck(p: QPainter):
    # 车身
    p.drawRoundedRect(QRectF(110, 425, 480, 235), 20, 20)
    # 驾驶室分隔
    p.drawLine(QPointF(235, 425), QPointF(235, 660))
    # 车窗
    p.drawRoundedRect(QRectF(135, 455, 72, 92), 10, 10)
    # 警灯（圆顶）
    p.drawArc(QRectF(140, 388, 55, 40), 0 * 16, 180 * 16)
    p.drawLine(QPointF(140, 408), QPointF(140, 425))
    p.drawLine(QPointF(195, 408), QPointF(195, 425))
    # 梯子（车顶）
    p.drawLine(QPointF(300, 388), QPointF(560, 388))
    p.drawLine(QPointF(300, 415), QPointF(560, 415))
    for i in range(5):
        x = 318 + i * 50
        p.drawLine(QPointF(x, 388), QPointF(x, 415))
    # 车身细节：水带卷 + 储物格
    p.drawEllipse(QPointF(330, 545), 42, 42)
    p.drawEllipse(QPointF(330, 545), 17, 17)
    p.drawRect(QRectF(410, 505, 62, 62))
    p.drawRect(QRectF(500, 505, 62, 62))
    # 车轮
    for cx in (200, 470):
        p.drawEllipse(QPointF(cx, 700), 55, 55)
        p.drawEllipse(QPointF(cx, 700), 24, 24)
    # 地面线
    p.drawLine(QPointF(90, 758), QPointF(630, 758))


def _sailboat(p: QPainter):
    # 船体
    hull = _path()
    hull.moveTo(150, 640)
    hull.lineTo(570, 640)
    hull.quadTo(540, 745, 440, 752)
    hull.lineTo(280, 752)
    hull.quadTo(180, 745, 150, 640)
    p.drawPath(hull)
    # 桅杆
    p.drawLine(QPointF(360, 248), QPointF(360, 640))
    # 大帆（右）
    main = _path()
    main.moveTo(376, 278)
    main.quadTo(498, 430, 545, 612)
    main.lineTo(376, 612)
    main.closeSubpath()
    p.drawPath(main)
    # 前帆（左）
    jib = _path()
    jib.moveTo(344, 312)
    jib.quadTo(256, 452, 226, 612)
    jib.lineTo(344, 612)
    jib.closeSubpath()
    p.drawPath(jib)
    # 帆横杆
    p.drawLine(QPointF(360, 612), QPointF(545, 612))
    # 旗
    flag = _path()
    flag.moveTo(360, 248)
    flag.lineTo(412, 266)
    flag.lineTo(360, 284)
    p.drawPath(flag)
    # 波浪
    for y in (800, 852):
        w = _path()
        w.moveTo(110, y)
        x = 110
        while x < 590:
            w.quadTo(x + 25, y - 24, x + 50, y)
            w.quadTo(x + 75, y + 24, x + 100, y)
            x += 100
        p.drawPath(w)


# ---------------- v1.58 新增模板（自然） ----------------
def _sunflower(p: QPainter):
    import math
    cx, cy = 360, 380
    # 花瓣（16 片旋转椭圆）
    for i in range(16):
        p.save()
        p.translate(cx, cy)
        p.rotate(i * 22.5)
        p.drawEllipse(QPointF(0, -125), 30, 58)
        p.restore()
    # 花盘 + 籽点
    p.drawEllipse(QPointF(cx, cy), 78, 78)
    for i in range(8):
        a = math.pi / 4 * i
        p.drawEllipse(QPointF(cx + math.cos(a) * 42, cy + math.sin(a) * 42), 6, 6)
    p.drawEllipse(QPointF(cx, cy), 10, 10)
    # 茎（两条微弯竖线）
    s1 = _path()
    s1.moveTo(348, 458)
    s1.quadTo(342, 660, 346, 880)
    p.drawPath(s1)
    s2 = _path()
    s2.moveTo(372, 458)
    s2.quadTo(378, 660, 374, 880)
    p.drawPath(s2)
    # 叶子（左右两片）
    leaf1 = _path()
    leaf1.moveTo(347, 640)
    leaf1.quadTo(238, 598, 205, 662)
    leaf1.quadTo(262, 712, 347, 688)
    p.drawPath(leaf1)
    l1v = _path()
    l1v.moveTo(347, 664)
    l1v.quadTo(285, 655, 240, 668)
    p.drawPath(l1v)
    leaf2 = _path()
    leaf2.moveTo(374, 730)
    leaf2.quadTo(482, 688, 515, 752)
    leaf2.quadTo(458, 802, 374, 778)
    p.drawPath(leaf2)
    l2v = _path()
    l2v.moveTo(374, 754)
    l2v.quadTo(440, 745, 488, 758)
    p.drawPath(l2v)


def _waves(p: QPainter):
    # 三层起伏波浪线（末端带小卷）
    for y, x0, x1 in ((390, 90, 480), (560, 130, 540), (730, 90, 520)):
        w = _path()
        w.moveTo(x0, y)
        x = x0
        while x < x1 - 20:
            w.quadTo(x + 24, y - 28, x + 48, y)
            w.quadTo(x + 72, y + 28, x + 96, y)
            x += 96
        p.drawPath(w)
        # 行尾小卷
        curl = _path()
        curl.moveTo(x1, y)
        curl.quadTo(x1 + 62, y - 44, x1 + 58, y + 8)
        curl.quadTo(x1 + 54, y + 38, x1 + 26, y + 26)
        p.drawPath(curl)
    # 水珠
    for dx, dy, r in ((500, 300, 12), (548, 262, 9), (586, 316, 7),
                      (180, 470, 8), (230, 508, 6)):
        p.drawEllipse(QPointF(dx, dy), r, r)
    # 小鱼（点缀，底部）
    p.drawEllipse(QPointF(520, 640), 52, 34)
    ftail = _path()
    ftail.moveTo(568, 640)
    ftail.lineTo(608, 612)
    ftail.lineTo(608, 668)
    ftail.closeSubpath()
    p.drawPath(ftail)
    p.save(); p.setBrush(INK)
    p.drawEllipse(QPointF(494, 632), 6, 7)
    p.restore()


# ---------------- v1.58 新增模板（生活） ----------------
def _donut(p: QPainter):
    import math
    cx, cy = 360, 470
    # 外圈 / 内孔
    p.drawEllipse(QPointF(cx, cy), 195, 175)
    p.drawEllipse(QPointF(cx, cy), 72, 64)
    # 糖霜边：沿外圈上部的弧线 + 5 处下挂糖浆滴
    nodes = []
    for i in range(6):
        a = math.pi * (1 - i / 5)
        nodes.append((cx + math.cos(a) * 185, cy - math.sin(a) * 130))
    icing = _path()
    icing.moveTo(nodes[0][0], nodes[0][1])
    for i in range(5):
        x0, y0 = nodes[i]
        x1, y1 = nodes[i + 1]
        icing.quadTo((x0 + x1) / 2, max(y0, y1) + 50, x1, y1)
    p.drawPath(icing)
    # 糖针（落在糖霜带内：上缘与外圈之间）
    for dx, dy, ang in ((-75, -148, 40), (-20, -158, 15), (35, -150, 70),
                        (85, -138, 30), (-120, -118, 55), (120, -112, 25),
                        (150, -92, 60), (-150, -90, 80)):
        p.save()
        p.translate(cx + dx, cy + dy)
        p.rotate(ang)
        p.drawLine(QPointF(-12, 0), QPointF(12, 0))
        p.restore()


def _burger(p: QPainter):
    # 顶面包（拱形）
    top = _path()
    top.moveTo(160, 470)
    top.quadTo(160, 330, 360, 330)
    top.quadTo(560, 330, 560, 470)
    p.drawPath(top)
    # 芝麻（小弧）
    for dx, dy in ((-92, 398), (-32, 372), (40, 382), (100, 408),
                   (-60, 432), (18, 432), (92, 446)):
        p.drawArc(QRectF(360 + dx - 9, dy - 5, 18, 10), 30 * 16, 120 * 16)
    # 生菜（波浪边）
    let = _path()
    let.moveTo(150, 492)
    x = 150
    while x < 548:
        let.quadTo(x + 16, 522, x + 33, 496)
        let.quadTo(x + 50, 522, x + 66, 492)
        x += 66
    p.drawPath(let)
    # 芝士片（垂角）
    ch = _path()
    ch.moveTo(170, 528)
    ch.lineTo(550, 528)
    for x in (550, 465, 380, 295, 210):
        ch.lineTo(x - 22, 568)
        ch.lineTo(x - 45, 528)
    p.drawPath(ch)
    # 肉饼
    p.drawRoundedRect(QRectF(170, 580, 380, 52), 24, 24)
    # 底面包
    p.drawRoundedRect(QRectF(160, 648, 400, 85), 30, 30)


def _pencil(p: QPainter):
    # 橡皮头
    p.drawRoundedRect(QRectF(300, 195, 120, 56), 20, 20)
    # 金属箍（三条横线 + 边框段）
    for y in (251, 275, 299):
        p.drawLine(QPointF(300, y), QPointF(420, y))
    p.drawLine(QPointF(300, 195), QPointF(300, 299))
    p.drawLine(QPointF(420, 195), QPointF(420, 299))
    # 笔杆
    p.drawRect(QRectF(300, 299, 120, 401))
    # 六棱中线
    p.drawLine(QPointF(360, 299), QPointF(360, 700))
    # 笔尖（三角）
    tip = _path()
    tip.moveTo(300, 700)
    tip.lineTo(420, 700)
    tip.lineTo(360, 832)
    tip.closeSubpath()
    p.drawPath(tip)
    # 笔芯（尖端小三角，填色）
    lead = _path()
    lead.moveTo(346, 798)
    lead.lineTo(374, 798)
    lead.lineTo(360, 832)
    lead.closeSubpath()
    p.save(); p.setBrush(INK)
    p.drawPath(lead)
    p.restore()


def _schoolbag(p: QPainter):
    # 包身
    p.drawRoundedRect(QRectF(190, 330, 340, 450), 55, 55)
    # 顶盖弧
    p.drawArc(QRectF(190, 330, 340, 150), 0 * 16, 180 * 16)
    # 提手
    h = _path()
    h.moveTo(308, 330)
    h.quadTo(360, 268, 412, 330)
    p.drawPath(h)
    # 背带（两侧外弧）
    s1 = _path()
    s1.moveTo(206, 400)
    s1.quadTo(148, 520, 206, 640)
    p.drawPath(s1)
    s2 = _path()
    s2.moveTo(514, 400)
    s2.quadTo(572, 520, 514, 640)
    p.drawPath(s2)
    # 拉链线 + 拉链头
    p.drawLine(QPointF(222, 482), QPointF(498, 482))
    p.drawEllipse(QPointF(470, 498), 10, 14)
    # 前袋 + 袋盖 + 扣
    p.drawRoundedRect(QRectF(245, 560, 230, 172), 30, 30)
    p.drawArc(QRectF(245, 560, 230, 92), 0 * 16, 180 * 16)
    p.drawEllipse(QPointF(360, 626), 14, 14)
    # 侧兜
    p.drawArc(QRectF(170, 600, 44, 120), 90 * 16, 120 * 16)
    p.drawArc(QRectF(506, 600, 44, 120), 330 * 16, 120 * 16)


# ---------------- v1.58 新增模板（节日） ----------------
def _mooncake(p: QPainter):
    import math
    cx, cy = 360, 490
    # 花边（12 段外凸弧组成的圆）
    edge = _path()
    pts = []
    for i in range(12):
        a = math.pi * 2 / 12 * i - math.pi / 2
        pts.append(QPointF(cx + math.cos(a) * 150, cy + math.sin(a) * 150))
    edge.moveTo(pts[0])
    for i in range(12):
        cur = pts[i % 12]
        nxt = pts[(i + 1) % 12]
        mx = (cur.x() + nxt.x()) / 2 - cx
        my = (cur.y() + nxt.y()) / 2 - cy
        ml = math.hypot(mx, my)
        edge.quadTo(cx + mx / ml * 200, cy + my / ml * 200, nxt.x(), nxt.y())
    edge.closeSubpath()
    p.drawPath(edge)
    # 内圈
    p.drawEllipse(QPointF(cx, cy), 110, 110)
    # 中心四瓣花（旋转弧）+ 圆心
    for a in range(0, 360, 90):
        p.save()
        p.translate(cx, cy)
        p.rotate(a)
        p.drawArc(QRectF(-32, -88, 64, 64), 20 * 16, 140 * 16)
        p.restore()
    p.drawEllipse(QPointF(cx, cy), 18, 18)
    # 四角点缀
    for dx, dy in ((-64, -64), (64, -64), (-64, 64), (64, 64)):
        p.drawEllipse(QPointF(cx + dx, cy + dy), 9, 9)


def _bell(p: QPainter):
    # 钟体
    body = _path()
    body.moveTo(255, 610)
    body.quadTo(258, 420, 300, 350)
    body.quadTo(330, 300, 360, 300)
    body.quadTo(390, 300, 420, 350)
    body.quadTo(462, 420, 465, 610)
    p.drawPath(body)
    # 钟口外翻
    lip = _path()
    lip.moveTo(255, 610)
    lip.quadTo(230, 618, 232, 648)
    lip.lineTo(488, 648)
    lip.quadTo(490, 618, 465, 610)
    p.drawPath(lip)
    # 钟摆
    p.drawLine(QPointF(360, 648), QPointF(360, 674))
    p.drawEllipse(QPointF(360, 694), 20, 20)
    # 挂环
    p.drawEllipse(QPointF(360, 280), 18, 18)
    # 顶部冬青叶 + 浆果
    leaf1 = _path()
    leaf1.moveTo(352, 258)
    leaf1.quadTo(296, 214, 258, 258)
    leaf1.quadTo(306, 292, 352, 258)
    p.drawPath(leaf1)
    leaf2 = _path()
    leaf2.moveTo(368, 258)
    leaf2.quadTo(424, 214, 462, 258)
    leaf2.quadTo(414, 292, 368, 258)
    p.drawPath(leaf2)
    for dx, dy in ((-18, -14), (4, -24), (26, -8)):
        p.drawEllipse(QPointF(360 + dx, 244 + dy), 11, 11)
    # 钟身装饰线
    p.drawArc(QRectF(288, 470, 144, 60), 180 * 16, 180 * 16)
    p.drawArc(QRectF(300, 520, 120, 50), 180 * 16, 180 * 16)


def _tanghulu(p: QPainter):
    # 竹签
    p.drawLine(QPointF(360, 238), QPointF(360, 880))
    # 四颗山楂 + 高光
    for cy in (300, 430, 560, 690):
        p.drawEllipse(QPointF(360, cy), 66, 60)
        p.drawArc(QRectF(318, cy - 44, 46, 40), 45 * 16, 110 * 16)
    # 顶部两片叶
    leaf1 = _path()
    leaf1.moveTo(360, 240)
    leaf1.quadTo(308, 196, 322, 152)
    leaf1.quadTo(372, 178, 360, 240)
    p.drawPath(leaf1)
    leaf2 = _path()
    leaf2.moveTo(360, 240)
    leaf2.quadTo(412, 196, 398, 152)
    leaf2.quadTo(350, 178, 360, 240)
    p.drawPath(leaf2)


# ---------------- v1.58 新增模板（四季） ----------------
def _cherry(p: QPainter):
    import math
    # 花枝（两条曲线）
    br = _path()
    br.moveTo(120, 860)
    br.quadTo(262, 780, 352, 620)
    br.quadTo(420, 495, 430, 382)
    p.drawPath(br)
    br2 = _path()
    br2.moveTo(162, 900)
    br2.quadTo(300, 830, 400, 660)
    br2.quadTo(468, 548, 478, 432)
    p.drawPath(br2)
    # 小枝
    tw = _path()
    tw.moveTo(430, 382)
    tw.quadTo(488, 330, 552, 318)
    p.drawPath(tw)
    # 大花（五瓣 + 花蕊）
    cx, cy = 432, 296
    for i in range(5):
        p.save()
        p.translate(cx, cy)
        p.rotate(i * 72)
        p.drawEllipse(QPointF(0, -58), 34, 46)
        p.restore()
    p.drawEllipse(QPointF(cx, cy), 16, 16)
    for i in range(5):
        a = math.pi * 2 / 5 * i
        p.drawEllipse(QPointF(cx + math.cos(a) * 30, cy + math.sin(a) * 30), 5, 5)
    # 小花（五瓣，缩放版）
    cx2, cy2, k = 480, 428, 0.62
    for i in range(5):
        p.save()
        p.translate(cx2, cy2)
        p.rotate(i * 72 + 36)
        p.drawEllipse(QPointF(0, -58 * k), 34 * k, 46 * k)
        p.restore()
    p.drawEllipse(QPointF(cx2, cy2), 11, 11)
    # 花苞
    p.drawEllipse(QPointF(566, 296), 22, 24)
    sep = _path()
    sep.moveTo(552, 312)
    sep.quadTo(566, 330, 580, 312)
    p.drawPath(sep)
    # 飘落花瓣（三片）
    for dx, dy, ang in ((196, 520, 30), (258, 600, 75), (152, 660, 55)):
        p.save()
        p.translate(dx, dy)
        p.rotate(ang)
        p.drawEllipse(QPointF(0, 0), 17, 24)
        p.restore()


def _sled(p: QPainter):
    # 两条滑板（前端上翘）
    for dy in (0, 34):
        r = _path()
        r.moveTo(120, 766 + dy)
        r.lineTo(524, 766 + dy)
        r.quadTo(584, 766 + dy, 602, 700 + dy)
        p.drawPath(r)
    # 竖支撑（连滑板与座板）
    for x in (226, 428):
        p.drawLine(QPointF(x, 690), QPointF(x, 766))
        p.drawLine(QPointF(x + 26, 690), QPointF(x + 26, 766))
    # 座板（三条横板）
    for y in (606, 648, 690):
        p.drawLine(QPointF(178, y), QPointF(492, y))
    # 板端封线
    p.drawLine(QPointF(178, 606), QPointF(178, 690))
    p.drawLine(QPointF(492, 606), QPointF(492, 690))
    # 前端拉绳（卷环）
    rope = _path()
    rope.moveTo(602, 706)
    rope.quadTo(656, 668, 646, 612)
    p.drawPath(rope)
    p.drawEllipse(QPointF(638, 590), 22, 18)
    # 雪点
    for dx, dy, r in ((150, 520, 9), (260, 480, 7), (420, 510, 8), (330, 560, 6)):
        p.drawEllipse(QPointF(dx, dy), r, r)


_DRAWERS = {
    "小猫": _cat, "金鱼": _fish, "蝴蝶": _butterfly,
    "小兔": _bunny, "小鸡": _chick, "小狗": _dog, "熊猫": _panda, "螃蟹": _crab,
    "小熊": _bear, "小猪": _pig, "青蛙": _frog, "企鹅": _penguin,
    "蜗牛": _snail, "狮子": _lion, "猫头鹰": _owl,
    "小汽车": _car, "火箭": _rocket, "小船": _boat, "飞机": _plane,
    "火车": _train, "公交车": _bus, "自行车": _bicycle, "直升机": _heli,
    "大树": _tree, "太阳": _sun, "花朵": _flower, "蘑菇": _mushroom, "彩虹": _rainbow,
    "云朵": _cloud, "山峰": _mountain, "郁金香": _tulip, "松树": _pine,
    "房子": _house, "蛋糕": _cake, "爱心": _heart, "星星": _star,
    "冰淇淋": _icecream, "雨伞": _umbrella,
    "机器人": _robot, "闹钟": _alarm, "气球": _balloons, "茶杯": _cup, "书本": _book,
    "圣诞树": _tree_christmas, "灯笼": _lantern,
    "圣诞袜": _stocking, "烟花": _fireworks, "月亮": _moon,
    "风筝": _kite, "西瓜": _watermelon, "南瓜": _pumpkin, "雪人": _snowman,
    "冰棍": _popsicle, "枫叶": _maple, "手套": _mitten,
    "海龟": _turtle, "小鹿": _deer, "大象": _elephant, "章鱼": _octopus,
    "蜜蜂": _bee, "刺猬": _hedgehog, "小鼠": _mouse,
    "热气球": _airballoon, "潜水艇": _submarine, "摩托车": _motorcycle, "货车": _truck,
    "椰子树": _palm, "荷花": _lotus, "竹子": _bamboo, "仙人掌": _cactus,
    "电视": _tv, "台灯": _lamp, "荷包蛋": _friedegg, "帽子": _cap,
    "红包": _redenv, "汤圆": _tangyuan, "粽子": _zongzi,
    "燕子": _swallow, "汽水": _soda, "麦穗": _wheat,
    "海豚": _dolphin, "骆驼": _camel, "猴子": _monkey, "狐狸": _fox,
    "绵羊": _sheep, "海星": _starfish, "蜘蛛": _spider,
    "出租车": _taxi, "轮船": _steamship, "拖拉机": _tractor,
    "柳树": _willow, "稻草人": _scarecrow, "雪山": _snowmountain,
    "冰箱": _fridge, "洗衣机": _washer, "沙发": _sofa,
    "礼物盒": _giftbox, "嫩芽": _sprout, "银杏叶": _ginkgo, "雪花": _snowflake,
    "恐龙": _dino, "小马": _horse, "松鼠": _squirrel, "鲸鱼": _whale,
    "瓢虫": _ladybug, "河马": _hippo,
    "挖掘机": _excavator, "消防车": _firetruck, "帆船": _sailboat,
    "向日葵": _sunflower, "海浪": _waves,
    "甜甜圈": _donut, "汉堡": _burger, "铅笔": _pencil, "书包": _schoolbag,
    "月饼": _mooncake, "铃铛": _bell, "糖葫芦": _tanghulu,
    "樱花": _cherry, "雪橇": _sled,
}


def line_layer(name: str, out_w: int = CANVAS_W) -> QImage:
    """生成带透明背景的线稿层（深灰线条，白底透明），供画布叠加。
    模板绘制坐标为 720x1000 逻辑空间，按输出宽度等比放大；
    传小宽度（如 270）可快速渲染缩略图（像素数约为全尺寸的 1/16）。"""
    out_h = round(out_w * CANVAS_H / CANVAS_W)
    scale = out_w / LOGIC_W
    img = QImage(out_w, out_h, QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    p.scale(scale, scale)
    pen = QPen(INK, max(1.2, PEN_W / scale))
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    try:
        _DRAWERS[name](p)
    finally:
        p.end()
    return img


def paper_white() -> QColor:
    return QColor("#FFFFFF")


def has_template(name: str) -> bool:
    return name in _DRAWERS
