# -*- coding: utf-8 -*-
"""应用配置与数据目录（INI 持久化，用户可见、可清除）"""
import os

from PySide6.QtCore import QSettings


def data_dir() -> str:
    """应用数据目录：%APPDATA%/DocKit"""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    d = os.path.join(base, "DocKit")
    os.makedirs(d, exist_ok=True)
    return d


def log_dir() -> str:
    d = os.path.join(data_dir(), "logs")
    os.makedirs(d, exist_ok=True)
    return d


def config_path() -> str:
    return os.path.join(data_dir(), "DocKit.ini")


class Config:
    """QSettings(IniFormat) 单例封装"""

    _s: QSettings | None = None

    @classmethod
    def s(cls) -> QSettings:
        if cls._s is None:
            ini = config_path()
            cls._migrate_legacy_registry(ini)
            cls._s = QSettings(ini, QSettings.IniFormat)
        return cls._s

    @classmethod
    def _migrate_legacy_registry(cls, ini_path: str):
        """一次性迁移：v1.41.3 及之前 QSettings("DocKit","DocKit") 因默认格式
        未生效，设置实际写进了注册表 HKCU\\Software\\DocKit\\DocKit。
        INI 不存在且注册表有数据时，迁入 INI 并清理注册表，避免双份数据源。"""
        if os.path.exists(ini_path):
            return
        try:
            legacy = QSettings(r"HKEY_CURRENT_USER\Software\DocKit\DocKit",
                               QSettings.NativeFormat)
            keys = legacy.allKeys()
            if not keys:
                return
            new = QSettings(ini_path, QSettings.IniFormat)
            for k in keys:
                new.setValue(k, legacy.value(k))
            new.sync()
            legacy.sync()
            del legacy, new
            import gc
            gc.collect()   # 释放注册表句柄后才能删键
            cls._winreg_delete_tree(r"Software\DocKit\DocKit")
            # 父键此时应为空，可直接删；失败无妨（不影响已迁入 INI 的数据）
            try:
                import winreg as _wr
                _wr.DeleteKey(_wr.HKEY_CURRENT_USER, r"Software\DocKit")
            except OSError:
                pass
        except Exception:
            pass

    @staticmethod
    def _winreg_delete_tree(path: str):
        """递归删除注册表键（winreg.DeleteKey 不支持非空键）。
        每轮只枚举第 0 个子键删整棵子树——删除会使父键枚举句柄失效，
        按 index 递增枚举会报 ERROR_NO_MORE_ITEMS。"""
        try:
            import winreg
        except ImportError:
            return
        while True:
            try:
                k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0,
                                   winreg.KEY_ALL_ACCESS)
            except OSError:
                return   # 键不存在
            try:
                sub = winreg.EnumKey(k, 0)
            except OSError:
                winreg.CloseKey(k)
                break    # 没有子键了 → 跳出删自己
            winreg.CloseKey(k)
            Config._winreg_delete_tree(path + "\\" + sub)
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            pass

    @classmethod
    def get(cls, key: str, default=None):
        v = cls.s().value(key, default)
        return v

    @classmethod
    def get_bool(cls, key: str, default: bool = False) -> bool:
        v = cls.s().value(key, default)
        if isinstance(v, bool):
            return v
        return str(v).lower() in ("1", "true", "yes", "on")

    @classmethod
    def get_int(cls, key: str, default: int = 0) -> int:
        try:
            return int(cls.s().value(key, default))
        except (TypeError, ValueError):
            return default

    @classmethod
    def set(cls, key: str, value, sync: bool = False):
        """写入配置。默认不立即落盘（防抖 1.5s 后批量刷新）——
        实测杀毒环境下每次 sync 高达 ~80ms，导航一次写 3 个统计键会卡 250ms。
        关键数据（激活状态等）传 sync=True 立即落盘。"""
        cls.s().setValue(key, value)
        if sync:
            cls.s().sync()
            return
        cls._schedule_sync()

    _sync_timer = None

    @classmethod
    def _schedule_sync(cls):
        if cls._sync_timer is None:
            from PySide6.QtCore import QTimer
            cls._sync_timer = QTimer()
            cls._sync_timer.setSingleShot(True)
            cls._sync_timer.setInterval(1500)
            cls._sync_timer.timeout.connect(cls.flush)
        cls._sync_timer.start()

    @classmethod
    def flush(cls):
        try:
            cls.s().sync()
        except Exception:
            pass

    @classmethod
    def bump(cls, key: str, n: int = 1) -> int:
        v = cls.get_int(key) + n
        cls.set(key, v)
        return v

    @classmethod
    def bump_tool(cls, tool_id: str):
        """按工具累计使用次数（JSON 存于 stat/tools），供首页「使用足迹」"""
        import json as _json
        try:
            data = _json.loads(str(cls.get("stat/tools", "{}") or "{}"))
        except ValueError:
            data = {}
        data[tool_id] = int(data.get(tool_id, 0)) + 1
        cls.set("stat/tools", _json.dumps(data, ensure_ascii=False))

    @classmethod
    def tools_usage(cls) -> dict:
        import json as _json
        try:
            data = _json.loads(str(cls.get("stat/tools", "{}") or "{}"))
            return {k: int(v) for k, v in data.items() if int(v) > 0}
        except ValueError:
            return {}

    @classmethod
    def favorites(cls) -> list:
        return cls.s().value("usage/favorites", []) or []

    @classmethod
    def set_favorites(cls, ids: list):
        cls.set("usage/favorites", list(ids))

    @classmethod
    def add_recent(cls, tool_id: str, keep: int = 6):
        rec = cls.recents()
        if tool_id in rec:
            rec.remove(tool_id)
        rec.insert(0, tool_id)
        cls.set("usage/recent_tools", rec[:keep])

    @classmethod
    def recents(cls) -> list:
        v = cls.s().value("usage/recent_tools", [])
        if isinstance(v, str):
            return [v] if v else []
        return list(v or [])

    @classmethod
    def clear_all(cls):
        cls.s().clear()
        cls.s().sync()
