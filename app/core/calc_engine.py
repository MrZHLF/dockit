# -*- coding: utf-8 -*-
"""计算器引擎：安全表达式求值（AST 白名单，绝不用 eval）。
支持：四则/幂/取余/整除、括号嵌套、隐式乘法（2π、3(4+5)、2sin30）、
科学函数（三角/对数/指数/开方/阶乘…）、常量 π/e、百分号、度/弧度模式。"""
import ast
import math
import re


class CalcError(Exception):
    """面向用户的计算错误"""


# ---------------- 预处理：隐式乘法 / 百分号 / 全角符号 ----------------

_TOKEN_RE = re.compile(r"\d+\.?\d*(?:e[+-]?\d+)?|[A-Za-z_][A-Za-z_0-9]*|\*\*|[()]|[-+*/%,]")


def _normalize(expr: str) -> str:
    """全角→半角、^→**、%→/100、分词后按规则插入隐式乘法（函数名不被拆散）"""
    table = str.maketrans({"×": "*", "÷": "/", "−": "-", "－": "-", "，": ",",
                           "（": "(", "）": ")", "π": "pi", "＋": "+", "％": "%"})
    s = expr.translate(table).replace(" ", "").replace("\xa0", "")
    s = s.replace("^", "**")
    if not s:
        raise CalcError("请输入表达式")
    tokens = _TOKEN_RE.findall(s)
    if "".join(tokens) != s:
        raise CalcError("表达式含有无法识别的字符")
    known = set(_FUNCS_1) | set(_FUNCS_2) | set(_CONSTS) | {"fact", "factorial"}

    def typ(t: str) -> str:
        if t[0].isdigit():
            return "num"
        if t[0].isalpha():
            return "func" if t in known and t not in _CONSTS else "id"
        if t == ")":
            return "rpar"
        if t == "(":
            return "lpar"
        return "op"

    out: list[str] = []
    for t in tokens:
        if out:
            pt = out[-1]
            ptyp = typ(pt)
            ttyp = typ(t)
            if ptyp in ("num", "rpar") and ttyp in ("num", "id", "func", "lpar"):
                out.append("*")   # 2(3) 2pi 2sin(30) )( 等
            elif ptyp == "id" and ttyp in ("num", "id", "lpar"):
                out.append("*")   # pi2 pi(3) 等
            # 函数名后未跟括号：留待 ast 报格式错误
        if t == "%":
            out.extend(["/", "1", "0", "0"])
        else:
            out.append(t)
    return "".join(out)


# ---------------- AST 安全求值 ----------------

_FUNCS_1 = {
    "sin": math.sin, "cos": math.cos, "tan": math.tan,
    "asin": math.asin, "acos": math.acos, "atan": math.atan,
    "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh,
    "ln": math.log, "log": math.log10, "log2": math.log2,
    "sqrt": math.sqrt, "cbrt": lambda x: math.copysign(abs(x) ** (1 / 3), x),
    "abs": abs, "round": round, "ceil": math.ceil, "floor": math.floor,
    "exp": math.exp, "deg": math.degrees, "rad": math.radians,
    "sign": lambda x: (x > 0) - (x < 0),
}
_FUNCS_2 = {"logb": math.log, "root": lambda x, n: math.copysign(abs(x) ** (1 / n), x),
            "pow": pow, "gcd": math.gcd, "lcm": math.lcm, "mod": math.fmod}
_CONSTS = {"pi": math.pi, "e": math.e, "tau": math.tau, "inf": math.inf}


class _Evaluator(ast.NodeVisitor):
    def __init__(self, deg: bool):
        self.deg = deg

    def _trig(self, fn, x):
        return fn(math.radians(x) if self.deg else x)

    def _atrig(self, fn, x):
        r = fn(x)
        return math.degrees(r) if self.deg else r

    def visit_Expression(self, node):
        return self.visit(node.body)

    def visit_BinOp(self, node):
        l, r = self.visit(node.left), self.visit(node.right)
        op = type(node.op)
        if op is ast.Add:
            return l + r
        if op is ast.Sub:
            return l - r
        if op is ast.Mult:
            return l * r
        if op is ast.Div:
            if r == 0:
                raise CalcError("除数不能为零")
            return l / r
        if op is ast.FloorDiv:
            if r == 0:
                raise CalcError("除数不能为零")
            return l // r
        if op is ast.Mod:
            if r == 0:
                raise CalcError("除数不能为零")
            return math.fmod(l, r)
        if op is ast.Pow:
            try:
                return l ** r
            except OverflowError:
                raise CalcError("结果过大溢出")
        raise CalcError("不支持的运算符")

    def visit_UnaryOp(self, node):
        v = self.visit(node.operand)
        if isinstance(node.op, ast.USub):
            return -v
        if isinstance(node.op, ast.UAdd):
            return v
        raise CalcError("不支持的一元运算")

    def visit_Constant(self, node):
        if isinstance(node.value, (int, float)):
            return node.value
        raise CalcError("不支持的常量")

    def visit_Name(self, node):
        name = node.id
        if name in _CONSTS:
            return _CONSTS[name]
        raise CalcError(f"未知符号：{name}")

    def visit_Call(self, node):
        if not isinstance(node.func, ast.Name):
            raise CalcError("不支持的函数调用")
        name = node.func.id
        args = [self.visit(a) for a in node.args]
        if name in ("sin", "cos", "tan"):
            return self._trig(_FUNCS_1[name], args[0])
        if name in ("asin", "acos", "atan"):
            return self._atrig(_FUNCS_1[name], args[0])
        if name in _FUNCS_1 and len(args) == 1:
            try:
                return _FUNCS_1[name](args[0])
            except ValueError as e:
                raise CalcError(f"参数超出定义域：{e}")
            except OverflowError:
                raise CalcError("结果过大溢出")
        if name in _FUNCS_2 and len(args) == 2:
            try:
                return _FUNCS_2[name](*args)
            except (ValueError, ZeroDivisionError) as e:
                raise CalcError(f"参数错误：{e}")
        if name == "fact" or name == "factorial":
            x = args[0]
            if x < 0 or x != int(x) or x > 5000:
                raise CalcError("阶乘仅支持 0~5000 的非负整数")
            return math.factorial(int(x))
        raise CalcError(f"未知函数：{name}")


def evaluate(expr: str, deg: bool = True) -> float:
    """安全求值；返回 float。deg=True 时三角函数按角度制。"""
    norm = _normalize(expr)
    try:
        tree = ast.parse(norm, mode="eval")
    except SyntaxError:
        raise CalcError("表达式格式不正确")
    result = _Evaluator(deg).visit(tree)
    if isinstance(result, complex):
        raise CalcError("结果为复数（负数开偶次方？）")
    if result != result:   # NaN
        raise CalcError("结果无效")
    if math.isinf(result):
        raise CalcError("结果无穷大")
    return float(result)


def fmt(result: float) -> str:
    """结果格式化：整数不带小数点，长小数保留 12 位有效并去尾零"""
    if result == int(result) and abs(result) < 1e16:
        return str(int(result))
    s = f"{result:.12g}"
    return s
