# -*- coding: utf-8 -*-
"""输出历史：记录每次成功任务（工具/源文件/输出文件），跨会话可查。
数据存 data_dir/history.json，保留最近 500 条。"""
import json
import os
import threading
import time

from app.core.config import data_dir

_LOCK = threading.Lock()
_MAX = 500


def _path() -> str:
    return os.path.join(data_dir(), "history.json")


def record(tool: str, source: str, output: str):
    """记录一次成功任务（UI 线程调用；线程内加锁保护）"""
    if not output:
        return
    entry = {"time": time.time(), "tool": str(tool),
             "source": str(source or ""), "output": str(output)}
    with _LOCK:
        try:
            items = load()
            items.insert(0, entry)
            with open(_path(), "w", encoding="utf-8") as f:
                json.dump(items[:_MAX], f, ensure_ascii=False, indent=1)
        except OSError:
            pass


def load() -> list:
    try:
        with open(_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def clear():
    try:
        if os.path.exists(_path()):
            os.remove(_path())
    except OSError:
        pass
