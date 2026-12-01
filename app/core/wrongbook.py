# -*- coding: utf-8 -*-
"""错题本数据层：条目（图片 + 科目 + 标签 + 笔记）持久化到 data_dir/wrongbook/。
JSON 索引 + 原图文件；组卷由 UI 层用 QTextDocument 排版打印。"""
import json
import os
import time
import uuid

from app.core.config import data_dir


class WrongBookError(Exception):
    pass


def _root() -> str:
    d = os.path.join(data_dir(), "wrongbook")
    os.makedirs(d, exist_ok=True)
    return d


def _img_dir() -> str:
    d = os.path.join(_root(), "images")
    os.makedirs(d, exist_ok=True)
    return d


def _index_path() -> str:
    return os.path.join(_root(), "wrongbook.json")


def load_entries() -> list[dict]:
    try:
        with open(_index_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return []
    return [e for e in data if isinstance(e, dict) and e.get("image")
            and os.path.exists(e["image"])]


def save_entries(entries: list[dict]):
    tmp = _index_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=1)
    os.replace(tmp, _index_path())


def import_image(src: str) -> str:
    """把图片复制进错题本目录，返回新路径"""
    if not os.path.exists(src):
        raise WrongBookError(f"图片不存在：{src}")
    ext = os.path.splitext(src)[1].lower() or ".png"
    name = f"{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}{ext}"
    dst = os.path.join(_img_dir(), name)
    import shutil
    shutil.copy2(src, dst)
    return dst


def save_pil_image(pil_img, suffix: str = ".png") -> str:
    """把 PIL/QImage 转出的 PIL 图存入错题本"""
    name = f"{time.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}{suffix}"
    dst = os.path.join(_img_dir(), name)
    pil_img.save(dst)
    return dst


def add_entry(image_path: str, subject: str = "", tags: list | None = None,
              note: str = "", entries: list | None = None) -> dict:
    stored = import_image(image_path)
    entry = {"id": uuid.uuid4().hex[:8],
             "image": stored,
             "subject": (subject or "").strip(),
             "tags": [t for t in (tags or []) if t],
             "note": note or "",
             "created": time.time()}
    if entries is not None:
        entries.append(entry)
    return entry


def add_entry_with_image(stored_path: str, subject: str = "", tags: list | None = None,
                         note: str = "") -> dict:
    """图片已在错题本目录（如截图直接保存）"""
    return {"id": uuid.uuid4().hex[:8],
            "image": stored_path,
            "subject": (subject or "").strip(),
            "tags": [t for t in (tags or []) if t],
            "note": note or "",
            "created": time.time()}


def update_entry(entry_id: str, subject: str = None, note: str = None,
                 tags: list = None, entries: list | None = None):
    for e in (entries or []):
        if e["id"] == entry_id:
            if subject is not None:
                e["subject"] = subject.strip()
            if note is not None:
                e["note"] = note
            if tags is not None:
                e["tags"] = [t for t in tags if t]
            return True
    return False


def delete_entry(entry_id: str, entries: list | None = None, keep_image: bool = False):
    """删除条目（默认连同图片文件）"""
    removed = None
    for e in list(entries or []):
        if e["id"] == entry_id:
            removed = e
            (entries or []).remove(e)
            break
    if removed and not keep_image:
        try:
            if os.path.exists(removed["image"]) and _img_dir() in os.path.abspath(removed["image"]):
                os.remove(removed["image"])
        except OSError:
            pass
    return removed


def data_path() -> str:
    """错题本数据目录（页面展示用）"""
    return _root()


def backup(zip_path: str) -> str:
    """把全部条目图片 + 索引打包为 zip（换电脑/重装备份用）"""
    import zipfile
    if not load_entries() and not os.path.exists(_index_path()):
        raise WrongBookError("错题本是空的，无需备份")
    os.makedirs(os.path.dirname(os.path.abspath(zip_path)) or ".", exist_ok=True)
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        if os.path.exists(_index_path()):
            zf.write(_index_path(), "wrongbook.json")
        for root, _dirs, files in os.walk(_img_dir()):
            for f in files:
                full = os.path.join(root, f)
                zf.write(full, os.path.join("images", f))
    return zip_path


def restore(zip_path: str) -> int:
    """从备份 zip 恢复（合并进现有条目，重名图片覆盖）。返回恢复条数"""
    import zipfile
    if not os.path.exists(zip_path):
        raise WrongBookError(f"备份文件不存在：{zip_path}")
    try:
        with zipfile.ZipFile(zip_path) as zf:
            names = zf.namelist()
            if "wrongbook.json" not in names:
                raise WrongBookError("不是有效的错题本备份文件")
            os.makedirs(_img_dir(), exist_ok=True)
            zf.extractall(_root())
    except WrongBookError:
        raise
    except Exception as e:
        raise WrongBookError(f"恢复失败：{e}")
    entries = load_entries()
    save_entries(entries)
    return len(entries)


def build_paper_html(entries: list, title: str, with_note: bool = True,
                     cols: int = 1) -> str:
    """错题卷 HTML（QTextDocument 打印；图片按文件路径内嵌）"""
    head = (f"<div style='text-align:center;font-size:19px;font-weight:700;'>"
            f"{title}</div>"
            f"<div style='text-align:center;color:#666;font-size:11px;margin:5px 0 12px;'>"
            f"班级：______　姓名：______　日期：______　共 {len(entries)} 题</div>")
    body_rows = []
    for i, e in enumerate(entries, 1):
        img = e["image"].replace("\\", "/")
        tag = f"<span style='color:#888;font-size:10px;'>　{e['subject']}</span>" \
            if e.get("subject") else ""
        note_html = ""
        if with_note and e.get("note"):
            note_html = (f"<div style='color:#555;font-size:11px;margin:2px 0 6px;'>"
                         f"✎ {e['note']}</div>")
        body_rows.append(
            f"<div style='margin-bottom:14px;'>"
            f"<div style='font-size:12px;margin-bottom:3px;'><b>第 {i} 题</b>{tag}</div>"
            f"<img src='{img}' width='100%'/>"
            f"{note_html}"
            f"<hr style='border:none;border-top:1px dashed #bbb;'/>"
            f"</div>")
    return (f"<html><body style='font-family:Microsoft YaHei;font-size:12px;'>"
            f"{head}{''.join(body_rows)}</body></html>")
