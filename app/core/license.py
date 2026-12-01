# -*- coding: utf-8 -*-
"""激活授权（引流锁）：关注公众号「周郎画字」发送关键词获取激活码，本地校验。

设计要点（详见 docs/激活引流方案A.md）：
  - 无后端、零网络请求：激活码由 HMAC-SHA256 生成，公众号关键词自动回复发送
  - 长期码：种子固定，写死在公众号自动回复里长期有效
  - 月度码（可选）：种子含年月，每月更新公众号回复即可让旧码失效（默认关闭）
  - 防拷贝：激活记录绑定机器指纹（Windows MachineGuid），配置文件复制到其他电脑无效
  - 密钥分段混淆存放——本地校验只能防"不动脑的白嫖"，不是防盗版（见方案文档风险节）
"""
import datetime
import hashlib
import hmac
import platform
import re

from app.core.config import Config

# ---------------- 可运营参数 ----------------
OA_NAME = "周郎画字"       # 公众号名称（激活窗展示）
KEYWORD = "激活"           # 自动回复关键词
MONTHLY_ENABLED = False    # 月度轮换码开关：True 时接受当月+上月月度码

# HMAC 密钥分段混淆存放（拼接后再哈希，不在 exe 中落明文）
_K = ("DocKit", "ZhouLangHuaZi", "v1", "license", "seed-7f3a")
_SECRET: bytes | None = None

# 激活码字母表：去掉 0/O/1/I 易混淆字符
_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def _secret() -> bytes:
    global _SECRET
    if _SECRET is None:
        _SECRET = hashlib.sha256("-".join(_K).encode("utf-8")).digest()
    return _SECRET


def _code(seed: str) -> str:
    """由种子生成 DOCKIT-XXXXX-XXXXX 格式激活码"""
    digest = hmac.new(_secret(), seed.encode("utf-8"), hashlib.sha256).digest()
    n = int.from_bytes(digest[:8], "big")
    chars = []
    for _ in range(10):
        chars.append(_ALPHABET[n % len(_ALPHABET)])
        n //= len(_ALPHABET)
    return "DOCKIT-" + "".join(chars[:5]) + "-" + "".join(chars[5:])


def permanent_code() -> str:
    """长期激活码（填入公众号自动回复的那个）"""
    return _code("dockit-permanent")


def monthly_code(d: datetime.date | None = None) -> str:
    """月度激活码（MONTHLY_ENABLED 时使用）"""
    d = d or datetime.date.today()
    return _code(f"dockit-monthly-{d.year}-{d.month:02d}")


# ---------------- 校验 ----------------

def _normalize(code: str) -> str:
    """去空格/连字符等分隔符，统一大写"""
    return re.sub(r"[^0-9A-Z]", "", (code or "").upper())


def _variants(norm: str) -> set[str]:
    """用户可能带或不带 DOCKIT 前缀，两种都接受"""
    v = {norm}
    if norm.startswith("DOCKIT"):
        v.add(norm[6:])
    return v


def _valid_code(code: str) -> bool:
    norm = _normalize(code)
    if not norm:
        return False
    accepted = [_normalize(permanent_code())]
    if MONTHLY_ENABLED:
        today = datetime.date.today()
        first = today.replace(day=1)
        last_month = first - datetime.timedelta(days=1)
        accepted += [_normalize(monthly_code(today)), _normalize(monthly_code(last_month))]
    accepted_variants: set[str] = set()
    for a in accepted:
        accepted_variants |= _variants(a)
    return bool(_variants(norm) & accepted_variants)


# ---------------- 机器指纹 ----------------

def _machine_guid() -> str:
    """Windows MachineGuid（系统安装时生成）；失败则用主机名+MAC 兜底"""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Cryptography") as k:
            guid, _ = winreg.QueryValueEx(k, "MachineGuid")
        return str(guid)
    except Exception:
        import uuid
        return f"{platform.node()}|{uuid.getnode()}"


def fingerprint() -> str:
    return hashlib.sha256(("dockit-fp:" + _machine_guid()).encode("utf-8")).hexdigest()[:16]


# ---------------- 激活状态（持久化于 DocKit.ini） ----------------

def activate(code: str) -> bool:
    """校验激活码，通过则写入激活状态（绑定当前机器指纹）"""
    if not _valid_code(code):
        return False
    norm = _normalize(code)
    Config.set("license/activated", True, sync=True)   # 激活数据立即落盘
    Config.set("license/code_hash", hashlib.sha256(norm.encode("utf-8")).hexdigest(), sync=True)
    Config.set("license/fp", fingerprint(), sync=True)
    return True


def is_activated() -> bool:
    """已激活且机器指纹一致（复制配置到其他电脑会因指纹不符而失效）"""
    if not Config.get_bool("license/activated"):
        return False
    if str(Config.get("license/fp", "")) != fingerprint():
        return False
    return bool(str(Config.get("license/code_hash", "")))


def reset() -> None:
    """清除激活状态（测试/更换激活码用）"""
    for k in ("license/activated", "license/code_hash", "license/fp"):
        Config.s().remove(k)
    Config.s().sync()
