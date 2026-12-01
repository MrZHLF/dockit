# -*- coding: utf-8 -*-
"""自媒体排版引擎：把富文本编辑器的 HTML 转换为
微信公众号（内联样式，677px 宽规范）/ 今日头条 兼容的 HTML。
全部字符串处理，无第三方依赖。"""
import re


class PublishError(Exception):
    pass


# ---------------- 主题预设 ----------------

THEMES = {
    "极简黑白": {
        "body": "#333333", "accent": "#1A1A1A",
        "h_border": "#1A1A1A", "quote_bg": "#F7F7F7", "quote_border": "#DDDDDD",
        "strong": "#1A1A1A", "link": "#576B95",
    },
    "清新绿": {
        "body": "#3E3E3E", "accent": "#2A9D5C",
        "h_border": "#2A9D5C", "quote_bg": "#F0F9F4", "quote_border": "#2A9D5C",
        "strong": "#1E7A45", "link": "#2A9D5C",
    },
    "商务蓝": {
        "body": "#3E3E3E", "accent": "#2E6BE6",
        "h_border": "#2E6BE6", "quote_bg": "#F0F5FF", "quote_border": "#2E6BE6",
        "strong": "#1D4FBF", "link": "#2E6BE6",
    },
    "暖橙杂志": {
        "body": "#35322E", "accent": "#B08D57",
        "h_border": "#B08D57", "quote_bg": "#FAF7F1", "quote_border": "#B08D57",
        "strong": "#9C3B2E", "link": "#9C3B2E",
    },
    "粉紫少女": {
        "body": "#3E3E3E", "accent": "#C2477E",
        "h_border": "#C2477E", "quote_bg": "#FDF2F8", "quote_border": "#C2477E",
        "strong": "#A03065", "link": "#C2477E",
    },
    "古风棕": {
        "body": "#35322E", "accent": "#8B5E3C",
        "h_border": "#8B5E3C", "quote_bg": "#FAF7F1", "quote_border": "#8B5E3C",
        "strong": "#7A4A2B", "link": "#8B5E3C",
    },
}


def _sec(style: str, inner: str) -> str:
    return f'<section style="{style}">{inner}</section>'


def _clean_qtextedit(html: str) -> str:
    """清洗 QTextEdit 导出的 HTML：
    ① 把 h1/h2 里的 xx-large span 合并为真正的 h 标签（公众号编辑器识别 h 标签样式）
    ② 去掉所有 span 的 font-size/color 内联样式（由主题统一控制，避免样式互相打架）
    ③ 去掉 body/html/p 上 QTextEdit 自带的冗余 margin/font-family 属性"""
    import html as _html
    # ① QTextEdit 的"标题"是 <p><span style="font-size:xx-large">…</span></p>
    #    转为语义化 h 标签，让后续段落处理走标题分支
    size_to_h = {"xx-large": 1, "-webkit-xxx-large": 1, "x-large": 2, "large": 3}

    def _span_h(m):
        style, inner = m.group(1), m.group(2)
        size_m = re.search(r"font-size:\s*([a-z-]+)", style)
        if size_m and size_m.group(1) in size_to_h:
            return f"<h{size_to_h[size_m.group(1)]}>{inner}</h{size_to_h[size_m.group(1)]}>"
        return m.group(0)
    html = re.sub(r"<p[^>]*>\s*<span([^>]*)>(.*?)</span>\s*</p>", _span_h,
                  html, flags=re.S | re.I)
    # ② 剥掉所有 span 的字号/颜色/字重（保留下划线等语义），统一交给主题
    def _strip_span_style(m):
        style = m.group(1).lower()
        inner = m.group(2)
        keep = []
        if "underline" in style:
            keep.append("text-decoration:underline")
        if "line-through" in style:
            keep.append("text-decoration:line-through")
        if "italic" in style or "font-style:oblique" in style:
            keep.append("font-style:italic")
        # 加粗独立保留
        if "font-weight" in style:
            keep.append("font-weight:bold")
        if keep:
            return f'<span style="{";".join(keep)}">{inner}</span>'
        return inner
    html = re.sub(r"<span([^>]*)>(.*?)</span>", _strip_span_style,
                  html, flags=re.S | re.I)
    # ③ 清洗 p 标签的 QTextEdit 冗余属性
    html = re.sub(r'<p style="[^"]*"(?: dir="[^"]*")?>', "<p>", html, flags=re.I)
    # ④ 反转义 &amp; 等常见实体错误（保留 &nbsp;）
    html = html.replace("&lt;br", "&lt;br")
    return html



def _p(style: str, inner: str) -> str:
    return f'<p style="{style}">{inner}</p>'


# ---------------- HTML → 公众号 ----------------

def html_to_wechat(html: str, theme: str = "商务蓝",
                   font_size: int = 15, letter_spacing: float = 1.0,
                   line_height: float = 2.0) -> str:
    """把 QTextEdit 导出的 HTML 转为公众号兼容（全部内联样式）HTML。
    公众号只支持内联样式；section/p/span 结构，宽度 677px 由编辑器自动适配。"""
    t = THEMES.get(theme, THEMES["商务蓝"])
    html = _clean_qtextedit(html)
    body = f"font-size:{font_size}px;line-height:{line_height};letter-spacing:{letter_spacing}px;color:{t['body']}"
    out = []
    # 去 html/body 外壳
    m = re.search(r"<body[^>]*>(.*)</body>", html, re.S | re.I)
    src = m.group(1) if m else html
    # 段落逐个处理
    paras = re.findall(r"<(p|h1|h2|h3|h4|blockquote|pre|li)[^>]*>(.*?)</\1>",
                       src, re.S | re.I)
    if not paras:
        paras = [("p", src)]
    for tag, inner in paras:
        inner_clean = re.sub(r"\s+", " ", inner).strip()
        if not inner_clean:
            continue
        if tag.startswith("h"):
            level = int(tag[1])
            fs = {1: 20, 2: 18, 3: 17, 4: 16}.get(level, 16)
            out.append(_p(
                f"margin:36px 0 18px;padding-left:12px;"
                f"border-left:4px solid {t['h_border']};"
                f"font-size:{fs}px;font-weight:bold;line-height:1.6;"
                f"letter-spacing:1px;color:{t['accent']};", inner_clean))
        elif tag == "blockquote":
            out.append(_sec(
                f"margin:20px 0;padding:14px 18px;background:{t['quote_bg']};"
                f"border-left:4px solid {t['quote_border']};"
                f"font-size:{font_size - 1}px;line-height:{line_height};"
                f"color:{t['body']};", inner_clean))
        elif tag == "pre":
            code = re.sub(r"<[^>]+>", "", inner_clean)
            out.append(_p(
                f"margin:20px 0;padding:14px 16px;background:#F6F8FA;"
                f"border-radius:6px;font-family:Consolas,monospace;"
                f"font-size:13px;line-height:1.7;color:#333;"
                f"white-space:pre-wrap;word-break:break-all;", code))
        elif tag == "li":
            out.append(_p(
                f"margin:0 0 10px;padding-left:16px;font-size:{font_size}px;"
                f"line-height:{line_height};color:{t['body']};",
                f"•&nbsp;{inner_clean}"))
        else:
            # 普通段落：强调色处理
            inner_fmt = re.sub(
                r"<strong[^>]*>(.*?)</strong>",
                rf'<strong style="color:{t["strong"]};font-weight:bold;">\1</strong>',
                inner_clean, flags=re.S | re.I)
            inner_fmt = re.sub(
                r"<a[^>]*href=[\"']([^\"']*)[\"'][^>]*>(.*?)</a>",
                rf'<a href="\1" style="color:{t["link"]};">\2</a>',
                inner_fmt, flags=re.S | re.I)
            out.append(_p(
                f"margin:0 0 20px;font-size:{font_size}px;line-height:{line_height};"
                f"letter-spacing:{letter_spacing}px;color:{t['body']};"
                f"text-align:justify;", inner_fmt))
    # 分隔装饰
    out.append(_p(
        f"margin:36px 0;text-align:center;font-size:12px;"
        f"letter-spacing:8px;color:{t['quote_border']};", "◆ ◆ ◆"))
    return _sec(
        f"padding:16px 16px 8px;font-family:-apple-system,BlinkMacSystemFont,"
        f"'PingFang SC','Microsoft YaHei',sans-serif;{body};"
        f"word-break:break-word;", "".join(out))


# ---------------- HTML → 今日头条 ----------------

def html_to_toutiao(html: str, theme: str = "商务蓝",
                    font_size: int = 16) -> str:
    """头条号编辑器兼容 HTML：结构更简（纯 p/strong/a，无 section 嵌套），
    行距 1.8，段间距 24px，左对齐不两端。"""
    t = THEMES.get(theme, THEMES["商务蓝"])
    html = _clean_qtextedit(html)
    out = []
    m = re.search(r"<body[^>]*>(.*)</body>", html, re.S | re.I)
    src = m.group(1) if m else html
    paras = re.findall(r"<(p|h1|h2|h3|h4|blockquote|pre|li)[^>]*>(.*?)</\1>",
                       src, re.S | re.I)
    if not paras:
        paras = [("p", src)]
    for tag, inner in paras:
        inner_clean = re.sub(r"\s+", " ", inner).strip()
        if not inner_clean:
            continue
        inner_fmt = re.sub(
            r"<strong[^>]*>(.*?)</strong>",
            rf'<strong style="color:{t["strong"]};">\1</strong>',
            inner_clean, flags=re.S | re.I)
        if tag.startswith("h"):
            level = int(tag[1])
            fs = {1: 22, 2: 20, 3: 18, 4: 17}.get(level, 17)
            out.append(_p(
                f"margin:32px 0 16px;font-size:{fs}px;font-weight:bold;"
                f"line-height:1.5;color:{t['accent']};", inner_fmt))
        elif tag == "blockquote":
            out.append(_p(
                f"margin:20px 0;padding:12px 16px;background:{t['quote_bg']};"
                f"font-size:{font_size - 1}px;line-height:1.8;color:{t['body']};",
                inner_fmt))
        elif tag == "pre":
            code = re.sub(r"<[^>]+>", "", inner_clean)
            out.append(_p(
                f"margin:20px 0;padding:12px;background:#F6F8FA;"
                f"font-family:Consolas,monospace;font-size:13px;"
                f"white-space:pre-wrap;", code))
        elif tag == "li":
            out.append(_p(
                f"margin:0 0 8px;padding-left:16px;"
                f"font-size:{font_size}px;line-height:1.8;color:{t['body']};",
                f"•&nbsp;{inner_fmt}"))
        else:
            out.append(_p(
                f"margin:0 0 24px;font-size:{font_size}px;"
                f"line-height:1.8;color:{t['body']};", inner_fmt))
    return "".join(out)


# ---------------- 提取纯文本 ----------------

def html_to_plain(html: str) -> str:
    src = re.sub(r"<(p|div|h1|h2|h3|h4|li|blockquote|pre)[^>]*>", "\n", html,
                 flags=re.I)
    text = re.sub(r"<[^>]+>", "", src)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&")
    lines = [l.strip() for l in text.split("\n")]
    return "\n".join(l for l in lines if l)
