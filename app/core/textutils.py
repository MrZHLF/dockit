# -*- coding: utf-8 -*-
"""日期时间与文本处理纯函数库（不依赖 Qt，方便单测与复用）"""
import base64
import calendar
import datetime as dt
import hashlib
import re
import secrets
import string
import urllib.parse
import uuid as uuidlib


# ================================================================ 时间戳

def ts_auto(ts: str) -> tuple[int, str]:
    """自动识别秒/毫秒时间戳。返回 (int, 's'|'ms')"""
    s = ts.strip().replace(" ", "")
    if not s or not re.fullmatch(r"-?\d+", s):
        raise ValueError("请输入纯数字时间戳")
    v = int(s)
    if abs(v) >= 1e14:  # 微秒
        return v, "us"
    if abs(v) >= 1e11:  # 毫秒
        return v, "ms"
    return v, "s"


def ts_to_dt(v: int, unit: str) -> dt.datetime:
    if unit == "ms":
        v = v / 1000
    elif unit == "us":
        v = v / 1_000_000
    try:
        return dt.datetime.fromtimestamp(v)
    except (OverflowError, OSError, ValueError):
        raise ValueError("时间戳超出可表示范围（约 1970~2286 年）")


def dt_to_ts(d: dt.datetime, unit: str = "s") -> int:
    v = d.timestamp()
    return int(v if unit == "s" else round(v * 1000))


def relative_desc(d: dt.datetime, now: dt.datetime | None = None) -> str:
    now = now or dt.datetime.now()
    delta = d - now
    secs = delta.total_seconds()
    future = secs > 0
    secs = abs(secs)
    if secs < 60:
        text = "刚刚" if not future else "即将"
        return text if not future else "1 分钟内"
    mins = secs / 60
    if mins < 60:
        text = f"{int(mins)} 分钟"
    elif mins < 60 * 24:
        text = f"{int(mins / 60)} 小时"
    elif mins < 60 * 24 * 365:
        text = f"{int(mins / 60 / 24)} 天"
    else:
        text = f"{mins / 60 / 24 / 365:.1f} 年"
    return f"{text}后" if future else f"{text}前"


WEEK_CN = ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"]


def weekday_cn(d: dt.date) -> str:
    return WEEK_CN[d.weekday()]


# ================================================================ 时区

COMMON_ZONES = [
    ("UTC", "UTC"),
    ("北京 Beijing", "Asia/Shanghai"),
    ("香港 Hong Kong", "Asia/Hong_Kong"),
    ("东京 Tokyo", "Asia/Tokyo"),
    ("首尔 Seoul", "Asia/Seoul"),
    ("新加坡 Singapore", "Asia/Singapore"),
    ("伦敦 London", "Europe/London"),
    ("柏林 Berlin", "Europe/Berlin"),
    ("纽约 New York", "America/New_York"),
    ("洛杉矶 Los Angeles", "America/Los_Angeles"),
    ("悉尼 Sydney", "Australia/Sydney"),
]


def zone_now(zone_name: str) -> dt.datetime:
    import zoneinfo
    return dt.datetime.now(zoneinfo.ZoneInfo(zone_name))


def convert_zone(d: dt.datetime, from_zone: str, to_zone: str) -> dt.datetime:
    import zoneinfo
    if d.tzinfo is None:
        d = d.replace(tzinfo=zoneinfo.ZoneInfo(from_zone))
    return d.astimezone(zoneinfo.ZoneInfo(to_zone))


# ================================================================ 时间格式速查

def time_formats(now: dt.datetime | None = None) -> list[tuple[str, str]]:
    now = now or dt.datetime.now()
    utc = now.astimezone(dt.timezone.utc)
    y, m, d = now.year, now.month, now.day
    year_start = dt.date(y, 1, 1)
    year_end = dt.date(y + 1, 1, 1)
    days_left = (year_end - now.date()).days
    return [
        ("标准日期时间", now.strftime("%Y-%m-%d %H:%M:%S")),
        ("斜杠格式", now.strftime("%Y/%m/%d %H:%M")),
        ("仅日期", now.strftime("%Y-%m-%d")),
        ("仅时间", now.strftime("%H:%M:%S")),
        ("中文格式", f"{y}年{m}月{d}日 {now.strftime('%H:%M')}"),
        ("文件名安全", now.strftime("%Y%m%d_%H%M%S")),
        ("紧凑数字", now.strftime("%Y%m%d%H%M%S")),
        ("ISO 8601（本地）", now.astimezone().isoformat(timespec="seconds")),
        ("ISO 8601（UTC）", utc.strftime("%Y-%m-%dT%H:%M:%SZ")),
        ("Unix 时间戳（秒）", str(int(now.timestamp()))),
        ("Unix 时间戳（毫秒）", str(int(now.timestamp() * 1000))),
        ("HTTP 头格式 (RFC 7231)", utc.strftime("%a, %d %b %Y %H:%M:%S GMT")),
        ("星期 / 周数", f"{weekday_cn(now.date())} · 第 {now.isocalendar()[1]} 周"),
        ("今年第几天 / 剩余", f"第 {now.timetuple().tm_yday} 天 · 距 {y} 年结束还有 {days_left} 天"),
    ]


# ================================================================ 日期计算

def add_months(d: dt.date, months: int) -> dt.date:
    total = d.month - 1 + months
    y = d.year + total // 12
    m = total % 12 + 1
    day = min(d.day, calendar.monthrange(y, m)[1])
    return dt.date(y, m, day)


def add_period(d: dt.date, n: int, unit: str) -> dt.date:
    if unit == "天":
        return d + dt.timedelta(days=n)
    if unit == "周":
        return d + dt.timedelta(weeks=n)
    if unit == "月":
        return add_months(d, n)
    if unit == "年":
        try:
            return d.replace(year=d.year + n)
        except ValueError:  # 2/29
            return d.replace(year=d.year + n, day=28)
    raise ValueError(unit)


def date_diff(a: dt.date, b: dt.date) -> dict:
    """a <= b 归一后计算"""
    if a > b:
        a, b = b, a
    days = (b - a).days
    # 整年整月（按日历逐月推进）
    years = 0
    months = 0
    cur = a
    while add_months(cur, 12) <= b:
        cur = add_months(cur, 12)
        years += 1
    while add_months(cur, 1) <= b:
        cur = add_months(cur, 1)
        months += 1
    rest_days = (b - cur).days
    workdays = 0
    if days <= 400000:
        d = a
        while d <= b:
            if d.weekday() < 5:
                workdays += 1
            d += dt.timedelta(days=1)
    return {
        "days": days,
        "weeks": days / 7,
        "ymd": (years, months, rest_days),
        "workdays": workdays,
        "hours": days * 24,
    }


def is_leap(y: int) -> bool:
    return calendar.isleap(y)


# ================================================================ 文本编解码

def b64_encode(s: str) -> str:
    return base64.b64encode(s.encode("utf-8")).decode("ascii")


def b64_decode(s: str) -> str:
    return base64.b64decode(s.strip().encode("ascii")).decode("utf-8")


def url_encode(s: str) -> str:
    return urllib.parse.quote(s, safe="")


def url_decode(s: str) -> str:
    return urllib.parse.unquote(s)


def unicode_escape(s: str) -> str:
    return s.encode("unicode_escape").decode("ascii")


def unicode_unescape(s: str) -> str:
    return s.encode("ascii", "backslashreplace").decode("unicode_escape")


def text_hashes(s: str) -> list[tuple[str, str]]:
    data = s.encode("utf-8")
    out = []
    for name in ("MD5", "SHA1", "SHA256", "SHA512"):
        h = hashlib.new(name.lower())
        h.update(data)
        out.append((name, h.hexdigest()))
    return out


def file_hashes(path: str) -> list[tuple[str, str]]:
    out = []
    for name in ("MD5", "SHA1", "SHA256"):
        h = hashlib.new(name.lower())
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        out.append((name, h.hexdigest()))
    return out


FULL2HALF = {0x3000: 0x20}
FULL2HALF.update({c: c - 0xFEE0 for c in range(0xFF01, 0xFF5F)})


def clean_text(s: str, opts: dict) -> str:
    if opts.get("full_half"):
        s = s.translate(FULL2HALF)
    if opts.get("collapse_space"):
        s = re.sub(r"[ \t]+", " ", s)
    if opts.get("trim"):
        s = "\n".join(line.strip() for line in s.splitlines())
    if opts.get("crlf"):
        s = s.replace("\r\n", "\n")
    lines = s.splitlines()
    if opts.get("dedupe"):
        seen = set()
        out = []
        for line in lines:
            key = line.strip()
            if key not in seen:
                seen.add(key)
                out.append(line)
        lines = out
    if opts.get("sort_lines"):
        lines = sorted(lines)
    if opts.get("number_lines"):
        lines = [f"{i + 1}. {line}" for i, line in enumerate(lines)]
    s = "\n".join(lines)
    if opts.get("no_empty"):
        s = "\n".join(line for line in s.splitlines() if line.strip())
    return s


def text_stats(s: str) -> dict:
    han = len(re.findall(r"[\u4e00-\u9fff]", s))
    words = len(re.findall(r"[A-Za-z0-9_]+", s))
    return {
        "总字符": len(s),
        "汉字": han,
        "英文单词/数字组": words,
        "行数": len(s.splitlines()) or (1 if s else 0),
        "UTF-8 字节": len(s.encode("utf-8")),
    }


# ================================================================ 密码 / UUID / 进制

AMBIGUOUS = "Il1O0o"


def gen_password(length: int, upper=True, lower=True, digits=True, symbols=True,
                 no_ambiguous=False) -> str:
    pools = []
    if upper:
        pools.append(string.ascii_uppercase)
    if lower:
        pools.append(string.ascii_lowercase)
    if digits:
        pools.append(string.digits)
    if symbols:
        pools.append("!@#$%^&*()-_=+[]{};:,.<>?/")
    pools = [p if not no_ambiguous else "".join(c for c in p if c not in AMBIGUOUS)
             for p in pools]
    pools = [p for p in pools if p]
    if not pools:
        raise ValueError("请至少选择一种字符类型")
    all_chars = "".join(pools)
    while True:
        # 保证每类至少一个
        pwd = [secrets.choice(p) for p in pools]
        pwd += [secrets.choice(all_chars) for _ in range(length - len(pwd))]
        secrets.SystemRandom().shuffle(pwd)
        pwd = "".join(pwd[:length])
        if not no_ambiguous or not any(c in AMBIGUOUS for c in pwd):
            return pwd


def password_strength(pwd: str, pool_size: int) -> tuple[int, str]:
    """返回 (熵 bits, 等级)"""
    import math
    bits = len(pwd) * math.log2(max(pool_size, 2))
    if bits < 45:
        return bits, "弱"
    if bits < 65:
        return bits, "中"
    if bits < 90:
        return bits, "强"
    return bits, "极强"


def gen_uuids(count: int, upper=False, no_dash=False, braces=False) -> list[str]:
    out = []
    for _ in range(max(1, min(count, 200))):
        s = str(uuidlib.uuid4())
        if no_dash:
            s = s.replace("-", "")
        if upper:
            s = s.upper()
        if braces:
            s = "{" + s + "}"
        out.append(s)
    return out


def convert_base(text: str, base: int) -> int:
    text = text.strip().replace("_", "")
    if base == 0:  # 自动识别
        t = text.lower()
        if t.startswith(("0x", "0X")):
            return int(text, 16)
        if t.startswith(("0b", "0B")):
            return int(text, 2)
        if t.startswith(("0o", "0O")):
            return int(text, 8)
        return int(text, 10)
    return int(text, base)


def int_to_bases(v: int) -> list[tuple[str, str]]:
    sign = "-" if v < 0 else ""
    a = abs(v)
    return [
        ("二进制", f"{sign}0b{a:b}"),
        ("八进制", f"{sign}0o{a:o}"),
        ("十进制", str(v)),
        ("十六进制", f"{sign}0x{a:X}"),
    ]
