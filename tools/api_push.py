# -*- coding: utf-8 -*-
"""通过 GitHub Git Data API 推送本地快照（绕开 git 协议被代理阻断的问题）。

做法：blobs → tree → commit → 更新 ref，四步走，等价于一次 push。
适合本机 git push 被代理拦截（502 / Empty reply）时使用。
"""
from __future__ import annotations

import base64
import subprocess
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"
OWNER = "MrZHLF"
REPO = "dockit"
BRANCH = "main"
MESSAGE = """文档百宝箱 v1.71.0 源码首发

- 50 个离线工具：文档转换、图片处理、文本工具、教学辅助、效率工具、开发调试
- 本地激活（引流锁）与 GitHub Release 自动更新
- 全量自测 399 项通过，打包版引擎自检 23/23"""


def main(token: str):
    h = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "DocKit-Publisher",
    }
    base = f"{API}/repos/{OWNER}/{REPO}"

    # 列出要上传的文件（用 git ls-files 拿已 track 的，保证与 .gitignore 一致）
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT,
        capture_output=True, check=True).stdout
    files = [f for f in out.decode("utf-8").split("\0") if f]
    print(f"待上传 {len(files)} 个文件")

    # 1) 逐个建 blob
    tree = []
    failed = []
    for i, rel in enumerate(files, 1):
        p = ROOT / rel
        if not p.is_file():
            continue
        try:
            data = p.read_bytes()
            r = requests.post(f"{base}/git/blobs", headers=h, timeout=60,
                              json={"content": base64.b64encode(data).decode(),
                                    "encoding": "base64"})
            if r.status_code not in (200, 201):
                failed.append((rel, r.status_code, r.text[:100]))
                continue
            tree.append({"path": rel, "mode": "100644", "type": "blob",
                         "sha": r.json()["sha"]})
        except Exception as e:
            failed.append((rel, "ERR", str(e)[:100]))
        if i % 50 == 0 or i == len(files):
            print(f"  已上传 {i}/{len(files)}，成功 {len(tree)}，失败 {len(failed)}")

    if failed:
        print(f"\n⚠ {len(failed)} 个文件失败：")
        for f in failed[:10]:
            print("   ", f)
    if not tree:
        print("没有任何文件上传成功，终止")
        return 1

    # 2) 建 tree
    print("\n创建 tree…")
    r = requests.post(f"{base}/git/trees", headers=h, timeout=120,
                      json={"tree": tree})
    if r.status_code not in (200, 201):
        print("  失败:", r.status_code, r.text[:200])
        return 1
    tree_sha = r.json()["sha"]
    print("  tree:", tree_sha)

    # 3) 建 commit（若已有分支则带 parent）
    print("创建 commit…")
    parents = []
    r = requests.get(f"{base}/git/ref/heads/{BRANCH}", headers=h, timeout=30)
    if r.status_code == 200:
        parents = [r.json()["object"]["sha"]]
        print("  已有分支，父提交:", parents[0][:8])
    payload = {"message": MESSAGE, "tree": tree_sha}
    if parents:
        payload["parents"] = parents
    r = requests.post(f"{base}/git/commits", headers=h, timeout=60, json=payload)
    if r.status_code not in (200, 201):
        print("  失败:", r.status_code, r.text[:200])
        return 1
    commit_sha = r.json()["sha"]
    print("  commit:", commit_sha)

    # 4) 更新/创建分支引用
    print("更新分支…")
    if parents:
        r = requests.patch(f"{base}/git/refs/heads/{BRANCH}", headers=h, timeout=30,
                           json={"sha": commit_sha, "force": True})
    else:
        r = requests.post(f"{base}/git/refs", headers=h, timeout=30,
                          json={"ref": f"refs/heads/{BRANCH}", "sha": commit_sha})
    if r.status_code not in (200, 201):
        print("  失败:", r.status_code, r.text[:200])
        return 1
    print("  分支已更新")

    print(f"\n完成：https://github.com/{OWNER}/{REPO}/tree/{BRANCH}")
    return 0


if __name__ == "__main__":
    tk = sys.argv[1] if len(sys.argv) > 1 else ""
    if not tk:
        print("用法: python tools/api_push.py <token>")
        sys.exit(1)
    sys.exit(main(tk))
