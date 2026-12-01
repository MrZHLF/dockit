# -*- coding: utf-8 -*-
"""Excel / CSV 工具：Excel→CSV · CSV→Excel · 多表合并。"""
import csv
import os
import re

from .common import UserError, _norm, resolve_conflict

_EXCEL_TYPES = (".xlsx", ".xlsm")


def _load_workbook_data(src: str):
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise UserError("缺少 Excel 组件")
    try:
        return load_workbook(src, data_only=True, read_only=True)
    except Exception:
        raise UserError(f"无法打开 Excel：{os.path.basename(src)}（旧版 .xls 请先在 Excel 中另存为 .xlsx）")


def excel_to_csv(src: str, out_dir: str, encoding: str = "utf-8-sig",
                 delimiter: str = ",", conflict: str = "rename") -> tuple[str, str]:
    """每个工作表导出一个 CSV，返回首个 CSV"""
    src = _norm(src)
    wb = _load_workbook_data(src)
    stem = os.path.splitext(os.path.basename(src))[0]
    outs = []
    try:
        multi = len(wb.worksheets) > 1
        for ws in wb.worksheets:
            if multi:
                safe = re.sub(r'[\\/:*?"<>|]', "_", str(ws.title))
                dst = resolve_conflict(os.path.join(out_dir, f"{stem}_{safe}.csv"), conflict)
            else:
                dst = resolve_conflict(os.path.join(out_dir, f"{stem}.csv"), conflict)
            with open(dst, "w", encoding=encoding, newline="") as f:
                w = csv.writer(f, delimiter=delimiter)
                for row in ws.iter_rows(values_only=True):
                    w.writerow(["" if v is None else v for v in row])
            outs.append(dst)
    finally:
        wb.close()
    if not outs:
        raise UserError("该 Excel 没有工作表")
    return outs[0], f"共 {len(outs)} 个工作表"


def _sniff_csv(path: str) -> tuple[str, str]:
    """返回 (encoding, delimiter)"""
    raw = open(path, "rb").read(8192)
    encoding = "utf-8-sig"
    try:
        raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        encoding = "gbk"
    sample = raw.decode(encoding, errors="replace")
    try:
        delim = csv.Sniffer().sniff(sample, delimiters=",;\t").delimiter
    except csv.Error:
        delim = max(",;\t", key=lambda d: sample.count(d))
    return encoding, delim


def csv_to_excel(src: str, out_dir: str, conflict: str = "rename") -> tuple[str, str]:
    src = _norm(src)
    if os.path.splitext(src)[1].lower() != ".csv":
        raise UserError("仅支持 .csv 文件")
    encoding, delim = _sniff_csv(src)
    try:
        from openpyxl import Workbook
    except ImportError:
        raise UserError("缺少 Excel 组件")
    rows = []
    with open(src, "r", encoding=encoding, newline="") as f:
        for row in csv.reader(f, delimiter=delim):
            rows.append(row)
    if not rows:
        raise UserError("CSV 文件为空")
    stem = os.path.splitext(os.path.basename(src))[0]
    dst = resolve_conflict(os.path.join(out_dir, stem + ".xlsx"), conflict)
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    for r in rows:
        ws.append(r)
    wb.save(dst)
    return dst, f"共 {len(rows)} 行"


def excel_merge(paths: list, dst: str, header_rows: int = 1) -> tuple[str, str]:
    """合并多个结构相同的 Excel（按第一个文件的表头对齐列）"""
    if len(paths) < 2:
        raise UserError("请至少选择 2 个 Excel 文件")
    try:
        from openpyxl import Workbook
    except ImportError:
        raise UserError("缺少 Excel 组件")
    header_rows = max(1, int(header_rows))
    wb_first = _load_workbook_data(paths[0])
    ws_first = wb_first.worksheets[0]
    rows_iter = ws_first.iter_rows(values_only=True)
    header = []
    for i, row in enumerate(rows_iter):
        header.append(tuple("" if v is None else v for v in row))
        if i + 1 >= header_rows:
            break
    col_count = max(len(r) for r in header) if header else 0
    index_map = {str(h).strip(): i for i, h in enumerate(header[-1])}
    total = 0
    merged = Workbook()
    mws = merged.active
    mws.title = "合并结果"
    # 写入表头 + 第一个文件的数据行
    for r in header:
        mws.append(list(r) + [""] * (col_count - len(r)))
        total += 1
    first_header = [str(v).strip() for v in header[-1]]
    for row in rows_iter:  # 继续读第一个文件剩余的数据行
        vals = ["" if v is None else v for v in row]
        aligned = [""] * col_count
        for j, h in enumerate(first_header):
            if h in index_map:
                aligned[index_map[h]] = vals[j] if j < len(vals) else ""
        mws.append(aligned)
        total += 1
    wb_first.close()
    for p in paths[1:]:
        wb = _load_workbook_data(p)
        try:
            ws = wb.worksheets[0]
            rows = ws.iter_rows(values_only=True)
            file_header = None
            for i, row in enumerate(rows):
                vals = ["" if v is None else v for v in row]
                if i < header_rows:
                    if i == header_rows - 1:
                        file_header = [str(v).strip() for v in vals]
                    continue
                if file_header:
                    aligned = [""] * col_count
                    for j, h in enumerate(file_header):
                        if h in index_map:
                            aligned[index_map[h]] = vals[j] if j < len(vals) else ""
                    mws.append(aligned)
                else:
                    mws.append(vals + [""] * (col_count - len(vals)))
                total += 1
        except Exception as e:
            raise UserError(f"读取 {os.path.basename(p)} 失败：{e}")
        finally:
            wb.close()
    merged.save(dst)
    return dst, f"共合并 {total} 行数据"
