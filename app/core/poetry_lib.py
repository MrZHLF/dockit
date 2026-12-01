# -*- coding: utf-8 -*-
"""诗词启蒙数据层：内置开源蒙学/古诗词库（chinese-poetry，MIT）。
九部经典统一归一化为篇目列表；繁体原文 + zhconv 简体转换；随机/每日/搜索/收藏。"""
import json
import os
import random
import time
import datetime

from app.core.config import Config, data_dir

KINDS = ["唐诗三百首", "千家诗", "声律启蒙", "千字文", "三字经", "百家姓",
         "弟子规", "增广贤文", "幼学琼林"]

_cache: dict = {"items": None, "simplified": True}

# 简化数据磁盘缓存文件名（放用户数据目录，避免每次启动都做 ~270ms 繁→简转换）
_CACHE_FILE = "poetry_simplified.json"

_FILES = {"唐诗三百首": "tangshisanbaishou.json",
          "千家诗": "qianjiashi.json",
          "声律启蒙": "shenglvqimeng.json",
          "千字文": "qianziwen.json",
          "三字经": "sanzijing-new.json",
          "百家姓": "baijiaxing.json",
          "弟子规": "dizigui.json",
          "增广贤文": "zengguangxianwen.json",
          "幼学琼林": "youxueqionglin.json"}


def _data_dir() -> str:
    import sys
    cand = []
    if hasattr(sys, "_MEIPASS"):
        cand.append(os.path.join(sys._MEIPASS, "assets", "poetry"))
    cand.append(os.path.normpath(os.path.join(
        os.path.dirname(__file__), "..", "..", "assets", "poetry")))
    for c in cand:
        if os.path.isdir(c):
            return c
    return ""


def _to_hans(text: str) -> str:
    try:
        from zhconv import convert
        return convert(text, "zh-hans")
    except Exception:
        return text


def _flatten(root: dict, kind: str) -> list:
    """按文件结构抽取篇目（各文件层级不同）"""
    out = []
    author = root.get("author", "")
    content = root.get("content")
    if content and isinstance(content, list):
        for blk in content:
            btype = blk.get("type", "")
            # 扁平章结构：chapter + paragraphs 直接在块上（弟子规 / 增广贤文）
            if blk.get("paragraphs"):
                ch = blk.get("chapter") or blk.get("title") or ""
                out.append({"kind": kind, "title": ch or kind,
                            "author": blk.get("author") or author,
                            "note": btype, "paragraphs": [str(x) for x in blk["paragraphs"]]})
            for sec in blk.get("content") or []:
                ch = sec.get("chapter") or sec.get("title") or ""
                paras = sec.get("paragraphs") or []
                out.append({"kind": kind, "title": ch or kind,
                            "author": sec.get("author") or author,
                            "note": btype, "paragraphs": [str(p) for p in paras]})
    elif root.get("paragraphs"):
        out.append({"kind": kind, "title": root.get("title", kind),
                    "author": root.get("author", ""), "note": "",
                    "paragraphs": [str(p) for p in root["paragraphs"]]})
    return out


def _src_signature(base: str) -> list:
    """源文件名+mtime 指纹，用于判断磁盘缓存是否仍有效"""
    sig = []
    for kind in KINDS:
        path = os.path.join(base, _FILES[kind])
        if os.path.exists(path):
            try:
                sig.append([os.path.basename(path), int(os.path.getmtime(path))])
            except OSError:
                pass
    return sig


def _build_items(base: str) -> list:
    """解析源 JSON 并做繁→简转换（慢，结果会被磁盘缓存）"""
    items: list = []
    for kind in KINDS:
        path = os.path.join(base, _FILES[kind])
        if not os.path.exists(path):
            continue
        try:
            root = json.load(open(path, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for it in _flatten(root, kind):
            raw = list(it["paragraphs"])
            it["raw_paragraphs"] = raw
            it["paragraphs"] = [_to_hans(p) for p in raw]
            it["title"] = _to_hans(it["title"])
            it["author"] = _to_hans(it["author"])
            it["note"] = _to_hans(it.get("note", ""))
            it["key"] = f"{kind}|{it['title']}|{it['author']}"
            items.append(it)
    return items


def load_all() -> list:
    """归一化篇目（简体文本，繁体保留在 raw_paragraphs 供切换）。
    首次构建后写入用户数据目录缓存；之后启动直接读缓存（~270ms → ~25ms）。"""
    if _cache["items"] is not None and _cache["simplified"]:
        return _cache["items"]
    base = _data_dir()
    items: list = []
    if base:
        cache_path = os.path.join(data_dir(), _CACHE_FILE)
        sig = _src_signature(base)
        try:
            with open(cache_path, encoding="utf-8") as f:
                blob = json.load(f)
            if blob.get("sig") == sig and isinstance(blob.get("items"), list):
                items = blob["items"]
        except (OSError, ValueError):
            items = []
        if not items:
            items = _build_items(base)
            try:
                os.makedirs(os.path.dirname(cache_path), exist_ok=True)
                with open(cache_path, "w", encoding="utf-8") as f:
                    json.dump({"sig": sig, "items": items}, f, ensure_ascii=False)
            except OSError:
                pass
    _cache["items"] = items
    _cache["simplified"] = True
    return items


def invalidate():
    _cache["items"] = None


def kinds_with_count() -> list[tuple[str, int]]:
    from collections import Counter
    c = Counter(it["kind"] for it in load_all())
    return [(k, c.get(k, 0)) for k in KINDS if c.get(k, 0)]


def pool(kind: str = "", keyword: str = "", fav_only: bool = False) -> list:
    items = load_all()
    kw = (keyword or "").strip().lower()
    favs = set(get_favs())
    out = []
    for it in items:
        if kind and it["kind"] != kind:
            continue
        if fav_only and it["key"] not in favs:
            continue
        if kw and kw not in it["title"].lower() and kw not in it["author"].lower() \
                and kw not in "".join(it["paragraphs"]):
            continue
        out.append(it)
    return out


def random_one(kind: str = "", keyword: str = "", fav_only: bool = False,
               exclude_key: str = "") -> dict | None:
    p = pool(kind, keyword, fav_only)
    if len(p) > 1 and exclude_key:
        p = [it for it in p if it["key"] != exclude_key] or p
    return random.choice(p) if p else None


def today_one(kind: str = "") -> dict | None:
    """每日一篇：同一天内固定（按日期做随机种子）"""
    p = pool(kind)
    if not p:
        return None
    seed = int(datetime.date.today().strftime("%Y%m%d"))
    return p[seed % len(p)]


def get_by_key(key: str) -> dict | None:
    for it in load_all():
        if it["key"] == key:
            return it
    return None


# ---------------- 收藏 ----------------

def get_favs() -> list:
    return list(Config.get("poetry/favs", []) or [])


def is_fav(key: str) -> bool:
    return key in get_favs()


def toggle_fav(key: str) -> str:
    favs = get_favs()
    if key in favs:
        favs.remove(key)
        action = "removed"
    else:
        favs.insert(0, key)
        action = "added"
    Config.set("poetry/favs", favs[:100])
    return action


# ---------------- 背诵挖空 ----------------

def make_cloze(paragraphs: list, ratio: float = 0.4,
               seed: int | None = None) -> list[dict]:
    """背诵挖空：把若干整句替换为占位。返回 [{text, hidden}] 序列（句为单位）。"""
    sentences = []
    for para in paragraphs:
        # 按标点切句，保留标点
        buf = ""
        for ch in para:
            buf += ch
            if ch in "。！？；、，":
                sentences.append(buf.strip())
                buf = ""
        if buf.strip():
            sentences.append(buf.strip())
    rng = random.Random(seed if seed is not None else time.time())
    n = max(1, round(len(sentences) * ratio))
    hidden_idx = set(rng.sample(range(len(sentences)), min(n, len(sentences))))
    return [{"text": t, "hidden": i in hidden_idx} for i, t in enumerate(sentences)]
