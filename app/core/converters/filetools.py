# -*- coding: utf-8 -*-
"""批量文件工具：批量重命名 · Word 文档批量替换文字。"""
import os

from .common import UserError


def batch_rename(files: list, params: dict) -> list[tuple[str, str]]:
    """生成重命名计划（不执行）。返回 [(旧路径, 新路径)]
    params: mode=template/findreplace/case,
      template: prefix, suffix, start, digits, keep_name
      findreplace: find, replace
      case: case_mode=lower/upper/capitalize
    """
    plan = []
    used = set()
    for i, path in enumerate(files):
        folder = os.path.dirname(path)
        stem, ext = os.path.splitext(os.path.basename(path))
        mode = params.get("mode", "template")
        if mode == "template":
            prefix = params.get("prefix", "")
            suffix = params.get("suffix", "")
            start = int(params.get("start", 1))
            digits = int(params.get("digits", 3))
            num = str(start + i).zfill(max(1, digits))
            if params.get("keep_name", True):
                new_stem = f"{prefix}{stem}{suffix}{params.get('sep', '-')}{num}" if (prefix or suffix) else f"{stem}_{num}"
            else:
                new_stem = f"{prefix}{num}{suffix}"
        elif mode == "findreplace":
            find = params.get("find", "")
            if not find:
                raise UserError("请输入要查找的文本")
            new_stem = stem.replace(find, params.get("replace", ""))
        else:  # case
            cm = params.get("case_mode", "lower")
            new_stem = {"lower": stem.lower(), "upper": stem.upper(),
                        "capitalize": stem.capitalize()}.get(cm, stem)
        if params.get("new_ext"):
            ext = params.get("new_ext")
            if not ext.startswith("."):
                ext = "." + ext
        new_path = os.path.join(folder, new_stem + ext)
        if os.path.normpath(new_path) == os.path.normpath(path):
            continue
        key = os.path.normpath(new_path).lower()
        if key in used or (os.path.exists(new_path) and key not in {os.path.normpath(s).lower() for s in files}):
            raise UserError(f"目标文件名已存在：{new_stem + ext}，请调整规则")
        used.add(key)
        plan.append((path, new_path))
    return plan


def apply_rename(plan: list) -> tuple[int, str]:
    ok = 0
    for old, new in plan:
        os.replace(old, new)
        ok += 1
    return ok, f"已重命名 {ok} 个文件"


def docx_replace_text(src: str, pairs: list, include_headers: bool = False,
                      backup_dir: str = "") -> tuple[str, str]:
    """在 docx 中批量替换文本（跨 run 的匹配会合并为纯文本以完成替换）"""
    from docx import Document
    if not pairs:
        raise UserError("请先填写替换规则（每行：旧文本 => 新文本）")
    if backup_dir:
        os.makedirs(backup_dir, exist_ok=True)
        import shutil as _sh
        _sh.copy2(src, os.path.join(backup_dir, os.path.basename(src)))
    try:
        doc = Document(src)
    except Exception:
        raise UserError(f"无法打开「{os.path.basename(src)}」：文件可能损坏或受密码保护")

    def fix_para(para):
        changed = False
        for old, new in pairs:
            if old and old in para.text:
                for run in para.runs:
                    if old in run.text:
                        run.text = run.text.replace(old, new)
                if old in para.text:  # 跨 run：合并为纯文本
                    full = para.text.replace(old, new)
                    for r in para.runs[1:]:
                        r.text = ""
                    if para.runs:
                        para.runs[0].text = full
                    else:
                        para.add_run(full)
                changed = True
        return changed

    count = 0
    for p in doc.paragraphs:
        count += fix_para(p)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    count += fix_para(p)
    if include_headers:
        for sec in doc.sections:
            for container in (sec.header, sec.footer):
                for p in container.paragraphs:
                    count += fix_para(p)
    doc.save(src)
    return src, f"替换 {count} 处"
