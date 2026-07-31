# 故障排查

不要同时改五处配置。按链路从内到外检查，在哪一步第一次失败，问题就在哪一层附近。

```text
Hermes Gateway -> Bridge 本机 -> 公网 HTTPS -> SSE 模拟 -> 灵珠平台 -> 眼镜
```

## 一键检查

```bash
cd ~/rokid-hermes-bridge
source .venv/bin/activate
python scripts/doctor.py --check-bridge --public-url https://rokid.example.com
```

检查器不显示任何密钥。

## 第 1 层：Hermes Gateway

```bash
ss -lntp | grep 8642
curl -i http://127.0.0.1:8642/health
```

如果 Hermes 在 Docker：

```bash
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
docker logs --tail 100 Hermes容器名
```

常见问题：

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| `Connection refused` | Gateway 未启动或地址错误 | 启动 Hermes，检查端口映射 |
| Gateway `401` | `HERMES_API_KEY` 不等于 `API_SERVER_KEY` | 在服务器本机安全地核对两处配置 |
| `model not found` | `HERMES_MODEL` 错误 | 查看 Hermes 当前模型配置 |
| 长时间无模型响应 | 模型提供商或网络异常 | 查看 Gateway/provider 日志 |

## 第 2 层：Bridge 本机

```bash
sudo systemctl status rokid-hermes-bridge --no-pager
curl -i http://127.0.0.1:8900/health
sudo journalctl -u rokid-hermes-bridge -n 100 --no-pager
```

没有启动：

```bash
cd ~/rokid-hermes-bridge
.venv/bin/python scripts/doctor.py
sudo systemctl restart rokid-hermes-bridge
```

如果 `8900` 被占用：

```bash
sudo ss -lntp | grep 8900
```

先确认占用进程，不要直接杀掉陌生服务。

## 第 3 层：公网 HTTPS

从服务器外的电脑运行：

```bash
curl -i https://rokid.example.com/health
```

| 状态 | 含义 | 检查 |
| --- | --- | --- |
| DNS 找不到 | 域名记录未生效或拼错 | DNS A/CNAME 记录 |
| TLS 证书错误 | 证书域名、有效期或链错误 | `certbot certificates`、Nginx 配置 |
| `502 Bad Gateway` | Nginx/Cloudflare 到不了 Bridge | 本机 `8900` 和 proxy_pass |
| `404` | 请求到了错误站点或 Tunnel 兜底 | server_name、ingress 顺序 |
| 健康检查成功 | 公网层正常 | 继续测试 SSE |

Nginx：

```bash
sudo nginx -t
sudo tail -n 100 /var/log/nginx/error.log
```

Cloudflare：

```bash
sudo systemctl status cloudflared --no-pager
sudo journalctl -u cloudflared -n 100 --no-pager
```

## 第 4 层：模拟灵珠 SSE

```bash
.venv/bin/python scripts/test_sse.py --url https://rokid.example.com/api/sse
```

### 返回 401

公网入口已经正常，但鉴权失败：

- 灵珠/测试脚本使用的是 `ROKID_AK`，不是 `HERMES_API_KEY`。
- 修改 `.env` 后是否重启 Bridge。
- `.env` 是否存在多余空格或引号。

```bash
sudo systemctl restart rokid-hermes-bridge
```

### 返回“服务暂时不可用”

请求已到 Bridge，但 Bridge 调用 Gateway 失败。查看：

```bash
sudo journalctl -u rokid-hermes-bridge -n 100 --no-pager
```

重点找 Gateway HTTP 状态、连接拒绝、超时和模型错误。不要把包含 Key 的日志原样公开。

### 收到部分文本后卡住

通常是 SSE 被代理缓冲或上游流式连接中断：

- Nginx 必须设置 `proxy_buffering off`、`gzip off`。
- `proxy_read_timeout` 建议至少 `300s`。
- 查看 Hermes provider 是否出现 `RemoteProtocolError`、`stream drop` 或超时。

## 第 5 层：灵珠平台

核对：

```text
URL = https://rokid.example.com/api/sse
鉴权 = Bearer Token
AK = Bridge .env 中的 ROKID_AK
```

常见错误：

- URL 写成 `/health`、`/sse` 以外的路径。
- 使用 `http://`、裸 IP 或自签名证书。
- 把 Hermes Key 当成 Rokid AK。
- 保存配置后修改了 `.env`，但平台 AK 没同步。
- 点击了提审，进入了不必要的审核流程。

## 第 6 层：眼镜和 Rokid AI App

- Rokid AI App 与灵珠平台必须登录同一账号。
- 确认自定义智能体已经保存并能在 App 中选择或同步。
- 先用文本/语音测试，再测试拍照。
- 平台模拟请求成功但眼镜失败时，再重启 App 或眼镜。

## 图片请求失败

Bridge 支持 `http(s)` 图片 URL 和 `data:` URL，单张图片上限 5 MB。

检查日志中是否有：

- 图片下载超时或非 200
- 图片大于 5 MB
- 视觉模型不支持图片输入
- 远端图片 URL 需要额外登录鉴权

## 修改配置没有生效

代码使用项目根目录 `.env`。systemd 的 `WorkingDirectory` 必须指向正确项目目录：

```bash
systemctl cat rokid-hermes-bridge
pwd
```

修改后：

```bash
python scripts/doctor.py
sudo systemctl restart rokid-hermes-bridge
```

## 收集不含密钥的诊断信息

提交 Issue 前可以提供：

```bash
python --version
git rev-parse HEAD
sudo systemctl status rokid-hermes-bridge --no-pager
sudo journalctl -u rokid-hermes-bridge -n 100 --no-pager
curl -i http://127.0.0.1:8900/health
```

发出前删除：

- Authorization header
- `.env` 内容
- API Key、AK、Cookie
- 用户语音正文、精确位置和照片 URL
- 服务器公网 IP（若不希望公开）
