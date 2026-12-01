# -*- coding: utf-8 -*-
"""工具收藏：纯逻辑层（不依赖 UI）。
存储：Config "usage/favorites"，有序字符串列表（先收藏在前），上限 MAX_FAV。
id 支持 "page@tab" 形式；读取时按当前注册表过滤失效项并回写。
"""
from app.core.config import Config

MAX_FAV = 16
KEY = "usage/favorites"


def _parse(raw) -> list[str]:
    """兼容 QSettings 返回 list / 逗号串 / None，均不抛异常"""
    if raw is None:
        return []
    if isinstance(raw, str):
        parts = raw.split(",")
    elif isinstance(raw, (list, tuple)):
        parts = []
        for item in raw:
            # QSettings 有时会把 list 里的元素再读成 "a, b" 形式
            parts.extend(str(item).split(","))
    else:
        return []
    return [s.strip() for s in parts if s.strip()]


def load() -> list[str]:
    return _parse(Config.get(KEY, []))


def save(ids: list[str]):
    # 去重保序
    seen, out = set(), []
    for tid in ids:
        if tid and tid not in seen:
            seen.add(tid)
            out.append(tid)
    Config.set(KEY, out)


def is_fav(tool_id: str) -> bool:
    return tool_id in load()


def clean(valid_ids: set) -> list[str]:
    """过滤失效项并回写；valid_ids 为当前注册表全部 id 集合"""
    valid = [tid for tid in load() if tid.split("@")[0] in valid_ids]
    if len(valid) != len(load()) and load():
        save(valid)
    return valid


def toggle(tool_id: str, valid_ids: set | None = None) -> tuple[list[str], str]:
    """切换收藏状态。返回 (最新列表, 动作) —— 动作 ∈ added / removed / full"""
    ids = load()
    if tool_id in ids:
        ids.remove(tool_id)
        save(ids)
        return ids, "removed"
    if len(ids) >= MAX_FAV:
        return ids, "full"
    if valid_ids is not None and tool_id.split("@")[0] not in valid_ids:
        return ids, "invalid"
    ids.append(tool_id)
    save(ids)
    return ids, "added"
