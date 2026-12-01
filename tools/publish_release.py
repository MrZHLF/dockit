# -*- coding: utf-8 -*-
"""通过 GitHub API 发布 Release 并上传安装包（绕开网页界面）。

用法（在本机终端运行，token 不会外传）：

    D:\\webtools\\python\\python.exe tools\\publish_release.py

脚本会依次询问：
    - 仓库（owner/repo）
    - Tag（默认 v1.71.0）
    - Token（输入时不回显，避免留在终端历史里）
    - 要上传的文件（默认自动找 release/ 下最新安装包）

安全说明：
    - Token 只在本进程内存中使用，不写入任何文件
    - 输入走 getpass，不会显示在屏幕上也尽量不留 shell 历史
    - 用完建议到 https://github.com/settings/tokens 立即 Revoke
"""
from __future__ import annotations

import getpass
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"
UPLOAD = "https://uploads.github.com"

REPO = "dockit"
# 发布说明模板
NOTES = """## 文档百宝箱 {tag}

离线文档转换与效率工具箱，50 个工具全部本地运行、不上传文件。

### 本版要点
- 重绘应用图标，桌面与安装包图标更清晰
- 修复「检查更新」：支持直接填 GitHub 仓库地址，错误提示细化
- 决策转盘重构：指针指向扇区与结果严格一致，文字不再随盘旋转
- 隐藏「视频剪辑」入口（功能代码保留，可随时恢复）

### 安装
下载下方 `DocKit-Setup-*.exe`，双击安装即可。首次打开需关注公众号「周郎画字」发「激活」获取激活码。
"""


def ask(prompt: str, default: str = "") -> str:
    tip = f" [{default}]" if default else ""
    v = input(f"{prompt}{tip}: ").strip()
    return v or default


def classify_upload_error(status: int, text: str) -> str:
    """把上传失败翻译成可操作的中文提示。"""
    t = (text or "").lower()
    if status == 401:
        return "Token 无效或已过期，请重新生成（注意复制完整，不要漏字符）"
    if status == 403:
        if "rate limit" in t:
            return "触发 GitHub 限流，等几分钟再试"
        return "没有权限。请确认 Token 勾选了 repo 权限，且你是该仓库的 Owner/Collaborator"
    if status == 404:
        return "仓库不存在，或 Token 无权访问（私有仓库需要 repo 权限）"
    if status == 422:
        if "already_exists" in t:
            return "同名的 Release 或附件已存在，请先删除旧的再传"
        return "参数不合法（常见：tag 已存在但格式异常，或文件名为空）"
    if status == 413:
        return "文件超过 GitHub 单文件 2GB 上限"
    return f"HTTP {status}"


def main():
    print("=" * 58)
    print("  DocKit Release 发布工具")
    print("=" * 58)

    default_repo = Path(ROOT).name
    repo_in = ask("仓库（格式 用户名/仓库名，如 zhoulang/dockit）")
    if "/" not in repo_in:
        print("仓库格式应为 用户名/仓库名，例如 zhoulang/dockit")
        return 1
    owner, repo = repo_in.split("/", 1)

    tag = ask("Tag（建议 v 开头，需大于当前版本 1.71.0）", "v1.71.0")
    title = ask("Release 标题", f"文档百宝箱 {tag}")

    # 找安装包
    rel_dir = ROOT / "release"
    exes = sorted(rel_dir.glob("DocKit-Setup-*.exe"),
                  key=lambda p: p.stat().st_mtime, reverse=True)
    if not exes:
        print(f"在 {rel_dir} 下没找到 DocKit-Setup-*.exe，请先打包")
        return 1
    default_asset = str(exes[0])
    asset_path = Path(ask("要上传的安装包路径", default_asset))
    if not asset_path.exists():
        print(f"文件不存在: {asset_path}")
        return 1
    size_mb = asset_path.stat().st_size / 1024 / 1024
    print(f"待上传: {asset_path.name}  {size_mb:.1f} MB")

    print("\n请粘贴 Token（输入时不显示，粘贴后直接回车）：")
    token = getpass.getpass("Token: ").strip()
    if not token:
        print("Token 为空，已取消")
        return 1
    if not token.startswith(("ghp_", "github_pat_")):
        print("提醒：Token 通常以 ghp_ 或 github_pat_ 开头，请确认没复制错")
        if ask("仍要继续？(y/N)", "N").lower() != "y":
            return 1

    import requests
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "DocKit-Release-Publisher",
    }

    # 1) 校验身份 + 仓库
    print("\n[1/4] 校验 Token 与仓库…")
    r = requests.get(f"{API}/user", headers=headers, timeout=20)
    if r.status_code != 200:
        print("  失败:", classify_upload_error(r.status_code, r.text))
        return 1
    print("  已登录:", r.json().get("login"))

    r = requests.get(f"{API}/repos/{owner}/{repo}", headers=headers, timeout=20)
    if r.status_code != 200:
        print("  仓库访问失败:", classify_upload_error(r.status_code, r.text))
        return 1
    repo_info = r.json()
    private = repo_info.get("private")
    print(f"  仓库: {repo_info['full_name']}  可见性: {'私有' if private else '公开'}")
    if private:
        print("  ⚠ 私有仓库的 Release 无法被软件匿名读取，自动更新会失败。")
        if ask("  仍要继续？(y/N)", "N").lower() != "y":
            return 1

    # 2) 建 Release（已存在则复用并清空旧附件）
    print("\n[2/4] 创建 Release…")
    payload = {
        "tag_name": tag,
        "name": title,
        "body": NOTES.format(tag=tag),
        "draft": False,
        "prerelease": False,
    }
    r = requests.post(f"{API}/repos/{owner}/{repo}/releases",
                      headers=headers, json=payload, timeout=30)
    if r.status_code in (200, 201):
        rel = r.json()
        print("  已创建:", rel.get("html_url"))
    elif r.status_code == 422 and "already_exists" in r.text.lower():
        print("  该 tag 已存在 Release，改为复用并替换附件")
        r2 = requests.get(f"{API}/repos/{owner}/{repo}/releases/tags/{tag}",
                          headers=headers, timeout=20)
        if r2.status_code != 200:
            print("  查询已有 Release 失败:", classify_upload_error(r2.status_code, r2.text))
            return 1
        rel = r2.json()
        for a in rel.get("assets") or []:
            print("  删除旧附件:", a.get("name"))
            requests.delete(a.get("url"), headers=headers, timeout=30)
    else:
        print("  创建失败:", classify_upload_error(r.status_code, r.text))
        return 1

    rel_id = rel["id"]

    # 3) 上传附件（大文件用流式，避免一次性读进内存）
    print(f"\n[3/4] 上传附件 {asset_path.name}（{size_mb:.1f} MB，请耐心等待）…")
    up_headers = dict(headers)
    up_headers["Content-Type"] = "application/octet-stream"
    url = f"{UPLOAD}/repos/{owner}/{repo}/releases/{rel_id}/assets"
    with open(asset_path, "rb") as f:
        f.seek(0, os.SEEK_END)
        total = f.tell()
        f.seek(0)
        up_headers["Content-Length"] = str(total)
        r = requests.post(url, headers=up_headers, params={"name": asset_path.name},
                          data=f, timeout=(30, 3600))
    if r.status_code not in (200, 201):
        print("  上传失败:", classify_upload_error(r.status_code, r.text))
        print("  提示：Release 已创建成功，可稍后重跑本脚本，它会复用并替换附件")
        return 1
    asset = r.json()
    print("  上传成功:", asset.get("browser_download_url"))

    # 4) 最终校验：模拟客户端读取
    print("\n[4/4] 校验自动更新接口…")
    r = requests.get(f"{API}/repos/{owner}/{repo}/releases/latest",
                     headers={"Accept": "application/vnd.github+json",
                              "User-Agent": "DocKit-UpdateChecker"},
                     timeout=20)
    if r.status_code == 200:
        d = r.json()
        print("  latest tag:", d.get("tag_name"))
        exe_names = [a["name"] for a in (d.get("assets") or [])
                     if a["name"].lower().endswith(".exe")]
        print("  可被识别的安装包:", exe_names or "无（客户端将提示手动下载）")
    else:
        print("  latest 接口读取失败:", r.status_code)

    print("\n" + "=" * 58)
    print("完成。软件「设置 → 更新源」填：")
    print(f"  https://github.com/{owner}/{repo}")
    print("=" * 58)
    print("\n安全提醒：请到 https://github.com/settings/tokens 撤销本次 Token")
    return 0


if __name__ == "__main__":
    sys.exit(main())
