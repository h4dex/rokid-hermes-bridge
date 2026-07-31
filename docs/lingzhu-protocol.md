# 灵珠平台 SSE 协议参考

本页用于开发和排障。普通用户只需在灵珠平台填写 `https://你的域名/api/sse`。

协议实现参考原项目的实际抓包，以及 [openclaw-lingzhu-skill](https://github.com/EndlessJour9527/openclaw-lingzhu-skill)。平台协议可能更新，出现差异时以 Rokid 官方平台和最新抓包为准。

## 请求

灵珠平台向 Bridge 发起：

```http
POST /api/sse HTTP/1.1
Authorization: Bearer <ROKID_AK>
Content-Type: application/json
Accept: text/event-stream
```

示例正文：

```json
{
  "message_id": "1779620196",
  "agent_id": "35e651b2bb2e485788faa43054d07170",
  "user_id": "11424EE94DDC4DC9A47B81A1216B79BC",
  "third_agent_id": "hermes-assistant",
  "message": [
    {
      "role": "user",
      "type": "text",
      "text": "你好",
      "image_url": null
    }
  ],
  "metadata": {
    "language": "zh-CN",
    "location": "中国广东省广州市",
    "current_time": "2026-08-01 12:00:00",
    "latitude": "23.1291",
    "longitude": "113.2644",
    "weather": "晴，31度",
    "battery": "97",
    "running_app": []
  }
}
```

关键字段：

| 字段 | 必须 | 说明 |
| --- | --- | --- |
| `message_id` | 是 | 消息唯一 ID，响应应原样返回 |
| `agent_id` | 是 | 智能体 ID，响应应原样返回 |
| `user_id` | 否 | 用于生成隔离的 Hermes Session ID |
| `message` | 是 | 消息数组，至少包含一条有效内容 |
| `message[].type` | 是 | `text` 或 `image` |
| `message[].text` | 文本时 | 语音识别后的文字 |
| `message[].image_url` | 图片时 | HTTP(S) 或 data URL |
| `metadata` | 否 | 时间、位置、天气、电量和语言上下文 |

## 鉴权

推荐使用：

```http
Authorization: Bearer <ROKID_AK>
```

Bridge 也兼容 `api-key` header，以及正文中的 `api_key`、`ak` 或 `apikey`，但灵珠平台应使用 Bearer Token。

未配置真实 `ROKID_AK` 时，Bridge 默认拒绝所有 SSE 请求，不会退化为匿名公网接口。

## 响应

响应头：

```http
Content-Type: text/event-stream
Cache-Control: no-cache
Connection: keep-alive
X-Accel-Buffering: no
```

每个消息事件必须以 `event:message` 开头：

```text
event:message
data:{"role":"agent","type":"answer","answer_stream":"你好","message_id":"123","agent_id":"456","is_finish":false}

```

结束事件：

```text
event:message
data:{"role":"agent","type":"answer","answer_stream":"","message_id":"123","agent_id":"456","is_finish":true}

```

字段：

| 字段 | 说明 |
| --- | --- |
| `role` | 固定为 `agent` |
| `type` | 当前 Bridge 返回 `answer` |
| `answer_stream` | 本次文本增量 |
| `message_id` | 与请求一致 |
| `agent_id` | 与请求一致 |
| `is_finish` | 最后一条事件为 `true` |

Bridge 会先发送 SSE 注释，并在长响应期间保活：

```text
: keepalive

```

Nginx 必须关闭 `proxy_buffering` 和 `gzip`，否则事件可能无法立即到达眼镜。

## Hermes Gateway 转换

Bridge 将请求转换为：

```http
POST <HERMES_GATEWAY_URL>/v1/chat/completions
Authorization: Bearer <HERMES_API_KEY>
X-Hermes-Session-Id: rokid:<user_id>:<date>
Content-Type: application/json
```

请求使用 OpenAI 兼容的 `messages` 与 `stream: true`。Gateway 返回的 `data:` 增量会被重新封装成灵珠的 `event:message` 格式。

## 本地模拟

推荐使用项目工具：

```bash
python scripts/test_sse.py --url http://127.0.0.1:8900/api/sse
```

它会从 `.env` 读取 `ROKID_AK`，避免密钥出现在命令历史中。
