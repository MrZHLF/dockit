# -*- coding: utf-8 -*-
"""邮件合并：Word 模板（{{字段}} 占位）+ Excel 数据表 → 批量生成 docx。
基于 python-docx（开源、无需安装 Word），字段替换覆盖正文与表格。"""
import os

from .common import UserError, resolve_conflict


def _cell_str(v) -> str:
    if v is None:
        return ""
    if hasattr(v, "strftime"):
        return v.strftime("%Y-%m-%d")
    return str(v).strip()


def read_data_sheet(data_xlsx: str) -> tuple[list[str], list[dict]]:
    """读 Excel：首行为字段名，返回 (字段列表, 记录列表)"""
    import openpyxl
    try:
        wb = openpyxl.load_workbook(data_xlsx, read_only=True, data_only=True)
    except Exception as e:
        raise UserError(f"无法打开 Excel：{e}")
    try:
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
    finally:
        wb.close()
    if not rows:
        raise UserError("Excel 是空的，第一行应为字段名（如：姓名 / 班级 / 分数）")
    headers = []
    for i, h in enumerate(rows[0]):
        name = _cell_str(h) or f"列{i + 1}"
        headers.append(name)
    records = []
    for r in rows[1:]:
        if r is None or not any(v is not None and _cell_str(v) for v in r):
            continue
        rec = {}
        for k, v in zip(headers, r):
            rec[k] = _cell_str(v)
        records.append(rec)
    if not records:
        raise UserError("Excel 没有数据行（第一行是字段名，下面每行一条记录）")
    return headers, records


def _replace_in_paragraph(para, mapping: dict) -> int:
    """段内占位符替换；跨 run 命中时合并为纯文本（模板用纯文本写占位符即安全）"""
    text = para.text
    changed = False
    for ph, val in mapping.items():
        if ph in text:
            text = text.replace(ph, val)
            changed = True
    if not changed:
        return 0
    runs = para.runs
    if len(runs) > 1:
        for r in runs[1:]:
            r.text = ""
        if runs:
            runs[0].text = text
        else:
            para.add_run(text)
    elif runs:
        runs[0].text = text
    else:
        para.add_run(text)
    return 1


def _replace_in_doc(doc, mapping: dict) -> int:
    n = 0
    for p in doc.paragraphs:
        n += _replace_in_paragraph(p, mapping)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    n += _replace_in_paragraph(p, mapping)
    return n


def mail_merge(template: str, data_xlsx: str, out_dir: str, name_field: str = "",
               conflict: str = "rename") -> tuple[int, str]:
    """执行合并，返回 (成功份数, 结果消息)。单行失败不中断，全部失败才抛错。"""
    from docx import Document
    if not os.path.exists(template):
        raise UserError(f"模板不存在：{template}")
    if not template.lower().endswith(".docx"):
        raise UserError("模板请使用 .docx 格式（旧版 .doc 请先用 Word 另存为 .docx）")
    headers, records = read_data_sheet(data_xlsx)
    name_field = (name_field or "").strip()
    if name_field and name_field not in headers:
        raise UserError(f"文件名字段「{name_field}」不在 Excel 字段里（可选：{'、'.join(headers[:6])}…）")

    os.makedirs(out_dir, exist_ok=True)
    made, errors = 0, []
    for i, rec in enumerate(records, 1):
        try:
            doc = Document(template)
            mapping = {f"{{{{{k}}}}}": v for k, v in rec.items()}
            _replace_in_doc(doc, mapping)
            base = rec.get(name_field, "") if name_field else ""
            base = "".join(c for c in base if c not in '\\/:*?"<>|').strip()
            if not base:
                base = f"文档_{i:03d}"
            dst = resolve_conflict(os.path.join(out_dir, base + ".docx"), conflict)
            doc.save(dst)
            made += 1
        except Exception as e:
            errors.append(f"第 {i} 行：{type(e).__name__}: {e}")
    if made == 0:
        raise UserError("全部生成失败：" + (errors[0] if errors else "未知错误"))
    msg = f"成功 {made} 份"
    if errors:
        msg += f"，失败 {len(errors)} 份（首条：{errors[0]}）"
    return made, msg
