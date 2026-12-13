# 把项目发布到 GitHub（手把手版）

本文假设你：**有一台 Windows 电脑、项目文件夹已经在本地、没有发布过仓库**。
照着从上往下做即可，每一步都给了命令和预期结果。

---

## 第 0 步：先做一次「防泄露」检查（最重要）

一定要先确认 `config.json` 不会被传上去。

打开项目文件夹，确认根目录有 `.gitignore`，内容包含：

```gitignore
config.json
*.log
```

再做一次自检：

```powershell
# 在项目根目录执行
Select-String -Path .gitignore -Pattern "config.json"
```

能匹配到就说明第 0 步通过。

> 💡 为什么这么重要：GitHub 上的公开仓库会被爬虫扫描，学号密码一旦推上去，
> 即使你立刻删除，历史提交里依然能翻出来。**必须从一开始就不提交。**

---

## 第 1 步：注册 GitHub 账号

1. 打开 <https://github.com/signup>
2. 填邮箱 → 设密码 → 取用户名（英文/数字，会成为仓库地址的一部分）
3. 邮箱收验证码，验证通过

已有账号跳过。

---

## 第 2 步：安装并配置 Git

### 2.1 安装

到 <https://git-scm.com/download/win> 下载 **64-bit Git for Windows Setup**，
一路默认「下一步」即可。

装完**新开**一个 PowerShell 窗口，验证：

```powershell
git --version
# 预期输出类似：git version 2.45.0.windows.1
```

### 2.2 配置身份

```powershell
git config --global user.name "你的GitHub用户名"
git config --global user.email "你注册GitHub用的邮箱"
```

这两项会写进每次提交记录，**填错会让 GitHub 不认你的贡献**，务必和账号一致。

---

## 第 3 步：在本地初始化仓库

打开 PowerShell，`cd` 到项目文件夹：

```powershell
cd "C:\Users\windows11\Documents\deepseek-harness\default-workspace\AUST-AutoLogin"
```

初始化：

```powershell
git init
```

> Git 2.28+ 默认分支名可能是 `master`，建议统一改成 `main`：
> ```powershell
> git branch -M main
> ```

看一眼当前状态：

```powershell
git status
```

**预期**：红色字列出 `README.md`、`autologin.py` 等文件，**不应该出现 `config.json`**。
如果出现了，说明 `.gitignore` 没生效，先停下来排查。

---

## 第 4 步：第一次提交

```powershell
git add .
git commit -m "feat: AUST 校园网自动登录（Dr.COM）"
```

> 如果提示 `*** Please tell me who you are`，说明第 2.2 步没做，回去补上。

检查一下这次提交里到底有哪些文件：

```powershell
git ls-files
```

逐个确认：**没有 `config.json`、没有 `autologin.log`**。

---

## 第 5 步：在 GitHub 上创建远程仓库

1. 登录 GitHub，右上角 `+` → **New repository**
2. 填写：
   - **Repository name**：`AUST-AutoLogin`
   - **Description**：`安徽理工大学校园网自动登录（Dr.COM），零依赖、掉线自动重连`
   - 可见性：`Public`（公开）或 `Private`（私有，只有自己看得到）
   - **不要**勾选 `Add a README file`、`.gitignore`、`license`——本地已经有了，
     勾了会造成两边历史不一致，push 时会冲突
3. 点 **Create repository**

创建成功后页面会显示一段命令，形如：

```bash
git remote add origin https://github.com/<你的用户名>/AUST-AutoLogin.git
git branch -M main
git push -u origin main
```

---

## 第 6 步：关联远程仓库并推送

回到 PowerShell，在项目目录里执行（把 `<你的用户名>` 换成实际值）：

```powershell
git remote add origin https://github.com/<你的用户名>/AUST-AutoLogin.git
git push -u origin main
```

### 6.1 弹出登录窗口怎么办

会弹出 **Git Credential Manager** 窗口：

- 选 **Sign in with your browser**（用浏览器登录），按提示授权即可，最省事。
- 如果窗口一直不出现或失败，改用 **Personal Access Token**（见 6.2）。

### 6.2 用 Token 登录（推荐，稳定）

GitHub 从 2021 年起**不再支持用密码 push**，只能用 Token。

1. 打开 <https://github.com/settings/tokens>
2. 点 **Generate new token** → **Generate new token (classic)**
3. Note 填 `AUST-AutoLogin push`
4. Expiration 选 `90 days`（够用，到期再生成）
5. 勾选 **`repo`**（整个 repo 组打勾即可）
6. 页面底部 **Generate token**
7. ⚠️ **立刻复制**，这串 `ghp_xxxx` 只显示一次

推送时：

- Username：你的 GitHub 用户名
- Password：粘贴刚才的 Token（**不是**你的 GitHub 密码）

Windows 会把凭据记进「凭据管理器」，下次不用再输。

### 6.3 推送成功的标志

```powershell
git push -u origin main
```

预期输出：

```
Enumerating objects: 14, done.
...
To https://github.com/<你的用户名>/AUST-AutoLogin.git
 * [new branch]      main -> main
branch 'main' set up to track 'origin/main'.
```

刷新 GitHub 页面，能看到 `README.md` 渲染出来，就成功了。

---

## 第 7 步：完善仓库（让别人愿意点 Star）

在 GitHub 仓库页面右上角点 **⚙️ 齿轮**（About 旁的设置）：

- **Description**：一句话说明
- **Topics**：填 `drcom`、`campus-network`、`python`、`autologin`、`aust`
- 勾选 **Releases**（如果发版）

建议再补这些文件（可选但加分）：

| 文件 | 作用 |
| --- | --- |
| `LICENSE` | 已带 MIT |
| `README.md` | 已带 |
| `.gitignore` | 已带 |

---

## 第 8 步：发布一个 Release（可选）

1. 仓库页右侧 **Releases** → **Create a new release**
2. **Choose a tag**：输入 `v1.0.0` → **Create new tag on publish**
3. **Release title**：`v1.0.0 首个可用版本`
4. 描述里写清楚：验证日期、支持的后缀、如何配置
5. 点 **Publish release**

如果需要附带 zip 包：

```powershell
# 在项目上一级目录执行，打包时排除 config.json 和日志
Compress-Archive -Path .\AUST-AutoLogin\* -DestinationPath .\AUST-AutoLogin-v1.0.0.zip -Force
```

然后把这个 zip 拖进 Release 页面的附件区。

> 打包前再确认一次：zip 里**没有** `config.json`。

---

## 第 9 步：以后怎么更新

改完代码后，三连：

```powershell
git add .
git commit -m "fix: 说明这次改了什么"
git push
```

`git push` 之后不用再带 `-u origin main`，因为第 6 步已经建立了追踪关系。

---

## 常见报错对照表

| 报错 | 原因 | 解决 |
| --- | --- | --- |
| `remote: Support for password authentication was removed` | 用了账号密码 | 改用 Token（6.2） |
| `remote: Permission to xxx denied to yyy` | 登录的是别的账号 | 打开「凭据管理器」删掉 github 凭据，重新登录 |
| `! [rejected] main -> main (fetch first)` | 远程有本地没有的提交 | `git pull --rebase origin main` 后再 push |
| `src refspec main does not match any` | 还没提交过 | 先 `git add . && git commit -m "init"` |
| `fatal: not a git repository` | 不在项目目录 | `cd` 到项目根目录 |
| 推送很慢/超时 | 网络问题 | 重试，或配置代理：`git config --global http.proxy http://127.0.0.1:7890` |
| `file is 100.00 MB; this exceeds GitHub's file size limit` | 有大文件 | 用 `.gitignore` 排除，或改用 Git LFS |

---

## ⚠️ 万一已经把密码推上去了

**立刻按顺序做**：

1. **先去改密码**——这是唯一真正有效的补救，假设密码已经泄露。
2. 从当前文件里删掉密码：

   ```powershell
   # 把 config.json 从版本控制中移除（本地文件保留）
   git rm --cached config.json
   git commit -m "chore: 移除泄露的配置"
   git push
   ```

3. 历史提交里仍然有，需要重写历史（会改变所有 commit id）：

   ```powershell
   # 安装 git-filter-repo 后
   pip install git-filter-repo
   git filter-repo --path config.json --invert-paths
   git push --force
   ```

4. 如果仓库是 Public，去 **Settings → Danger Zone** 删库重建更省事。

> 结论：**预防远比补救便宜**。第 0 步的检查不要跳过。

---

## 附：不想用命令行？用 GitHub Desktop

1. 下载 <https://desktop.github.com/>
2. 登录 GitHub 账号
3. `File` → `Add local repository` → 选项目文件夹
4. 左下角填提交说明 → `Commit to main`
5. 右上角 `Publish repository` → 取消勾选 `Keep this code private`（如果要公开）
6. 完成

图形化工具同样遵守 `.gitignore`，所以第 0 步依然有效。
