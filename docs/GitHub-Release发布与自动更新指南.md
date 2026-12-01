# GitHub Release 发布与自动更新配置指南

> 目标：把安装包发到 GitHub，让用户能下载，并让软件里的「检查更新」自动发现新版本。
> 适用版本：DocKit 1.71.0+ ｜ 更新：2026-12-01

---

## 一、这件事能省掉什么

配好之后：
- **下载**：GitHub Release 页面直接给用户下载链接（免费、无广告、永不过期）
- **自动更新**：软件点「检查更新」自动读 GitHub 最新版本，发现新版直接下载安装
- **不用服务器**：GitHub 就是你的文件托管，免费额度对个人软件完全够用

> **前提**：国内访问 GitHub 速度不稳定。**下载**可能偏慢，但**检查更新**只是读几 KB 的接口数据，速度没问题（实测 0.7 秒）。如果用户下载慢，可以在公众号里同时提供网盘链接作为备用。

---

## 二、第一步：创建 GitHub 仓库

1. 打开 https://github.com 注册/登录账号
2. 右上角 `+` → **New repository**
3. 填写：
   - **Repository name**：`dockit`（或你喜欢的名字，比如 `doc-toolbox`）
   - **Description**：`文档百宝箱 - 离线文档转换与效率工具箱`（可选）
   - 选择 **Public**（公开）—— 私有仓库的 Release 需要鉴权，自动更新会失败
   - **不要**勾选 "Add a README file"（我们后面自己传）
4. 点 **Create repository**

创建成功后，你的仓库地址是：
```
https://github.com/你的用户名/dockit
```

**把这个地址记下来，后面要用。**

---

## 三、第二步：发布第一个 Release

> **如果网页上「Publish release」按钮点不动**，直接跳到 [第三节附录：用脚本发布](#三附录用脚本发布推荐网页按钮点不动时用) —— 一条命令搞定，比在网页上反复试更快。

1. 进入你的仓库页面
2. 右侧栏找到 **Releases** → 点 **Create a new release**
   （或直接访问 `https://github.com/你的用户名/dockit/releases/new`）
3. 填写：
   - **Choose a tag**：输入 `v1.71.0`，点 **Create new tag on publish**
   - **Release title**：`文档百宝箱 v1.71.0`
   - **Describe this release**：把更新说明粘进去（可以复制 README 里 v1.71.0 那一段）
4. **上传安装包**：把 `release/DocKit-Setup-1.71.0.exe` 拖到 "Attach binaries" 区域
   - 文件 173MB，上传需要几分钟
   - 可选：一并上传 `DocKit-v1.71.0-portable.zip`
5. 点 **Publish release**

> **关键点**：附件文件名里**必须包含 `.exe`**。软件的自动更新会优先挑名字里带 `setup`/`install` 的 exe 附件。

### 三、附录：用脚本发布（推荐，网页按钮点不动时用）

网页界面偶尔会卡住「Publish release」按钮（Tag 没真正创建、标题为空、浏览器插件拦截都可能导致）。这时用脚本更省事：

**第一步：生成 Token**

浏览器打开（已登录状态）：

```
https://github.com/settings/tokens/new
```

或手动点：右上角头像 → **Settings** → 左侧导航**拉到最底部** → **Developer settings** → **Personal access tokens** → **Tokens (classic)** → 右上角 **Generate new token ▾** → **Generate new token (classic)**

填写：

| 字段 | 填什么 |
|---|---|
| Note | `dockit-release-upload` |
| Expiration | **30 days**（不建议选 No expiration） |
| Select scopes | **只勾 `repo`**，其余都不要勾 |

点底部 **Generate token**，复制 `ghp_` 开头的那串字符串（**只显示一次**）。

**第二步：运行脚本**

在本机终端（不是网页）执行：

```bash
cd "E:/个人资料/AI工具/文档转换"
D:/webtools/python/python.exe tools/publish_release.py
```

按提示依次输入：

1. 仓库：`你的用户名/dockit`
2. Tag：`v1.71.0`（要大于当前版本才提示更新）
3. 标题：直接回车用默认
4. 安装包路径：直接回车（自动选 `release/` 下最新的 Setup）
5. Token：粘贴后回车（**输入时不显示**，这是正常的）

脚本会依次：校验 Token → 创建 Release → 上传 173MB 安装包 → 校验自动更新接口，最后告诉你「设置 → 更新源」该填什么。

**安全说明**：
- Token 只在内存里用，不写任何文件
- 输入走 `getpass`，不显示也不进 shell 历史
- **用完立刻去** https://github.com/settings/tokens **撤销这个 Token**

**如果上传中途失败**：Release 已经建好了，直接重跑脚本，它会自动复用并替换附件，不用手动清理。

---

## 四、第三步：在软件里配置

1. 打开「文档百宝箱」→ **设置** → 找到 **更新源**
2. 填入你的仓库地址（**不用填 API 地址，直接填网页地址就行**）：
   ```
   https://github.com/你的用户名/dockit
   ```
3. 关掉设置页（自动保存）
4. 打开 **关于** → 点 **检查更新**

**预期结果**：
- 当前是最新版 → 提示「已是最新版本（v1.71.0）」
- 有更新 → 提示「发现新版本 vX.X.X！」，弹窗询问是否下载安装

> 程序会自动把 `https://github.com/用户名/仓库名` 转成 API 地址去读 latest release，你不用手动拼 `api.github.com`。

---

## 五、以后发新版本的流程

每次发版重复这几步即可：

1. 本地打包出新安装包 `DocKit-Setup-1.72.0.exe`
2. GitHub 仓库 → Releases → **Draft a new release**
3. Tag 填 `v1.72.0`（**必须比上次大**，否则不会提示更新）
4. 上传新的 `.exe` 附件
5. Publish release

老用户打开软件点「检查更新」，就会看到新版本。**旧 Release 保留不删**，方便出问题时回退。

---

## 六、常见问题

| 现象 | 原因 | 解决 |
|---|---|---|
| 提示「未配置更新源」 | 设置里没填地址 | 设置 → 更新源，填仓库地址 |
| 提示「未找到该 GitHub 仓库的 Release」 | 仓库建了但没发布 Release | 按第三节发布一个 |
| 提示「该仓库还没有发布 Release」 | 同上 | 同上 |
| 提示「GitHub 访问被拒绝」 | 请求过于频繁（GitHub 限流） | 等几分钟再试 |
| 提示「网络连接失败」 | 网络/代理问题 | 检查网络，或换时间再试 |
| 提示已是最新，但明明发了新版 | Tag 没比当前版本大 | 检查 tag 如 `v1.72.0` 是否大于 `1.71.0` |
| 下载很慢或失败 | 国内访问 GitHub 慢 | 用公众号里的网盘链接手动下载 |

---

## 七、当前状态

**已完成（2026-12-01）**：

| 项 | 状态 |
|---|---|
| 仓库 | `https://github.com/MrZHLF/dockit`（公开） |
| 源码推送 | 236 个文件已推送至 `main` 分支 |
| Release | `v1.71.0` 已发布，附件 `DocKit-Setup-1.71.0.exe`（172.4MB） |
| 发布页 | https://github.com/MrZHLF/dockit/releases/tag/v1.71.0 |
| 更新源配置 | 已写入 `https://github.com/MrZHLF/dockit`，实测提示「已是最新版本」 |
| 自动更新接口 | 已验证可正确读到版本号与 exe 直链 |

**踩过的坑（重要）**：

1. **仓库为空时 Release 永远发不出去**。GitHub 的 Release 必须挂在一个 commit 上；如果仓库没有任何提交（`Git Repository is empty`），草稿 Release 的「Publish release」按钮会一直灰着。**先推代码，再发 Release。**
2. **`git push` 可能被代理阻断**（报 `Empty reply from server` 或 `CONNECT tunnel failed, response 502`）。此时用 `tools/api_push.py` 走 GitHub Git Data API 推送，绕开 git 协议：
   ```bash
   D:/webtools/python/python.exe tools/api_push.py <你的token>
   ```
3. **Windows 保留设备名 `nul` 无法删除**。项目根目录若出现名为 `nul` 的文件（误创建），常规 `rm`、`Remove-Item`、`File.Delete` 都会失败。已在 `.gitignore` 中忽略它，Git 就不会再报 `short read while indexing nul`。

---

## 九、附：如果以后想用自定义 JSON 清单

不想用 GitHub，也可以自己托管一个 JSON 文件（放 OSS、又拍云、任何能给直链的地方）：

```json
{
  "version": "1.72.0",
  "download_url": "https://your-domain.com/DocKit-Setup-1.72.0.exe"
}
```

更新源填这个 JSON 的直链即可。**注意**：必须是能直接返回 JSON 的直链，网盘分享链接不行（会返回网页）。
