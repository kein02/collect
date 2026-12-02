"""Push helpers copied from yuriyoung997/cmcc-auto-signin `common.py`.

Source: https://github.com/yuriyoung997/cmcc-auto-signin
License: MIT, Copyright (c) 2026 qingwei0326. See NOTICE.md in this folder.

Only adaptation: `requests` replaced by a small stdlib `urllib` Session shim so the
module needs no new third-party dependency. Function logic/docstrings are kept.
"""
from __future__ import annotations

import ipaddress
import json
import logging
import os
import re
import threading
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

# 凭证失效的典型文案。run_all 用它判断「这一轮是不是只是票过期了」，
# 好把各账号的失败合并成一条通知。
TOKEN_DEAD = re.compile(
    r"(401|token\s*(失效|过期)|票据.*(失效|过期)|登录态.*(失效|过期)"
    r"|请重新抓包|会话缺失|未登录|not\s*login|未登录态)", re.I)

PUSHPLUS_URL = "https://www.pushplus.plus/send"

# 常见内网/元数据主机名（不依赖 DNS 解析即可识别）
LOCAL_HOSTNAMES = {
    "localhost", "localhost.localdomain", "ip6-localhost",
    "metadata.google.internal", "instance-data",
}

_NOTIFY_ONCE_LOCK = threading.Lock()


def assert_safe_url(url: str, allowed_hosts=None, allow_http: bool = False):
    """动态 URL 出网前的 SSRF 边界校验：

    - 默认仅允许 https；传 allow_http=True 时放行 http/https；
    - IP 直填必须为公网地址（阻断环回/私网/链路本地/云元数据等）；
    - 内网/元数据主机名直接拒绝；
    - 传入 allowed_hosts 时执行域名白名单。
    """
    parts = urlsplit(str(url or ""))
    allowed_schemes = ("http", "https") if allow_http else ("https",)
    if parts.scheme.lower() not in allowed_schemes:
        scheme_tip = "http/https" if allow_http else "https"
        raise ValueError(f"仅允许 {scheme_tip} 协议: {url!r}")
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        raise ValueError(f"URL 缺少主机名: {url!r}")
    if host in LOCAL_HOSTNAMES:
        raise ValueError(f"拒绝访问内网主机名: {host}")
    if allowed_hosts is not None and host not in allowed_hosts:
        raise ValueError(f"主机 {host!r} 不在白名单 {sorted(allowed_hosts)} 内")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return  # 域名形式，交由 https 证书校验兜底
    if not ip.is_global:
        raise ValueError(f"拒绝访问非公网地址: {ip}")


def load_global_settings() -> dict:
    """本模块由调用方直接传入配置，此处保留上游函数签名与行为。"""
    return {}


def pushplus_token_ok(token) -> bool:
    """PushPlus token 是一串 32 位十六进制，带不带连字符都行。

    它要进请求体（不是 URL path），但仍做基本格式校验，
    免得把「还没配」这类空值或手滑粘的整段文字发出去。
    """
    return bool(re.fullmatch(r"[0-9A-Za-z_-]{16,80}", str(token or "").strip()))


def is_token_dead(text) -> bool:
    """这段输出是不是「凭证过期」，而不是真的执行出错。"""
    return bool(TOKEN_DEAD.search(str(text or "")))


def _notify_resp_ok(resp, channel: str):
    """检查推送响应：HTTP 非 2xx 或常见渠道 JSON 错误码均判为失败。"""
    status = getattr(resp, "status_code", None)
    if isinstance(status, int) and not (200 <= status < 300):
        return False, f"HTTP {status}"
    data = None
    if hasattr(resp, "json") and callable(resp.json):
        try:
            data = resp.json()
        except Exception as e:
            _ = e
            data = None
    if isinstance(data, dict):
        if channel == "pushplus" and "code" in data and str(data.get("code")) != "200":
            return False, f"code={data.get('code')} {data.get('msg') or ''}".strip()
        if channel == "serverchan":
            if "code" in data and str(data.get("code")) != "0":
                return False, f"code={data.get('code')} {data.get('message') or data.get('msg') or ''}".strip()
            if "errno" in data and str(data.get("errno")) != "0":
                return False, f"errno={data.get('errno')} {data.get('errmsg') or ''}".strip()
        if channel == "bark" and "code" in data and str(data.get("code")) != "200":
            return False, f"code={data.get('code')} {data.get('message') or ''}".strip()
    return True, ""


class _Response:
    """Minimal requests.Response shim for stdlib urllib."""

    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body

    def json(self):
        return json.loads(self._body.decode("utf-8", "replace"))


class Session:
    """Minimal requests.Session shim using stdlib urllib, no proxy env."""

    trust_env = False

    def get(self, url, params=None, timeout=15):
        if params:
            url = url + ("&" if "?" in url else "?") + urlencode(params)
        with urlopen(Request(url, method="GET"), timeout=timeout) as response:
            return _Response(response.status, response.read(65536))

    def post(self, url, data=None, json=None, timeout=15):
        if json is not None:
            body = jsonmodule_dumps(json).encode("utf-8")
            headers = {"Content-Type": "application/json"}
        else:
            body = urlencode(data or {}).encode("utf-8")
            headers = {"Content-Type": "application/x-www-form-urlencoded"}
        with urlopen(Request(url, data=body, headers=headers, method="POST"), timeout=timeout) as response:
            return _Response(response.status, response.read(65536))


def jsonmodule_dumps(value):
    return json.dumps(value, ensure_ascii=False)


def notify(title, detail, bark_url="", serverchan_sendkey="", pushplus_token=""):
    """推送到 Bark / Server酱 / PushPlus。失败只告警，绝不影响主流程。

    批量运行（run_all）会设 CMCC_NOTIFY_BATCH=1：此时子脚本遇到「凭证过期」
    不各自推送，由 run_all 收齐账号后合并成一条，避免两三个号各发一条。
    """
    if os.environ.get("CMCC_NOTIFY_BATCH") and is_token_dead(f"{title}\n{detail}"):
        return False

    gs = load_global_settings()
    bark_url = (bark_url or os.environ.get("CMCC_BARK_URL", "")
                or gs.get("bark_url") or "").strip()
    key = (serverchan_sendkey or os.environ.get("CMCC_SERVERCHAN_SENDKEY", "")
           or gs.get("serverchan_sendkey") or "").strip()
    pp = (pushplus_token or os.environ.get("CMCC_PUSHPLUS_TOKEN", "")
          or gs.get("pushplus_token") or "").strip()
    if not bark_url and not key and not pp:
        return False

    sent = False
    dry = os.environ.get("CMCC_NOTIFY_DRY")   # 测试期间：只走流程，不真发
    s = Session()
    s.trust_env = False
    if key:
        # sendkey 会拼进 URL path，严格校验防止注入
        if not re.fullmatch(r"[0-9A-Za-z]+", key):
            logging.getLogger(__name__).warning("serverchan_sendkey 含非法字符，已跳过")
        elif dry:
            sent = True
        else:
            try:
                r = s.post(f"https://sctapi.ftqq.com/{key}.send",
                           data={"title": title, "desp": detail}, timeout=15)
                ok, reason = _notify_resp_ok(r, "serverchan")
                if ok:
                    sent = True
                else:
                    logging.getLogger(__name__).warning("Server酱推送失败：%s", reason)
            except Exception as e:
                logging.getLogger(__name__).warning("Server酱推送失败（不影响本次执行）：%s", e)
    if pp:
        if not pushplus_token_ok(pp):
            logging.getLogger(__name__).warning("pushplus_token 格式不对，已跳过")
        elif dry:
            sent = True
        else:
            try:
                r = s.post(PUSHPLUS_URL,
                           json={"token": pp, "title": title, "content": detail,
                                 "template": "html"},
                           timeout=15)
                ok, reason = _notify_resp_ok(r, "pushplus")
                if ok:
                    sent = True
                else:
                    logging.getLogger(__name__).warning("PushPlus 推送失败：%s", reason)
            except Exception as e:
                logging.getLogger(__name__).warning("PushPlus 推送失败（不影响本次执行）：%s", e)
    if bark_url:
        try:
            assert_safe_url(bark_url, allow_http=True)
        except ValueError as e:
            logging.getLogger(__name__).warning("bark_url 校验失败，已跳过：%s", e)
        else:
            if dry:
                sent = True
            else:
                try:
                    r = s.get(bark_url, params={"title": title, "body": detail}, timeout=15)
                    ok, reason = _notify_resp_ok(r, "bark")
                    if ok:
                        sent = True
                    else:
                        logging.getLogger(__name__).warning("Bark 推送失败：%s", reason)
                except Exception as e:
                    logging.getLogger(__name__).warning("Bark 推送失败（不影响本次执行）：%s", e)
    return sent
