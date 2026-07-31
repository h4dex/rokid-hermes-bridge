#!/usr/bin/env python3
"""Validate Rokid Hermes Bridge configuration without printing secrets."""

from __future__ import annotations

import argparse
import json
import os
import socket
import ssl
import stat
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values


PLACEHOLDERS = {
    "your-ak-here",
    "your-gateway-api-key-here",
    "change-me",
    "replace-me",
}


@dataclass
class Check:
    level: str
    message: str


class Doctor:
    def __init__(self) -> None:
        self.checks: list[Check] = []

    def ok(self, message: str) -> None:
        self.checks.append(Check("OK", message))

    def warn(self, message: str) -> None:
        self.checks.append(Check("WARN", message))

    def fail(self, message: str) -> None:
        self.checks.append(Check("FAIL", message))

    @property
    def failed(self) -> bool:
        return any(check.level == "FAIL" for check in self.checks)

    def print(self) -> None:
        for check in self.checks:
            print(f"[{check.level}] {check.message}")
        failed = sum(check.level == "FAIL" for check in self.checks)
        warned = sum(check.level == "WARN" for check in self.checks)
        print()
        if failed:
            print(f"检查未通过：{failed} 个错误，{warned} 个提醒。")
        else:
            print(f"检查通过：0 个错误，{warned} 个提醒。")


def configured_secret(value: str | None, minimum_length: int = 12) -> bool:
    if not value:
        return False
    clean = value.strip()
    return len(clean) >= minimum_length and clean.lower() not in PLACEHOLDERS


def parse_http_url(doctor: Doctor, name: str, value: str | None) -> urllib.parse.ParseResult | None:
    if not value:
        doctor.fail(f"{name} 未配置")
        return None
    parsed = urllib.parse.urlparse(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        doctor.fail(f"{name} 必须是完整的 http:// 或 https:// 地址")
        return None
    try:
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        doctor.fail(f"{name} 的端口无效")
        return None
    if parsed.path not in {"", "/"}:
        doctor.warn(f"{name} 包含路径；通常只应填写基础地址，不要包含 /v1/chat/completions")
    doctor.ok(f"{name} 格式正确：{parsed.scheme}://{parsed.hostname}:{port}")
    return parsed


def check_tcp(doctor: Doctor, label: str, parsed: urllib.parse.ParseResult, timeout: float) -> None:
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        with socket.create_connection((parsed.hostname, port), timeout=timeout):
            doctor.ok(f"{label} 网络可达：{parsed.hostname}:{port}")
    except OSError as exc:
        doctor.fail(f"{label} 网络不可达：{parsed.hostname}:{port}（{exc}）")


def health_url(base_url: str) -> str:
    parsed = urllib.parse.urlparse(base_url)
    return urllib.parse.urlunparse((parsed.scheme, parsed.netloc, "/health", "", "", ""))


def check_health(doctor: Doctor, label: str, base_url: str, timeout: float) -> None:
    url = health_url(base_url)
    request = urllib.request.Request(url, headers={"User-Agent": "rokid-hermes-bridge-doctor/1.0"})
    try:
        context = ssl.create_default_context()
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            raw = response.read(64 * 1024).decode("utf-8", errors="replace")
        data = json.loads(raw)
        if data.get("status") == "ok" and data.get("service") == "hermes-bridge":
            doctor.ok(f"{label} 健康检查通过：{url}")
        else:
            doctor.fail(f"{label} 返回了响应，但不是预期的 Bridge 健康信息")
    except urllib.error.HTTPError as exc:
        doctor.fail(f"{label} 健康检查返回 HTTP {exc.code}：{url}")
    except urllib.error.URLError as exc:
        doctor.fail(f"{label} 健康检查无法连接：{exc.reason}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        doctor.fail(f"{label} 健康检查没有返回有效 JSON：{url}")


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 Bridge 配置、Gateway 网络和健康端点，不显示密钥")
    parser.add_argument("--env-file", default=".env", help="环境文件路径，默认 .env")
    parser.add_argument("--skip-network", action="store_true", help="只检查本地配置，不发网络请求")
    parser.add_argument("--check-bridge", action="store_true", help="检查本机 Bridge /health")
    parser.add_argument("--public-url", help="检查公网 Bridge 地址，例如 https://rokid.example.com")
    parser.add_argument("--timeout", type=float, default=5.0, help="网络超时秒数，默认 5")
    args = parser.parse_args()

    doctor = Doctor()
    if sys.version_info >= (3, 10):
        doctor.ok(f"Python 版本满足要求：{sys.version.split()[0]}")
    else:
        doctor.fail(f"Python 版本过低：{sys.version.split()[0]}，需要 3.10+")

    project_root = Path(__file__).resolve().parents[1]
    required_files = ["src/main.py", "requirements.txt", ".env.example"]
    missing = [path for path in required_files if not (project_root / path).is_file()]
    if missing:
        doctor.fail(f"项目文件不完整：缺少 {', '.join(missing)}")
    else:
        doctor.ok("项目文件结构完整")

    env_path = Path(args.env_file)
    if not env_path.is_absolute():
        env_path = (Path.cwd() / env_path).resolve()
    if not env_path.is_file():
        doctor.fail(f"找不到配置文件：{env_path}；先复制 .env.example 为 .env")
        doctor.print()
        return 1

    doctor.ok(f"找到配置文件：{env_path}")
    if os.name != "nt":
        mode = stat.S_IMODE(env_path.stat().st_mode)
        if mode & 0o077:
            doctor.warn(".env 可被同组或其他用户读取；建议运行 chmod 600 .env")
        else:
            doctor.ok(".env 文件权限已限制")

    values = {key: value for key, value in dotenv_values(env_path).items() if value is not None}
    gateway = parse_http_url(doctor, "HERMES_GATEWAY_URL", values.get("HERMES_GATEWAY_URL"))

    model = (values.get("HERMES_MODEL") or "").strip()
    if model:
        doctor.ok("HERMES_MODEL 已配置")
    else:
        doctor.fail("HERMES_MODEL 未配置")

    if configured_secret(values.get("HERMES_API_KEY")):
        doctor.ok("HERMES_API_KEY 已配置（值已隐藏）")
    else:
        doctor.fail("HERMES_API_KEY 缺失、过短或仍为示例值")

    if configured_secret(values.get("ROKID_AK"), minimum_length=24):
        doctor.ok("ROKID_AK 已配置且长度合理（值已隐藏）")
    else:
        doctor.fail("ROKID_AK 缺失、过短或仍为示例值；建议使用 openssl rand -hex 32")

    port_text = (values.get("BRIDGE_PORT") or "8900").strip()
    try:
        port = int(port_text)
        if 1 <= port <= 65535:
            doctor.ok(f"BRIDGE_PORT 有效：{port}")
        else:
            raise ValueError
    except ValueError:
        port = 8900
        doctor.fail("BRIDGE_PORT 必须是 1 到 65535 之间的整数")

    if not args.skip_network:
        if gateway:
            check_tcp(doctor, "Hermes Gateway", gateway, args.timeout)
        if args.check_bridge:
            check_health(doctor, "本机 Bridge", f"http://127.0.0.1:{port}", args.timeout)
        if args.public_url:
            public = parse_http_url(doctor, "公网 Bridge URL", args.public_url)
            if public and public.scheme != "https":
                doctor.fail("公网 Bridge 必须使用 HTTPS")
            elif public:
                check_health(doctor, "公网 Bridge", args.public_url, args.timeout)

    doctor.print()
    return 1 if doctor.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
