# -*- coding: utf-8 -*-
"""生成公众号推文：涂鸦涂色本系列（1.44→1.51）"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.core.publish import html_to_wechat, html_to_plain, THEMES

ARTICLE = """
<h2>给孩子的涂鸦涂色本，终于做进电脑里了</h2>
<p>家有娃的家长都懂：涂色书一买一大摞，画完就扔；想再打印一张同款图，翻箱倒柜找不到原图。</p>
<p>文档百宝箱最近连续六个版本（v1.44 → v1.51），把<strong>「涂鸦涂色本」</strong>做成了一个完整的小产品，就藏在「学习创作」分类里。</p>
<blockquote>不需要联网、不需要注册，打开软件就能用；所有涂鸦保存在自己电脑里。</blockquote>
<h3>一、80 张线稿模板，六大分类</h3>
<p>动物 22 张（小猫、熊猫、小兔、狮子、企鹅、恐龙级别的可爱担当都在）、交通 12 张、自然 13 张、生活 15 张、节日 8 张、四季 10 张。</p>
<p>还有<strong>模板搜索框</strong>，80 张线稿按名称秒查；想画自己的图？点「导入图片转线稿」，照片、卡通图自动变成可涂色线稿。</p>
<h3>二、怎么涂都不会出线框</h3>
<p>这是这次更新的招牌功能：<strong>线内涂色</strong>。</p>
<p>起笔的瞬间，软件自动识别线稿划分的封闭区域，之后画笔、橡皮、贴纸、喷枪、形状的笔迹严格裁剪在这个区域里——孩子怎么"挥毫泼墨"，轮廓线都不会被涂坏。</p>
<h3>三、四种笔头 + 油漆桶 + 贴纸印章</h3>
<ul>
<li>🖍 画笔：实心圆头</li>
<li>🖍 蜡笔：颗粒质感，像真的蜡笔</li>
<li>💧 水彩：半透明晕染</li>
<li>🖊 马克笔：宽扁高亮</li>
</ul>
<p>大块区域用🪣油漆桶点一下填满，🎨喷枪喷彩色斑点，⭐贴纸印章盖出星星爱心。28 色调色盘 + 最近使用色，Ctrl+Z 撤销随时后悔。</p>
<h3>四、家长最关心的打印，做了拼版</h3>
<p>涂色页支持<strong>拼版打印</strong>：一张 A4 排 1 / 2 / 4 份空白线稿，给全班小朋友发涂色页也不心疼纸。</p>
<p>孩子涂好的作品同样一键打印，或者导出 PNG 发朋友圈。</p>
<h3>五、作品夹：涂完的不是死图片</h3>
<p>点「保存到作品夹」，作品连同线稿层一起保存——<strong>随时载回画布继续涂</strong>。</p>
<p>还可以把整个作品夹打包成 zip 发给老师；老师导入后能继续在原稿上涂。填色、贴纸、保存都有轻量音效反馈（可关闭）。</p>
<h3>三步上手</h3>
<p>① 打开文档百宝箱 → 学习创作 → 涂鸦涂色本；② 右侧选一张线稿（或导入图片）；③ 选颜色开涂，涂完打印。</p>
<h3>更新明细（v1.44 → v1.51）</h3>
<p>v1.44 涂鸦涂色本上线 · v1.45 线内涂色引擎+导入转线稿 · v1.46 四种笔头+作品夹+音效 · v1.47 拼版打印+缩放+快捷键 · v1.49 线稿库 55 张 · v1.50 模板搜索+布局修复 · v1.51 线稿库 80 张。</p>
<blockquote>已有文档百宝箱的朋友：打开软件 → 关于 → 检查更新。还没安装的：本文文末获取安装包，免费、离线、无广告。</blockquote>
<p>孩子涂完的第一张画，记得帮忙贴到冰箱上。🎨</p>
"""

wechat = html_to_wechat(ARTICLE, "清新绿")
out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "公众号推文")
os.makedirs(out_dir, exist_ok=True)
html_path = os.path.join(out_dir, "涂鸦涂色本_公众号推文_清新绿.html")
with open(html_path, "w", encoding="utf-8") as f:
    f.write('<!DOCTYPE html><html><head><meta charset="utf-8">'
            '<title>涂鸦涂色本 · 公众号推文</title>'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<style>body{max-width:677px;margin:24px auto;padding:0 16px;'
            'background:#F2F4F8;font-family:Microsoft YaHei;}'
            '.tip{background:#FFF8E6;border:1px solid #F5D90A55;border-radius:8px;'
            'padding:10px 14px;font-size:13px;color:#8a6d3b;}</style></head><body>'
            '<div class="tip">✂️ 全选本文内容（Ctrl+A → Ctrl+C），直接粘贴到公众号编辑器即可保留排版。'
            '如需其他风格，可再生成：商务蓝 / 暖橙杂志 / 粉紫少女 / 古风棕 / 极简黑白。</div>'
            + wechat + "</body></html>")
plain = html_to_plain(ARTICLE)
with open(os.path.join(out_dir, "涂鸦涂色本_推文纯文本.txt"), "w", encoding="utf-8") as f:
    f.write(plain)
# 其他主题也一并生成，方便换风格
for theme in ("商务蓝", "暖橙杂志"):
    themed = html_to_wechat(ARTICLE, theme)
    p2 = os.path.join(out_dir, f"涂鸦涂色本_公众号推文_{theme}.html")
    with open(p2, "w", encoding="utf-8") as f:
        f.write('<!DOCTYPE html><html><head><meta charset="utf-8">'
                '<title>涂鸦涂色本 · 公众号推文</title>'
                '<meta name="viewport" content="width=device-width, initial-scale=1">'
                '<style>body{max-width:677px;margin:24px auto;padding:0 16px;'
                'background:#F2F4F8;font-family:Microsoft YaHei;}</style>'
                '</head><body>' + themed + "</body></html>")
print("推文生成完成:", out_dir)
print("内联样式检查:", "<section" in wechat, "| 长度:", len(wechat))
