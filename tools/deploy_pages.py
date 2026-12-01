# -*- coding: utf-8 -*-
"""把本地 site/ 目录发布到 Android 的 gh-pages 分支（GitHub Pages 静态托管）。

用 Contents API 逐文件上传：对少量静态文件（HTML + 几张图）是最省事的做法，
不需要处理 tree/commit/ref，也不受 git push 被代理阻断的影响。

用法：
    D:/webtools/python/python.exe tools/deploy_pages.py <token>
"""
from __future__ import annotations

import base64
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
API = "https://api.github.com"
OWNER = "MrZHLF"
REPO = "dockit"
BRANCH = "gh-pages"
MESSAGE = "发布官网下载页"


def main(token: str):
    if not SITE.exists():
        print(f"site 目录不存在: {SITE}")
        return 1

    h = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "DocKit-Deployer",
    }
    base = f"{API}/repos/{OWNER}/{REPO}"

    # 1) 确保 gh-pages 分支存在（基于 main 的最新提交建一个空分支）
    print("[1/3] 准备 gh-pages 分支…")
    r = requests.get(f"{base}/git/ref/heads/{BRANCH}", headers=h, timeout=20)
    if r.status_code == 200:
        print("  分支已存在，直接覆盖文件")
    else:
        r = requests.get(f"{base}/git/ref/heads/main", headers=h, timeout=20)
        if r.status_code != 200:
            print("  读取 main 分支失败:", r.status_code, r.text[:150])
            return 1
        main_sha = r.json()["object"]["sha"]
        r = requests.post(f"{base}/git/refs", headers=h, timeout=30,
                          json={"ref": f"refs/heads/{BRANCH}", "sha": main_sha})
        if r.status_code not in (200, 201):
            print("  创建分支失败:", r.status_code, r.text[:150])
            return 1
        print("  已创建 gh-pages 分支")

    # 2) 逐个上传文件
    print("[2/3] 上传页面文件…")
    files = sorted(p for p in SITE.rglob("*") if p.is_file())
    ok, fail = 0, []
    for p in files:
        rel = p.relative_to(SITE).as_posix()
        content = base64.b64encode(p.read_bytes()).decode()
        url = f"{base}/contents/{rel}"
        # 若文件已存在需带 sha 才能更新
        sha = None
        rg = requests.get(url, headers=h, params={"ref": BRANCH}, timeout=20)
        if rg.status_code == 200:
            sha = rg.json().get("sha")
        payload = {"message": MESSAGE, "content": content, "branch": BRANCH}
        if sha:
            payload["sha"] = sha
        r = requests.put(url, headers=h, timeout=60, json=payload)
        if r.status_code in (200, 201):
            ok += 1
            print(f"  ✓ {rel}  ({p.stat().st_size // 1024} KB)")
        else:
            fail.append((rel, r.status_code, r.text[:120]))
            print(f"  ✗ {rel}  {r.status_code}")

    if fail:
        print(f"\n{len(fail)} 个文件失败：")
        for f in fail:
            print("   ", f)
    if not ok:
        return 1
    print(f"  成功 {ok}/{len(files)}")

    # 3) 开启 Pages（幂等：已开启会返回 409，忽略即可）
    print("[3/3] 开启 GitHub Pages…")
    r = requests.get(f"{base}/pages", headers=h, timeout=20)
    if r.status_code == 200:
        print("  Pages 已开启:", r.json().get("html_url"))
    else:
        r = requests.post(f"{base}/pages", headers=h, timeout=30,
                          json={"source": {"branch": BRANCH, "path": "/"}})
        if r.status_code in (200, 201):
            print("  已开启:", r.json().get("html_url"))
        elif r.status_code == 409:
            print("  Pages 已存在（409），无需重复开启")
        else:
            print("  开启失败:", r.status_code, r.text[:200])
            print("  可手动开启: https://github.com/%s/%s/settings/pages" % (OWNER, REPO))

    print(f"\n完成。约 1-2 分钟后访问：")
    print(f"  https://{OWNER.lower()}.github.io/{REPO}/")
    return 0


if __name__ == "__main__":
    tk = sys.argv[1] if len(sys.argv) > 1 else ""
    if not tk:
        print("用法: python tools/deploy_pages.py <token>")
        sys.exit(1)
    sys.exit(main(tk))
