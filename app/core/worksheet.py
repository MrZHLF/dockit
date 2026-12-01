# -*- coding: utf-8 -*-
"""口算练习卷生成引擎：加减乘除随机出题
- 减法保证不出现负数
- 除法保证整除（除数一位数）
- 支持「简单模式」：加法不进位、减法不退位、乘除限表内
- 乘法：一位数时取乘法口诀表内；两位及以上为「多位 × 一位数」
"""
import random

OPS = ["+", "-", "×", "÷"]


def gen_problems(ops: list[str], digits: int, count: int,
                 no_carry: bool = False, seed: int | None = None) -> list[dict]:
    """生成题目列表。
    ops: 运算类型子集；digits: 操作数位数 1-4；count: 题量
    no_carry: 简单模式（加法不进位、减法不退位、乘除限口诀表内）
    """
    if not ops:
        raise ValueError("请至少选择一种运算类型")
    if digits < 1 or digits > 4:
        raise ValueError("位数须在 1-4 之间")
    rng = random.Random(seed)
    lo = 1 if digits == 1 else 10 ** (digits - 1)
    hi = 10 ** digits - 1
    problems: list[dict] = []
    seen: set = set()
    attempts = 0

    def _add():
        a, b = rng.randint(lo, hi), rng.randint(lo, hi)
        if no_carry and digits >= 2 and (a % 10) + (b % 10) >= 10:
            return None
        return (a, b, "+", a + b)

    def _sub():
        a, b = rng.randint(lo, hi), rng.randint(lo, hi)
        if a < b:
            a, b = b, a
        if no_carry and digits >= 2 and (a % 10) < (b % 10):
            return None
        return (a, b, "-", a - b)

    def _mul():
        if digits == 1 or no_carry:
            a, b = rng.randint(2, 9), rng.randint(2, 9)   # 表内乘法
        else:
            a, b = rng.randint(lo, hi), rng.randint(2, 9)  # 多位 × 一位
        return (a, b, "×", a * b)

    def _div():
        if digits == 1 or no_carry:   # 表内除法
            q, b = rng.randint(2, 9), rng.randint(2, 9)
            return (q * b, b, "÷", q)
        b = rng.randint(2, 9)
        q = rng.randint(max(2, lo // b), hi // b)
        return (q * b, b, "÷", q)

    gens = {"+": _add, "-": _sub, "×": _mul, "÷": _div}
    while len(problems) < count and attempts < count * 60:
        attempts += 1
        op = rng.choice(ops)
        got = gens[op]()
        if got is None:
            continue
        a, b, o, r = got
        key = (a, o, b)
        if key in seen and len(seen) < count * 3:
            continue
        seen.add(key)
        problems.append({"a": a, "b": b, "op": o, "result": r})

    # 去重受限时补足（允许重复）
    guard = 0
    while len(problems) < count and guard < count * 10:
        guard += 1
        op = rng.choice(ops)
        got = gens[op]()
        if got is None:
            continue
        a, b, o, r = got
        problems.append({"a": a, "b": b, "op": o, "result": r})
    return problems


def build_html(problems: list[dict], title: str, cols: int = 3,
               with_answers: bool = False, font_pt: int = 16,
               name_line: bool = True, vertical: bool = False) -> str:
    """生成练习卷 HTML。font_pt 为题目字号（pt），A4 打印推荐 16-20pt。
    vertical=True 时渲染为竖式计算题（等宽字体右对齐三行 + 横线 + 留白行）"""
    today = __import__("datetime").date.today().strftime("%Y 年 %m 月 %d 日")
    td_style = f"padding:10px 6px;font-size:{font_pt}pt;"
    rows, cells = [], []
    if vertical:
        mono = f"font-size:{font_pt}pt;font-family:Consolas,monospace;"
        for p in problems:
            sa, sb = str(p["a"]), str(p["b"])
            rule_len = max(len(sa), len(sb) + 2) + 1
            box = (f"<div style='text-align:right;{mono}line-height:1.25;'>"
                   f"{sa}<br>{p['op']}&nbsp;{sb}<br>"
                   f"{'─' * rule_len}<br>&nbsp;</div>")
            cells.append(f"<td style='padding:8px 6px;vertical-align:top;'>{box}</td>")
            if len(cells) == cols:
                rows.append("<tr>" + "".join(cells) + "</tr>")
                cells = []
    else:
        for p in problems:
            cells.append(f"<td style='{td_style}'>{p['a']} {p['op']} {p['b']} =</td>")
            if len(cells) == cols:
                rows.append("<tr>" + "".join(cells) + "</tr>")
                cells = []
    if cells:
        rows.append("<tr>" + "".join(cells) + "</tr>")
    table = ("<table width='100%' cellspacing='0'>" + "".join(rows) + "</table>")

    name_html = ("<p style='text-align:center;font-size:13pt;'>姓名：____________　"
                 "日期：____________　用时：________　得分：________</p>" if name_line else "")

    answers_html = ""
    if with_answers:
        a_cells, a_rows = [], []
        for i, p in enumerate(problems, 1):
            a_cells.append(f"<td style='padding:5px;font-size:{max(10, font_pt - 4)}pt;'>"
                           f"<b>{i}.</b> {p['result']}</td>")
            if len(a_cells) == cols * 2:
                a_rows.append("<tr>" + "".join(a_cells) + "</tr>")
                a_cells = []
        if a_cells:
            a_rows.append("<tr>" + "".join(a_cells) + "</tr>")
        answers_html = ("<p style='page-break-before:always;'></p>"
                        "<h3 style='text-align:center;'>参考答案</h3>"
                        "<table width='100%' cellspacing='0'>" + "".join(a_rows) + "</table>")

    return f"""
    <html><body>
    <h2 style='text-align:center;font-size:20pt;margin:4px;'>{title}</h2>
    <p style='text-align:center;color:#666;font-size:11pt;margin:2px;'>{today} · 共 {len(problems)} 题</p>
    {name_html}
    {table}
    {answers_html}
    </body></html>
    """


def problems_to_text(problems: list[dict], cols: int = 4) -> str:
    lines, row = [], []
    for p in problems:
        row.append(f"{p['a']} {p['op']} {p['b']} =")
        if len(row) == cols:
            lines.append("    ".join(row))
            row = []
    if row:
        lines.append("    ".join(row))
    return "\n".join(lines)
