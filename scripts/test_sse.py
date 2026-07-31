#!/usr/bin/env python3
"""Send a safe test request that mimics the Rokid Lingzhu SSE protocol."""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

from dotenv import dotenv_values


PLACEHOLDERS = {"", "your-ak-here", "change-me", "replace-me"}


def main() -> int:
    parser = argparse.ArgumentParser(description="模拟灵珠平台请求并显示 Bridge 流式回答")
    parser.add_argument("--url", default="http://127.0.0.1:8900/api/sse", help="Bridge SSE URL")
    parser.add_argument("--env-file", default=".env", help="读取 ROKID_AK 的环境文件")
    parser.add_argument("--text", default="请用一句话回答：连接测试成功。", help="测试问题")
    parser.add_argument("--timeout", type=float, default=180.0, help="请求超时秒数")
    args = parser.parse_args()

    env_path = Path(args.env_file)
    values = dotenv_values(env_path)
    ak = (values.get("ROKID_AK") or "").strip()
    if ak.lower() in PLACEHOLDERS:
        print("错误：ROKID_AK 未配置或仍为示例值。", file=sys.stderr)
        return 1

    payload = {
        "message_id": "bridge-test-001",
        "agent_id": "bridge-test-agent",
        "user_id": "bridge-test-user",
        "third_agent_id": "hermes-bridge-test",
        "message": [
            {"role": "user", "type": "text", "text": args.text, "image_url": None}
        ],
        "metadata": {"language": "zh-CN"},
    }
    request = urllib.request.Request(
        args.url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {ak}",
            "Content-Type": "application/json",
            "Accept": "text/event-stream",
            "User-Agent": "rokid-hermes-bridge-test/1.0",
        },
    )

    print(f"请求：{args.url}")
    print("回答：", end="", flush=True)
    received_text = False
    finished = False
    try:
        with urllib.request.urlopen(request, timeout=args.timeout) as response:
            for raw_line in response:
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                try:
                    event = json.loads(line[5:].strip())
                except json.JSONDecodeError:
                    continue
                chunk = event.get("answer_stream", "")
                if chunk:
                    print(chunk, end="", flush=True)
                    received_text = True
                if event.get("is_finish") is True:
                    finished = True
                    break
    except urllib.error.HTTPError as exc:
        print(file=sys.stdout)
        body = exc.read(4096).decode("utf-8", errors="replace")
        print(f"错误：Bridge 返回 HTTP {exc.code}：{body}", file=sys.stderr)
        return 1
    except urllib.error.URLError as exc:
        print(file=sys.stdout)
        print(f"错误：无法连接 Bridge：{exc.reason}", file=sys.stderr)
        return 1

    print()
    if not received_text:
        print("错误：连接建立，但没有收到回答文本。请检查 Bridge 和 Gateway 日志。", file=sys.stderr)
        return 1
    if not finished:
        print("错误：收到文本，但没有收到 is_finish=true 结束事件。", file=sys.stderr)
        return 1
    print("结果：SSE 流式协议测试通过。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
