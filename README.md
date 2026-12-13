# AUST 校园网自动登录（Dr.COM）

安徽理工大学校园网自动登录工具。**零第三方依赖**，一个文件，双击即用。

> 本项目参考并重写了 [nyakang/AutoLogin](https://github.com/nyakang/AutoLogin)（Lite 版）。
> 原项目 2024 年 9 月后未再更新，本仓库在 2026-12-13 对认证网关做了重新验证，
> 修正了原脚本的若干缺陷。协议本身仍然可用，具体见下方「可用性验证」。

---

## 一、可用性验证（2026-12-13 实测）

| 检查项 | 结果 |
| --- | --- |
| 认证网关 `10.255.0.19:80` | ✅ 可达 |
| 服务器标识 | `Server: DrcomServer1.0`，门户版本 `4.3` |
| 登录接口 `/drcom/login` | ✅ HTTP 200，返回 JSONP |
| 参数 `DDDDD` / `upass` / `0MKKey=123456` | ✅ 仍被接受 |
| 假账号探测返回 | `dr1003({"result":0,...,"msga":"Rad:userid error1"})` |
| 空账号探测返回 | `Error code: 203 Bad request(2)` |

两相对比很关键：**参数为空时服务器报的是「请求格式错误」，参数填齐时服务器返回的是
RADIUS 的认证回执**。这说明 `DDDDD` / `upass` / `0MKKey` 这套参数当前依然被网关正确
解析、并真正送进了认证流程——既不是接口废弃，也不是参数被忽略。

`Rad:userid error1` 是 RADIUS 的「用户不存在」回执。因此结论是：**Dr.COM 协议仍可用，
老脚本的接口没有失效，但脚本本身有几处问题需要修**。

自己复现（PowerShell，把学号换成一个不存在的即可，不会影响你已在线账号）：

```powershell
(Invoke-WebRequest "http://10.255.0.19/drcom/login?callback=dr1003&DDDDD=0000000000@cmcc&upass=x&0MKKey=123456").Content
```

> ⚠️ 本工具无法替你验证「你的密码是否正确」——那需要你本人实际登录一次。
> 建议先运行 `python autologin.py --once` 看一眼日志。

---

## 二、老脚本的问题 & 本项目的修法

| # | 原脚本问题 | 本项目的处理 |
| --- | --- | --- |
| 1 | 学号密码硬编码在 `AutoLoginLite.py` 里，一推送 GitHub 就泄露 | 挪到 `config.json`，并在 `.gitignore` 中排除 |
| 2 | 依赖 `requests`，要先 `pip install` | 改用标准库 `urllib`，**零依赖** |
| 3 | 无论成败都返回「自动登陆成功」，出问题完全看不出来 | 解析 JSONP，只有 `result == 1` 才算成功 |
| 4 | 裸 `except:` 吞掉所有异常 | 分类捕获，并把服务器原文翻译成人话 |
| 5 | 不判断是否已在线，重复登录可能把自己踢下线 | 先检测，同账号在线就跳过 |
| 6 | 用 `ifconfig.me` 查公网 IP，国内经常超时 | 不再依赖外部 IP 服务 |
| 7 | 主循环逻辑写反了，实际只登录一次 | 守护模式，掉线自动重连 + 指数退避 |
| 8 | 没有日志，出问题只能猜 | 控制台 + 轮转日志 `autologin.log` |
| 9 | 没有开机自启方案 | 提供 `scripts/install_autostart.ps1` |

---

## 三、快速开始

### 1. 安装 Python

到 <https://www.python.org/downloads/> 下载安装 **Python 3.8 或更高版本**，
安装时**务必勾选** `Add Python to PATH`。

验证：打开 cmd 输入 `python --version`，能显示版本号即可。

### 2. 下载本项目

用 Git：

```bash
git clone https://github.com/<你的用户名>/AUST-AutoLogin.git
cd AUST-AutoLogin
```

或者直接点 GitHub 页面右上角 `Code` → `Download ZIP`，解压。

### 3. 填写账号

把 `config.example.json` 复制一份，改名为 `config.json`，然后编辑：

```json
{
  "account": "你的学号",
  "password": "你的密码",
  "suffix": "cmcc"
}
```

`account` 只填学号，不用带 `@`。`suffix` 是运营商：

| 后缀 | 含义 |
| --- | --- |
| `cmcc` | 校园移动 |
| `telecom` | 校园电信 |
| `unicom` | 校园联通 |
| `campus` | 校园网（部分楼栋） |
| 留空 | 账号本身带 `@xxx` 时使用 |

不确定是哪个？看你平时登录时输入的是 `学号@cmcc` 还是 `学号@telecom`，
把 `@` 后面那段填进去即可。

### 4. 运行

双击 `run.bat` 即可（首次会自动生成配置并打开记事本）。

或者用命令行：

```bash
python autologin.py          # 守护模式：掉线自动重连
python autologin.py --once   # 只登录一次
python autologin.py --check  # 只看当前是否在线
```

---

## 四、开机自启

右键 `scripts/install_autostart.ps1` → **使用 PowerShell 运行**。

脚本会依次尝试两种方式，哪个成功就用哪个，效果完全一样：登录 Windows 后自动在后台
运行（用 `pythonw.exe`，没有窗口），不影响你正常使用电脑。

| 方式 | 原理 | 需要管理员权限 |
| --- | --- | --- |
| 方案 A：任务计划程序 | 用 `schtasks` 注册名为 `AUST-AutoLogin` 的任务，触发条件「登录时」 | **需要** |
| 方案 B：启动文件夹 | 往 `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup` 放一个指向 `pythonw.exe` 的快捷方式 | 不需要 |

> 普通账号没有管理员权限时方案 A 会报 `Access is denied`，脚本会自动退回方案 B，
> 效果一样，不用担心。

取消自启：运行 `scripts/uninstall_autostart.ps1`（两种方式的配置都会清理）。

---

## 五、常见问题

**Q：提示「账号不存在」怎么办？**
A：多半是 `suffix` 填错了。移动是 `cmcc`，电信是 `telecom`，联通是 `unicom`。

**Q：提示「密码错误」？**
A：先在浏览器里手动登录一次确认密码。如果浏览器能登、脚本不行，把 `config.json`
里的密码检查一遍（注意首尾空格）。

**Q：提示「该账号已经在线」？**
A：说明你另一台设备还挂着。Dr.COM 一个账号通常只能同时在线一台，先注销再试。

**Q：登录成功但上不了网？**
A：部分楼栋需要先选择「出口」或绑定 MAC。这种情况脚本帮不了，先浏览器登录一次。

**Q：会不会被学校封号？**
A：本工具只是把你每天手动点的那次登录自动化，没有绕过认证。但批量刷接口可能被
限流，所以默认检查间隔是 60 秒，请勿改成 1 秒。

**Q：能不能在路由器/树莓派上跑？**
A：可以。Python 3.8+ 环境即可，`python autologin.py` 丢给 systemd 或 cron。

---

## 六、工作原理

Dr.COM 网关在 `http://10.255.0.19/drcom/login` 接受 GET 请求：

```
/drcom/login?callback=dr1003&DDDDD=<学号>@<运营商>&upass=<密码>&0MKKey=123456
```

返回 JSONP：

```js
dr1003({"result":1,"uid":"你的学号@cmcc","ss5":"10.1.167.91",...})
```

`result == 1` 即登录成功；`result == 0` 时看 `msga` 字段给出失败原因。

在线状态通过读取网关首页（在线时会返回「注销页」，内含 `uid='...'`）判断，
并用 `/drcom/chkstatus` 交叉校验。

---

## 七、免责声明

- 本项目仅供学习网络协议与自动化，请遵守学校网络管理规定。
- 账号密码只保存在你本地 `config.json`，不会被上传。
- 因使用本工具导致的任何后果由使用者自行承担。

## 致谢

- [nyakang/AutoLogin](https://github.com/nyakang/AutoLogin) —— 原始思路
- [flipped-1121/AutoLogin](https://github.com/flipped-1121/AutoLogin) —— Shell / Android 版本

## License

MIT
