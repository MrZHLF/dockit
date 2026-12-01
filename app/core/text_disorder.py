# -*- coding: utf-8 -*-
"""文本打乱引擎：字符乱序 / 段落乱序 / 段落翻转 / 文字翻转（可组合）。
Word 导入导出基于 python-docx（开源、免装 Word）。"""
import random

from app.core.config import data_dir


class DisorderError(Exception):
    """面向用户的打乱错误"""


# ---------------- 基础操作（全部返回新列表，不改原数据） ----------------

def _split(text: str) -> list:
    return text.split("\n")


def _join(paras: list) -> str:
    return "\n".join(paras)


def shuffle_chars(text: str, keep_ends: bool = False, seed: int | None = None) -> str:
    """打乱每段内的字符顺序；keep_end=True 时保留每段首尾字符不参与乱序"""
    rng = random.Random(seed)
    out = []
    for para in _split(text):
        if len(para) <= 3 and keep_ends or len(para) <= 1:
            out.append(para)
            continue
        if keep_ends:
            mid = list(para[1:-1])
            rng.shuffle(mid)
            out.append(para[0] + "".join(mid) + para[-1])
        else:
            chars = list(para)
            rng.shuffle(chars)
            out.append("".join(chars))
    return _join(out)


def shuffle_paragraphs(text: str, seed: int | None = None) -> str:
    paras = _split(text)
    rng = random.Random(seed)
    rng.shuffle(paras)
    return _join(paras)


def reverse_paragraphs(text: str) -> str:
    return _join(list(reversed(_split(text))))


def reverse_chars(text: str) -> str:
    return _join([p[::-1] for p in _split(text)])


def random_combo(text: str, seed: int | None = None) -> tuple[str, list]:
    """随机施加 1~3 种操作（至少一种），返回 (结果, 使用过的操作名列表)"""
    rng = random.Random(seed)
    ops = rng.sample(["shuffle_chars", "shuffle_paragraphs", "reverse_paragraphs",
                      "reverse_chars"], rng.randint(1, 3))
    cur = text
    used = []
    for op in ops:
        if op == "shuffle_chars":
            cur = shuffle_chars(cur, seed=seed)
            used.append("打乱字符")
        elif op == "shuffle_paragraphs":
            cur = shuffle_paragraphs(cur, seed=seed)
            used.append("打乱段落")
        elif op == "reverse_paragraphs":
            cur = reverse_paragraphs(cur)
            used.append("翻转段落")
        else:
            cur = reverse_chars(cur)
            used.append("翻转文字")
    return cur, used


# ---------------- Word 导入导出 ----------------

def import_docx(path: str) -> str:
    """读取 docx 全部段落（保留空行结构）"""
    try:
        from docx import Document
    except ImportError:
        raise DisorderError("缺少 python-docx 组件")
    try:
        doc = Document(path)
    except Exception as e:
        raise DisorderError(f"无法打开 Word 文档：{e}")
    paras = [p.text for p in doc.paragraphs]
    while paras and not paras[-1].strip():
        paras.pop()
    if not any(p.strip() for p in paras):
        raise DisorderError("Word 文档中没有文本内容")
    return _join(paras)


def export_docx(text: str, path: str, title: str = "打乱结果"):
    """把结果写为 docx（微软雅黑 12pt，1.5 倍行距）"""
    try:
        from docx import Document
        from docx.shared import Pt
        from docx.oxml.ns import qn as _qn
    except ImportError:
        raise DisorderError("缺少 python-docx 组件")
    doc = Document()
    head = doc.add_paragraph()
    run = head.add_run(title)
    run.font.size = Pt(16)
    run.font.bold = True
    run.font.name = "Microsoft YaHei"
    run._element.rPr.rFonts.set(_qn("w:eastAsia"), "微软雅黑")
    for line in _split(text):
        para = doc.add_paragraph()
        para.paragraph_format.line_spacing = 1.5
        run = para.add_run(line)
        run.font.size = Pt(12)
        run.font.name = "Microsoft YaHei"
        run._element.rPr.rFonts.set(_qn("w:eastAsia"), "微软雅黑")
    doc.save(path)
