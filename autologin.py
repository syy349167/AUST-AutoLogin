#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
AUST（安徽理工大学）校园网自动登录工具
=========================================

认证方式：Dr.COM 认证网关  http://10.255.0.19/drcom/login
依赖：无（只用 Python 3.8+ 标准库，不需要 pip install 任何东西）

用法
----
    python autologin.py                # 守护模式：掉线就自动重连
    python autologin.py --once         # 只检测并尝试登录一次
    python autologin.py --check        # 只查看当前是否在线
    python autologin.py --force        # 即使显示已在线也强制重新登录
    python autologin.py -c my.json     # 指定配置文件

配置文件（默认同目录 config.json）
    {
      "account":  "你的学号",
      "password": "你的密码",
      "suffix":   "cmcc"
    }

    suffix 取值：cmcc=移动、telecom=电信、unicom=联通、campus=校园网
    如果你习惯直接写完整账号（如 "你的学号@cmcc"），suffix 可以留空。

设计要点（相对老版的改进）
--------------------------
1. 账号密码从代码里挪出来放进 config.json，并在 .gitignore 中排除，避免推上
   GitHub 泄露。
2. 零第三方依赖，用标准库 urllib，省掉 pip install requests。
3. 先检测「是否已在线」，已在线且是同一账号就跳过，不重复登录（Dr.COM 对同一
   账号重复登录可能把前一个会话踢掉）。
4. 会解析服务器返回的 JSONP，真正判断 result==1，而不是像老版那样无论成败都
   打印「自动登陆成功」。
5. 掉线自动重连，失败指数退避，不会疯狂刷接口把认证网关打出限流。
6. 日志写文件并轮转，方便排查。
"""

from __future__ import annotations

import argparse
import json
import logging
import logging.handlers
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

# ----------------------------------------------------------------------------
# 常量
# ----------------------------------------------------------------------------

DEFAULT_SERVER = "10.255.0.19"          # Dr.COM 认证网关
LOGIN_PATH = "/drcom/login"
STATUS_PATH = "/drcom/chkstatus"
CALLBACK_LOGIN = "dr1003"
CALLBACK_STATUS = "dr1002"
DEFAULT_INTERVAL = 60                   # 守护模式下两次检查间隔（秒）
MAX_BACKOFF = 600                       # 最大退避 10 分钟

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
    "Connection": "close",
}

# 服务器返回的 msga 原文 -> 人话
MSG_HINTS = {
    "rad:userid error1": "账号不存在。请检查学号是否正确，以及运营商后缀（@cmcc/@telecom/@unicom）是否匹配。",
    "rad:userid error": "账号不存在或未开户。",
    "rad:password error": "密码错误。",
    "rad:password error1": "密码错误。",
    "you are already online": "该账号已经在线（可能是另一台设备），无需重复登录。",
    "ip already online": "该 IP 已经在线。",
    "user is locked": "账号被锁定，请到自助服务或找网络中心解锁。",
}


# ----------------------------------------------------------------------------
# 配置
# ----------------------------------------------------------------------------

@dataclass
class Config:
    account: str
    password: str
    suffix: str = ""
    server: str = DEFAULT_SERVER
    interval: int = DEFAULT_INTERVAL
    timeout: float = 8.0
    retries: int = 3
    log_file: str = "autologin.log"
    force: bool = False
    quiet: bool = False

    @property
    def username(self) -> str:
        """Dr.COM 的 DDDDD 参数：账号@运营商后缀。"""
        account = self.account.strip()
        if "@" in account:
            return account
        suffix = self.suffix.strip().lstrip("@")
        return f"{account}@{suffix}" if suffix else account


def load_config(path: Path) -> Config:
    if not path.exists():
        raise SystemExit(
            f"找不到配置文件：{path}\n"
            f"请先把 config.example.json 复制成 config.json，并填好账号密码。"
        )
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        raise SystemExit(f"配置文件 {path} 不是合法 JSON：{exc}") from exc

    account = str(raw.get("account", "")).strip()
    password = str(raw.get("password", "")).strip()
    if not account or not password:
        raise SystemExit(f"配置文件 {path} 里 account 或 password 为空。")

    return Config(
        account=account,
        password=password,
        suffix=str(raw.get("suffix", "") or "").strip(),
        server=str(raw.get("server", DEFAULT_SERVER) or DEFAULT_SERVER).strip(),
        interval=int(raw.get("interval", DEFAULT_INTERVAL)),
        timeout=float(raw.get("timeout", 8.0)),
        retries=int(raw.get("retries", 3)),
        log_file=str(raw.get("log_file", "autologin.log")),
    )


# ----------------------------------------------------------------------------
# HTTP 小工具（标准库实现）
# ----------------------------------------------------------------------------

def http_get(url: str, timeout: float) -> tuple[int, str]:
    """发 GET，返回 (状态码, 解码后的文本)。4xx/5xx 也照常返回状态码。"""
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, _decode(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, _decode(exc.read())


def _decode(body: bytes) -> str:
    """Dr.COM 页面是 GBK，JSONP 是 ASCII，挨个试。"""
    for encoding in ("utf-8", "gbk", "latin-1"):
        try:
            return body.decode(encoding)
        except UnicodeDecodeError:
            continue
    return body.decode("utf-8", errors="replace")


JSONP_RE = re.compile(r"^[\w$.]+\s*\((.*)\)\s*;?\s*$", re.S)


def parse_jsonp(text: str) -> dict:
    """把 `dr1003({...})` 解析成 dict；返回纯 JSON 也能解析。"""
    text = text.strip()
    match = JSONP_RE.match(text)
    payload = match.group(1) if match else text
    data = json.loads(payload)
    if not isinstance(data, dict):
        raise ValueError(f"返回值不是 JSON 对象：{text[:120]!r}")
    return data


# ----------------------------------------------------------------------------
# 在线状态检测
# ----------------------------------------------------------------------------

def get_session(server: str, timeout: float) -> dict:
    """
    读认证网关首页（在线时是「注销页」），拿到当前会话信息。
    返回 {} 表示读不到或不在线。
    """
    status, body = http_get(f"http://{server}/", timeout)
    if status != 200 or not body:
        return {}

    info: dict = {}
    uid_match = re.search(r"uid\s*=\s*'([^']*)'", body)
    if uid_match:
        info["uid"] = uid_match.group(1).strip()

    # 在线时首页是注销页，带 Dr.COMWebLoginID_1.htm 标记
    info["online"] = bool(info.get("uid")) or "Dr.COMWebLoginID_1.htm" in body

    ipv4 = re.search(r"v4ip\s*=\s*'([^']*)'", body)
    if ipv4:
        info["ip"] = ipv4.group(1).strip()

    upped = re.search(r"oltime\s*=\s*(\d+)", body)
    if upped:
        info["uptime"] = int(upped.group(1))

    return info


def chkstatus(server: str, timeout: float) -> dict:
    """Dr.COM 的状态查询接口，拿不到就返回 {}。"""
    ts = str(int(time.time() * 1000))
    url = f"http://{server}{STATUS_PATH}?callback={CALLBACK_STATUS}&jsVersion=4.1&v={ts}"
    try:
        status, body = http_get(url, timeout)
        if status != 200:
            return {}
        return parse_jsonp(body)
    except Exception:
        return {}


def probe(cfg: Config) -> tuple[bool, str]:
    """
    检测在线状态，返回 (是否在线, 当前在线账号)。
    先读注销页，再用 chkstatus 交叉验证，两者都读不到才判定离线。
    """
    session = get_session(cfg.server, cfg.timeout)
    if session.get("online"):
        return True, session.get("uid", "")

    data = chkstatus(cfg.server, cfg.timeout)
    if data and data.get("result") in (1, "1"):
        return True, str(data.get("uid", "") or "")

    return False, ""


def is_online(cfg: Config) -> bool:
    """兼容旧调用：只要在线状态。"""
    online, _ = probe(cfg)
    return online


# ----------------------------------------------------------------------------
# 登录
# ----------------------------------------------------------------------------

def build_login_url(cfg: Config) -> str:
    params = {
        "callback": CALLBACK_LOGIN,
        "DDDDD": cfg.username,      # 账号@运营商
        "upass": cfg.password,       # 密码
        "0MKKey": "123456",          # 固定值，Dr.COM 网关的约定参数
    }
    query = urllib.parse.urlencode(params)
    return f"http://{cfg.server}{LOGIN_PATH}?{query}"


def explain(msga: str, msg_code) -> str:
    """把服务器原始错误翻成人话。"""
    key = (msga or "").strip().lower()
    if key in MSG_HINTS:
        return f"{MSG_HINTS[key]}（服务器原文：{msga}）"
    if msga:
        return f"服务器返回：{msga}"
    return f"服务器返回失败（msg={msg_code}），但没有给出错误文本。"


def login(cfg: Config, logger: logging.Logger) -> bool:
    """执行一次登录。返回 True 表示服务器明确回应「成功」。"""
    url = build_login_url(cfg)
    for attempt in range(1, max(1, cfg.retries) + 1):
        try:
            status, body = http_get(url, cfg.timeout)
        except (urllib.error.URLError, socket.timeout, ConnectionError) as exc:
            logger.warning("登录请求失败（第 %d/%d 次）：%s", attempt, cfg.retries, exc)
            time.sleep(min(2 ** attempt, 15))
            continue

        if status != 200:
            logger.warning("登录接口返回 HTTP %s（第 %d/%d 次）", status, attempt, cfg.retries)
            time.sleep(min(2 ** attempt, 15))
            continue

        try:
            data = parse_jsonp(body)
        except (ValueError, json.JSONDecodeError) as exc:
            logger.warning("登录响应无法解析（第 %d/%d 次）：%s | 原文：%s",
                           attempt, cfg.retries, exc, body[:120].strip())
            time.sleep(min(2 ** attempt, 15))
            continue

        result = data.get("result")
        if result in (1, "1"):
            logger.info("登录成功。账号 %s，本机 IP %s",
                        data.get("uid") or cfg.username,
                        data.get("ss5") or data.get("v4ip") or "未知")
            return True

        logger.error("登录被拒绝：%s", explain(data.get("msga", ""), data.get("msg")))
        return False

    logger.error("登录失败：重试 %d 次均未得到有效响应。", cfg.retries)
    return False


# ----------------------------------------------------------------------------
# 运行模式
# ----------------------------------------------------------------------------

def run_once(cfg: Config, logger: logging.Logger) -> bool:
    if not cfg.force:
        online, online_account = probe(cfg)
        if online:
            if online_account and online_account.lower() == cfg.username.lower():
                logger.info("已经在线（账号 %s），跳过登录。", online_account)
            elif online_account:
                logger.info("当前在线账号是 %s，与配置的 %s 不同，继续登录。",
                            online_account, cfg.username)
            else:
                logger.info("检测到在线，跳过登录。")
            return True

    logger.info("检测到未登录，开始登录：%s", cfg.username)
    return login(cfg, logger)


def run_daemon(cfg: Config, logger: logging.Logger) -> None:
    logger.info("守护模式启动：每 %d 秒检查一次（Ctrl+C 退出）。", cfg.interval)
    failures = 0
    while True:
        try:
            ok = run_once(cfg, logger)
            failures = 0 if ok else failures + 1
        except KeyboardInterrupt:
            logger.info("收到 Ctrl+C，退出。")
            return
        except Exception:                       # noqa: BLE001 - 守护进程必须兜底
            failures += 1
            logger.exception("检查过程中出现异常，稍后重试。")

        delay = cfg.interval if failures == 0 else min(cfg.interval * (2 ** failures), MAX_BACKOFF)
        try:
            time.sleep(delay)
        except KeyboardInterrupt:
            logger.info("收到 Ctrl+C，退出。")
            return


# ----------------------------------------------------------------------------
# 日志与入口
# ----------------------------------------------------------------------------

def setup_logger(log_file: str | None, quiet: bool) -> logging.Logger:
    logger = logging.getLogger("aust-autologin")
    logger.setLevel(logging.INFO)
    # 重复调用 setup_logger 时，先把旧 handler 关掉，避免句柄泄漏
    for handler in list(logger.handlers):
        handler.close()
        logger.removeHandler(handler)

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%Y-%m-%d %H:%M:%S")

    if not quiet:
        console = logging.StreamHandler(sys.stdout)
        console.setFormatter(fmt)
        logger.addHandler(console)

    if log_file:
        try:
            file_handler = logging.handlers.RotatingFileHandler(
                log_file, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
            )
            file_handler.setFormatter(fmt)
            logger.addHandler(file_handler)
        except OSError as exc:
            logger.warning("无法写入日志文件 %s：%s", log_file, exc)

    return logger


def parse_args(argv=None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="AUST 校园网自动登录（Dr.COM 网关）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例：\n"
            "  python autologin.py             守护模式，掉线自动重连\n"
            "  python autologin.py --once      只登录一次\n"
            "  python autologin.py --check     只看当前是否在线\n"
        ),
    )
    parser.add_argument("-c", "--config", default="config.json", help="配置文件路径（默认 config.json）")
    parser.add_argument("--once", action="store_true", help="检测并登录一次后退出")
    parser.add_argument("--check", action="store_true", help="只检测在线状态后退出")
    parser.add_argument("--force", action="store_true", help="即使显示已在线也强制重新登录")
    parser.add_argument("--interval", type=int, help="守护模式检查间隔（秒）")
    parser.add_argument("--quiet", action="store_true", help="不输出到控制台，只写日志文件")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    config_path = Path(args.config).expanduser()
    if not config_path.is_absolute():
        config_path = Path(__file__).resolve().parent / config_path

    cfg = load_config(config_path)
    if args.interval:
        cfg.interval = max(10, args.interval)
    cfg.force = args.force
    cfg.quiet = args.quiet

    logger = setup_logger(cfg.log_file, cfg.quiet)

    if args.check:
        online, account = probe(cfg)
        if online:
            print("在线" + (f"，账号 {account}" if account else ""))
        else:
            print("不在线")
        return 0 if online else 1

    if args.once:
        return 0 if run_once(cfg, logger) else 1

    run_daemon(cfg, logger)
    return 0


if __name__ == "__main__":
    sys.exit(main())
