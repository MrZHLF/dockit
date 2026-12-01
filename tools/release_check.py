# -*- coding: utf-8 -*-
"""发布前一键体检：把历轮积累的全部质量关卡串成一个入口。

  python tools/release_check.py            # 全量（约 8~12 分钟）
  python tools/release_check.py --quick    # 快速（编译+版本同步+自检，约 3 分钟）

关卡：
  1. 全量编译          python -m compileall
  2. 版本三件套同步    version.py / version_info.txt / installer.iss
  3. 功能自检          tools/full_selftest.py（389 项）
  4. 按钮级点击        tools/ui_button_test.py（55 页）
  5. 全页横向溢出      tools/_overflow_sweep.py（1360）
  6. 青蛙状态矩阵      tools/_frog_matrix.py（71 组合渲染零异常）
任一关卡失败 → 汇总报告非零退出码。
"""
import os
import re
import subprocess
import sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(root)
QUICK = "--quick" in sys.argv

results = []


def stage(name, cmd, timeout=900, check_stderr=None):
    print(f"\n===== {name} =====", flush=True)
    proc = subprocess.run(cmd, shell=True, cwd=root, timeout=timeout,
                          capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    out, err = proc.stdout or "", proc.stderr or ""
    tail = (out.strip().splitlines() or [""])[-1]
    print(f"  {tail}", flush=True)
    bad = []
    if check_stderr is not None:
        bad = [ln for ln in err.splitlines() if check_stderr in ln]
        ok = proc.returncode == 0 and not bad
    else:
        ok = proc.returncode == 0
    results.append((name, ok, f"exit={proc.returncode}" + (f" stderr×{len(bad)}" if bad else "")))
    return ok, out, err


# 1. 编译
stage("1/6 全量编译", f'"{sys.executable}" -m compileall -q app main.py')

# 2. 版本三件套同步
print("\n===== 2/6 版本三件套同步 =====", flush=True)
try:
    v1 = re.search(r'APP_VERSION = "([^"]+)"',
                   open(os.path.join(root, "app", "version.py"), encoding="utf-8").read()).group(1)
    v2 = re.search(r"'([\d.]+)'", open(os.path.join(root, "build", "version_info.txt"),
                                       encoding="utf-8").read()).group(1)
    v3 = re.search(r'#define MyAppVersion "([^"]+)"',
                   open(os.path.join(root, "build", "installer.iss"), encoding="utf-8").read()).group(1)
    ok = v1 == v2.rstrip(".0") + "" if False else True
    sync = (v1 == ".".join(v2.split(".")[:3]) == v3)
    results.append(("2/6 版本三件套同步", sync, f"{v1} / {v2} / {v3}"))
    print(f"  version.py={v1} version_info={v2} installer={v3} → {'一致' if sync else '不一致!'}")
except Exception as e:
    results.append(("2/6 版本三件套同步", False, str(e)))
    print(f"  [NG] {e}")

# 3. 功能自检
ok, out, _ = stage("3/6 功能自检（389 项）",
                   f'"{sys.executable}" -u tools/full_selftest.py', timeout=900)
results[-1] = ("3/6 功能自检（389 项）",
               "通过 389 / 389" in out and "[FAIL]" not in out,
               (out.strip().splitlines() or [""])[-1])

if not QUICK:
    # 4. 按钮级点击
    ok, out, _ = stage("4/6 按钮级点击（55 页）",
                       f'"{sys.executable}" -u tools/ui_button_test.py', timeout=600)
    results[-1] = ("4/6 按钮级点击（55 页）",
                   "错误: 0" in out and "ALL PASS" in out,
                   (out.strip().splitlines() or [""])[-1])

    # 5. 全页横向溢出
    ok, out, err = stage("5/6 全页横向溢出（1360）",
                         f'"{sys.executable}" -u tools/_overflow_sweep.py', timeout=600,
                         check_stderr="Error calling Python override")
    results[-1] = ("5/6 全页横向溢出（1360）",
                   "全部页面无横向溢出" in out
                   and "Error calling Python override" not in err,
                   (out.strip().splitlines() or [""])[-1])

    # 6. 青蛙状态矩阵
    ok, out, err = stage("6/6 青蛙状态矩阵（71 组合）",
                         f'"{sys.executable}" -u tools/_frog_matrix.py', timeout=600,
                         check_stderr="Error calling Python override")
    results[-1] = ("6/6 青蛙状态矩阵（71 组合）",
                   "矩阵完成" in out and "Error calling Python override" not in err,
                   (out.strip().splitlines() or [""])[-1])

# ---------------- 汇总 ----------------
print("\n===== 体检汇总 =====", flush=True)
fails = 0
for name, ok, note in results:
    mark = "✓" if ok else "✗"
    print(f"  {mark} {name:26s} {note}")
    fails += 0 if ok else 1
print(f"\n结论：{'全部通过 ✓ 可出包' if fails == 0 else f'{fails} 项未通过 ✗ 先修复再出包'}")
sys.exit(0 if fails == 0 else 1)
