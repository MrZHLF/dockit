# -*- coding: utf-8 -*-
"""程序员工具核心库：代码格式化 / 命名风格转换 / 盘古空格 / 简繁转换 / 常用正则"""
import re


class FormatError(Exception):
    """格式化失败（含友好信息）"""


# ================================================================ 代码格式化

def format_sql(text: str, indent: int = 2) -> str:
    try:
        import sqlparse
    except ImportError:
        raise FormatError("缺少 SQL 组件")
    if not text.strip():
        raise FormatError("请先输入 SQL")
    out = sqlparse.format(text, reindent=True, keyword_case="upper",
                          strip_whitespace=True, indent_width=indent)
    if not out.strip():
        raise FormatError("SQL 解析结果为空，请检查语法")
    return out


def compress_sql(text: str) -> str:
    try:
        import sqlparse
    except ImportError:
        raise FormatError("缺少 SQL 组件")
    return sqlparse.format(text, strip_comments=True, reindent=False,
                           keyword_case="upper", compress=True)


def format_xml(text: str, indent: int = 2) -> str:
    import xml.dom.minidom as minidom
    if not text.strip():
        raise FormatError("请先输入 XML")
    try:
        dom = minidom.parseString(text)
    except Exception as e:
        raise FormatError(f"XML 语法错误：{e}")
    out = dom.toprettyxml(indent=" " * indent, encoding=None)
    # 去掉 minidom 产生的空行
    return "\n".join(line for line in out.splitlines() if line.strip())


def format_html(text: str, indent: int = 2) -> str:
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        raise FormatError("缺少 HTML 组件")
    if not text.strip():
        raise FormatError("请先输入 HTML")
    try:
        soup = BeautifulSoup(text, "html.parser")
        return soup.prettify(formatter="html5")
    except Exception as e:
        raise FormatError(f"HTML 解析失败：{e}")


def format_js(text: str, indent: int = 2) -> str:
    try:
        import jsbeautifier
    except ImportError:
        raise FormatError("缺少 JS 组件")
    if not text.strip():
        raise FormatError("请先输入 JavaScript")
    opts = jsbeautifier.default_options()
    opts.indent_size = indent
    try:
        out = jsbeautifier.beautify(text, opts)
    except Exception as e:
        raise FormatError(f"JS 解析失败：{e}")
    if not out.strip():
        raise FormatError("JS 解析结果为空，请检查语法")
    return out


def format_css(text: str, indent: int = 2) -> str:
    try:
        import cssbeautifier
    except ImportError:
        raise FormatError("缺少 CSS 组件")
    if not text.strip():
        raise FormatError("请先输入 CSS")
    opts = cssbeautifier.default_options()
    opts.indent_size = indent
    return cssbeautifier.beautify(text, opts)


# ================================================================ 命名风格转换

def _split_words(s: str) -> list[str]:
    """把任意命名/短语拆成小写单词序列"""
    s = s.strip()
    if not s:
        return []
    # 驼峰拆分
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    s = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1 \2", s)
    parts = re.split(r"[^A-Za-z0-9]+", s.replace("，", " "))
    return [p.lower() for p in parts if p]


def name_styles(s: str) -> list[tuple[str, str]]:
    words = _split_words(s)
    if not words:
        return []
    camel = words[0] + "".join(w.capitalize() for w in words[1:])
    pascal = "".join(w.capitalize() for w in words)
    snake = "_".join(words)
    const = "_".join(w.upper() for w in words)
    kebab = "-".join(words)
    return [
        ("小驼峰 camelCase", camel),
        ("大驼峰 PascalCase", pascal),
        ("蛇形 snake_case", snake),
        ("常量 CONSTANT_CASE", const),
        ("短横线 kebab-case", kebab),
        ("全大写 UPPER", " ".join(w.upper() for w in words)),
        ("全小写 lower", " ".join(words)),
        ("首字母大写 Title", " ".join(w.capitalize() for w in words)),
    ]


# ================================================================ 盘古之白（中英文之间加空格）

def pangu_spacing(s: str) -> str:
    """在中文与英文/数字之间插入空格"""
    s = re.sub(r"([\u4e00-\u9fa5\u3001\u3002\uff0c\uff1a\uff1b\uff01\uff1f])([A-Za-z0-9])", r"\1 \2", s)
    s = re.sub(r"([A-Za-z0-9])([\u4e00-\u9fa5\u3001\u3002\uff0c\uff1a\uff1b\uff01\uff1f])", r"\1 \2", s)
    s = re.sub(r"([\u4e00-\u9fa5])([（【\[])", r"\1 \2", s)
    s = re.sub(r"([）】\]])([\u4e00-\u9fa5])", r"\1 \2", s)
    # 数字与单位常见组合不加空格修正：如 3 GB 保持
    s = re.sub(r" +", " ", s)
    return s


# ================================================================ 简繁转换

def zh_convert(s: str, to_traditional: bool) -> str:
    try:
        from zhconv import convert as _convert
    except ImportError:
        raise FormatError("缺少中文转换组件")
    if not s.strip():
        raise FormatError("请输入需要转换的文本")
    return _convert(s, "zh-hant" if to_traditional else "zh-hans")


# ================================================================ 常用正则速查

COMMON_PATTERNS: list[tuple[str, str, str]] = [
    ("手机号（大陆）", r"^1[3-9]\d{9}$", "13812345678"),
    ("邮箱", r"^[\w.%+-]+@[\w.-]+\.[A-Za-z]{2,}$", "user@example.com"),
    ("身份证号（18 位）", r"^\d{6}(18|19|20)\d{2}(0[1-9]|1[0-2])(0[1-9]|[12]\d|3[01])\d{3}[\dXx]$",
     "110101199003077758"),
    ("URL 网址", r"^https?://[^\s]+$", "https://example.com/path?q=1"),
    ("IPv4 地址", r"^((25[0-5]|2[0-4]\d|[01]?\d?\d)\.){3}(25[0-5]|2[0-4]\d|[01]?\d?\d)$",
     "192.168.1.1"),
    ("日期（yyyy-MM-dd）", r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$", "2026-11-01"),
    ("时间（HH:mm:ss）", r"^([01]\d|2[0-3]):[0-5]\d:[0-5]\d$", "18:30:00"),
    ("车牌号（含新能源）", r"^[京津沪渝冀豫云辽黑湘皖鲁新苏浙赣鄂桂甘晋蒙陕吉闽贵粤青藏川宁琼使领]"
     r"[A-HJ-NP-Z][A-HJ-NP-Z0-9]{4,5}[A-HJ-NP-Z0-9挂学警港澳]$", "京A12345"),
    ("邮政编码", r"^[1-9]\d{5}(?!\d)$", "100000"),
    ("统一社会信用代码", r"^[0-9A-HJ-NPQRTUWXY]{2}\d{6}[0-9A-HJ-NPQRTUWXY]{10}$",
     "91350100M000100Y43"),
    ("QQ 号", r"^[1-9][0-9]{4,10}$", "12345678"),
    ("微信号", r"^[a-zA-Z][a-zA-Z0-9_-]{5,19}$", "wechat_id_01"),
    ("十六进制颜色", r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$", "#2563EB"),
    ("正整数", r"^[1-9]\d*$", "128"),
    ("金额（两位小数）", r"^(0|[1-9]\d*)\.\d{2}$", "128.00"),
    ("境内电话（手机+座机）", r"^(1[3-9]\d{9}|0\d{2,3}-?[1-9]\d{6,7})$", "010-12345678"),
]
