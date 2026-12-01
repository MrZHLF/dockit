# -*- coding: utf-8 -*-
"""版本检查：支持 GitHub Release 与自定义 JSON 清单两种更新源。

设计要点：
  - 纯逻辑（无 Qt 依赖），便于单元测试
  - 输入统一归一化为 UpdateInfo（版本号 + 下载直链 + 发布页）
  - 错误分类清晰，供 UI 给出可操作的提示，而不是笼统的「检查失败」

支持的更新源写法：
  1) GitHub 仓库页 / releases 页：
       https://github.com/<owner>/<repo>
       https://github.com/<owner>/<repo>/releases
       https://github.com/<owner>/<repo>/releases/latest
     → 自动转 api.github.com 读 latest release，优先挑 .exe 附件
  2) 自定义 JSON 清单：
       {"version": "1.72.0", "download_url": "https://.../DocKit-Setup-1.72.0.exe"}
  3) 纯版本号文本：1.72.0
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

GITHUB_HOSTS = ("github.com", "www.github.com")
UA = "DocKit-UpdateChecker"


class UpdateError(Exception):
    """更新检查失败，message 面向用户可读。"""


@dataclass
class UpdateInfo:
    version: str                 # 远端版本号，已去 v 前缀
    download_url: str = ""       # 安装包直链，可能为空
    release_page: str = ""       # 发布页地址，无直链时给用户手动打开
    notes: str = ""              # 附带的更新说明（GitHub body 截断）


def parse_version(s: str) -> list[int]:
    """把 'v1.72.0' / 'DocKit v1.72' 解析为 [1,72,0]，无法解析返回 []。"""
    if not s:
        return []
    m = re.search(r"(\d+(?:\.\d+)*)", str(s))
    if not m:
        return []
    return [int(x) for x in m.group(1).split(".")]


def is_newer(remote: str, current: str) -> bool:
    """远端版本是否比当前新（缺位补 0 比较，如 1.72 vs 1.72.0 视为相同）。"""
    a, b = parse_version(remote), parse_version(current)
    if not a:
        return False
    n = max(len(a), len(b))
    a += [0] * (n - len(a))
    b += [0] * (n - len(b))
    return a > b


def github_api_url(url: str) -> str | None:
    """若是 GitHub 仓库地址，返回对应 API 地址；否则 None。

    https://github.com/owner/repo[/releases[/latest[/tag]]] → api.github.com/repos/owner/repo/releases/latest
    """
    m = re.match(
        r"^https?://(?:www\.)?github\.com/([^/]+)/([^/?#]+)"
        r"(?:/(?:releases|tags).*)?/?(?:[?#].*)?$",
        url.strip())
    if not m:
        return None
    owner, repo = m.group(1), m.group(2)
    repo = re.sub(r"\.git$", "", repo)
    return f"https://api.github.com/repos/{owner}/{repo}/releases/latest"


def _pick_exe_asset(assets: list[dict]) -> str:
    """从 GitHub release 附件里挑安装包直链：优先 setup/installer，其次任意 .exe。"""
    exes = [a for a in assets if str(a.get("name", "")).lower().endswith(".exe")]
    if not exes:
        return ""
    for kw in ("setup", "install", "installer"):
        for a in exes:
            if kw in str(a.get("name", "")).lower():
                return a.get("browser_download_url", "")
    # 次选：排除明显是便携/调试的，退而取第一个
    return exes[0].get("browser_download_url", "")


def parse_github_release(data: dict) -> UpdateInfo:
    """解析 GitHub releases/latest 的 JSON。"""
    tag = str(data.get("tag_name") or data.get("name") or "").strip()
    if not tag:
        raise UpdateError("GitHub 返回的数据里没有版本号")
    body = str(data.get("body") or "").strip()
    return UpdateInfo(
        version=tag.lstrip("vV"),
        download_url=_pick_exe_asset(data.get("assets") or []),
        release_page=str(data.get("html_url") or ""),
        notes=body[:400],
    )


def parse_manifest(text: str) -> UpdateInfo:
    """解析自定义清单：JSON / 纯版本号。"""
    text = (text or "").strip()
    if not text:
        raise UpdateError("更新源返回了空内容，请检查地址是否正确")
    first = text.splitlines()[0].strip()
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if isinstance(data, dict):
        ver = str(data.get("version") or data.get("tag_name") or "").strip()
        if not ver:
            raise UpdateError("清单 JSON 缺少 version 字段")
        return UpdateInfo(
            version=ver.lstrip("vV"),
            download_url=str(data.get("download_url") or "").strip(),
            release_page=str(data.get("release_page") or "").strip(),
            notes=str(data.get("notes") or "")[:400],
        )
    if isinstance(data, list) and data:
        return parse_manifest(json.dumps(data[0]))
    # 纯文本版本号
    if not parse_version(first):
        raise UpdateError("更新源内容无法识别（既不是 JSON 清单也不是版本号）")
    return UpdateInfo(version=first.lstrip("vV"))


def fetch_update_info(url: str, timeout: int = 10) -> UpdateInfo:
    """读取更新源并返回 UpdateInfo。失败抛 UpdateError（消息可直接展示）。"""
    import requests

    url = (url or "").strip()
    if not url:
        raise UpdateError("未配置更新源")

    gh = github_api_url(url)
    target = gh or url
    headers = {"User-Agent": UA, "Accept": "application/vnd.github+json"}

    try:
        r = requests.get(target, timeout=timeout, headers=headers)
    except requests.exceptions.Timeout:
        raise UpdateError("连接超时，请检查网络或代理设置")
    except requests.exceptions.SSLError:
        raise UpdateError("HTTPS 证书校验失败，请检查网络环境")
    except requests.exceptions.ConnectionError:
        raise UpdateError("网络连接失败，请检查网络或代理设置")
    except Exception as e:                      # 兜底，避免裸异常泄漏
        raise UpdateError(f"请求失败：{type(e).__name__}")

    if r.status_code == 404:
        if gh:
            raise UpdateError("未找到该 GitHub 仓库的 Release，请先发布一个 Release")
        raise UpdateError("更新源地址不存在（404），请检查是否填错")
    if r.status_code == 403:
        raise UpdateError("GitHub 访问被拒绝（可能是请求过于频繁），请稍后再试")
    if r.status_code != 200:
        raise UpdateError(f"更新源返回异常状态码 {r.status_code}")

    if gh:
        try:
            data = r.json()
        except Exception:
            raise UpdateError("GitHub 返回内容解析失败")
        if not isinstance(data, dict):
            raise UpdateError("GitHub 返回格式异常")
        if "assets" not in data and "tag_name" not in data:
            # 常见情况：仓库还没有任何 release，API 返回 message
            msg = str(data.get("message") or "")
            if "not found" in msg.lower():
                raise UpdateError("该仓库还没有发布 Release")
            raise UpdateError("GitHub 返回内容不是 Release 数据")
        return parse_github_release(data)

    return parse_manifest(r.text)
