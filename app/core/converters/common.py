# -*- coding: utf-8 -*-
"""转换引擎公共层：异常定义、基础工具、共享的 PyMuPDF 导入。

本包内所有子模块只依赖 common，不互相依赖（facade 由 __init__ 汇总）。
"""
import os
import re

class _LazyFitz:
    """pymupdf 惰性加载代理：启动不加载（约 1.1s），首次访问属性时才 import。"""
    _mod = None

    def __getattr__(self, name):
        if _LazyFitz._mod is None:
            try:
                import pymupdf as _m
            except ImportError:
                import fitz as _m
            _LazyFitz._mod = _m
        return getattr(_LazyFitz._mod, name)


fitz = _LazyFitz()


class UserError(Exception):
    """面向用户的友好错误信息（直接展示给用户，不再包一层异常名）"""


class ComStartError(Exception):
    """COM 组件启动失败（可降级到其他引擎）"""


class SkipFile(Exception):
    """按策略跳过的文件"""


def human_size(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} B" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} GB"


RENAMED_RECENT: list = []   # 本批任务中因重名自动改名的目标文件（供 UI 提示）


def clear_renamed_events():
    RENAMED_RECENT.clear()


def renamed_count() -> int:
    return len(RENAMED_RECENT)


def resolve_conflict(dst: str, policy: str = "rename") -> str:
    """同名文件冲突处理。policy: rename / overwrite / skip"""
    if not os.path.exists(dst):
        return dst
    if policy == "overwrite":
        return dst
    if policy == "skip":
        raise SkipFile(os.path.basename(dst))
    base, ext = os.path.splitext(dst)
    i = 1
    while os.path.exists(f"{base}_{i}{ext}"):
        i += 1
    renamed = f"{base}_{i}{ext}"
    RENAMED_RECENT.append(renamed)
    return renamed


def parse_ranges(spec: str, total: int) -> list[list[int]]:
    """把 '1-3,5,8-10' 解析为 0-based 页码分组列表（用于逐段拆分）"""
    groups: list[list[int]] = []
    spec = (spec or "").strip()
    if not spec:
        raise UserError("请先填写页码范围，例如：1-3,5,8-10")
    for part in spec.replace("，", ",").split(","):
        part = part.strip()
        if not part:
            continue
        m = re.fullmatch(r"(\d+)\s*[-~]\s*(\d+)", part)
        try:
            if m:
                a, b = int(m.group(1)), int(m.group(2))
                if a > b:
                    a, b = b, a
                if a < 1 or b > total:
                    raise ValueError
                groups.append(list(range(a - 1, b)))
            else:
                p = int(part)
                if p < 1 or p > total:
                    raise ValueError
                groups.append([p - 1])
        except ValueError:
            raise UserError(f"页码范围有误：文档共 {total} 页，请检查 “{part}”")
    if not groups:
        raise UserError("页码范围不能为空")
    return groups


def _norm(p: str) -> str:
    return os.path.normpath(os.path.abspath(p))
