# 配置逐项说明

Bridge 从项目根目录的 `.env` 读取配置。先复制模板：

```bash
cp .env.example .env
chmod 600 .env
```

`.env` 只写 `键=值`，等号两边不要加空格。除非值本身包含特殊字符，一般不需要引号。

## 配置总表

| 配置 | 必须 | 是否秘密 | 说明 |
| --- | --- | --- | --- |
| `HERMES_GATEWAY_URL` | 是 | 否 | Hermes Gateway 基础地址，不包含 `/v1/chat/completions` |
| `HERMES_MODEL` | 是 | 否 | Gateway 接受的模型名 |
| `HERMES_API_KEY` | 是 | 是 | 必须与 Hermes 的 `API_SERVER_KEY` 一致 |
| `ROKID_AK` | 是 | 是 | Bridge 与灵珠平台之间单独使用的随机密钥 |
| `BRIDGE_PORT` | 否 | 否 | Bridge 监听端口，默认 `8900` |
| `ENABLE_MEMORY_EXTRACTOR` | 否 | 否 | 是否启用 Mnemosyne 记忆提取，默认关闭 |
| `MEMORY_BACKEND` | 否 | 否 | 记忆后端，当前支持 `mnemosyne` |

## HERMES_GATEWAY_URL

不要填写完整接口路径。正确：

```dotenv
HERMES_GATEWAY_URL=http://127.0.0.1:8642
```

错误：

```dotenv
HERMES_GATEWAY_URL=http://127.0.0.1:8642/v1/chat/completions
```

Bridge 会自动追加 `/v1/chat/completions`。

常见情况：

| 部署关系 | 推荐值 |
| --- | --- |
| Hermes 与 Bridge 都在同一台宿主机 | `http://127.0.0.1:8642` |
| Hermes 在同一腾讯云 VPC 的另一台机器 | `http://Hermes内网IP:8642` |
| Bridge 在 Docker，Hermes 在 Linux 宿主机 | `http://host.docker.internal:8642`，Linux Compose 还需 `host-gateway` |
| 两者在同一个 Docker Compose 网络 | `http://Hermes服务名:8642` |
| Hermes 只能通过公网域名访问 | `https://hermes.example.com`，但优先改用内网 |

## HERMES_API_KEY

它对应 Hermes Gateway 环境中的 `API_SERVER_KEY`。两边必须逐字符一致。

原生安装常见位置：

```bash
nano ~/.hermes/.env
```

搜索：

```text
API_SERVER_KEY=...
```

不要运行会把密钥留在共享日志或截图中的命令。可以直接在服务器编辑器中读取并填入 Bridge 的 `.env`。

Docker 部署可以先确认变量是否存在，而不打印值：

```bash
docker inspect hermes --format '{{range .Config.Env}}{{println .}}{{end}}' \
  | grep -q '^API_SERVER_KEY=' && echo 'API_SERVER_KEY 已配置'
```

容器名不是 `hermes` 时，先运行 `docker ps --format '{{.Names}}'` 找到真实名称。

不要把 `HERMES_API_KEY` 填到灵珠平台。它只用于 Bridge 调用 Hermes。

## ROKID_AK

这是你自己生成的 Bridge 入口密钥，不是 Rokid 账号密码，也不是 Hermes Key。

Linux/macOS：

```bash
openssl rand -hex 32
```

Windows PowerShell：

```powershell
[Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32)).ToLower()
```

生成后：

1. 写入 Bridge `.env` 的 `ROKID_AK`。
2. 在灵珠平台选择 `Bearer Token`。
3. 把同一个值填入灵珠平台 AK。

两处不一致时，公网请求会返回 `401 Unauthorized`。

## HERMES_MODEL

这个值必须是 Hermes Gateway 当前能够处理的模型名。它不是随便填写的展示名称。

寻找方式：

- 查看 Hermes 当前会话或 Gateway 配置使用的默认模型。
- 运行 `hermes config show`，查看当前 provider/model 配置。
- 查看 Hermes Gateway 启动日志中的模型信息。
- 直接问服务器上的 Hermes：“当前 Gateway 的 OpenAI 兼容接口应该使用哪个 model 值？只告诉我模型名，不显示任何密钥。”

如果模型名错误，Bridge 健康检查仍可能成功，但实际对话会失败。应使用 `scripts/test_sse.py` 做端到端测试。

## BRIDGE_PORT

默认：

```dotenv
BRIDGE_PORT=8900
```

生产环境通常无需修改。`8900` 不应该在腾讯云安全组中直接开放；Nginx 或 Cloudflare Tunnel 从本机访问它。

## 可选记忆提取

默认关闭：

```dotenv
ENABLE_MEMORY_EXTRACTOR=false
```

开启需要服务器已安装并配置 Mnemosyne：

```dotenv
ENABLE_MEMORY_EXTRACTOR=true
MEMORY_BACKEND=mnemosyne
```

不确定时保持关闭。Hermes Gateway 本身已经通过 `X-Hermes-Session-Id` 管理会话上下文；记忆提取不是眼镜连接成功的前置条件。

## Hermes 和 Bridge 不在同一种部署方式中

### Hermes 在 Docker，Bridge 在宿主机

先看 Hermes 是否把端口发布给宿主机：

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

若看到类似 `127.0.0.1:8642->8642/tcp`，Bridge 使用：

```dotenv
HERMES_GATEWAY_URL=http://127.0.0.1:8642
```

若只有 `8642/tcp`，端口没有发布。可以在 Compose 中添加只绑定本机的端口：

```yaml
ports:
  - "127.0.0.1:8642:8642"
```

然后重新创建 Hermes 容器。不要绑定成 `0.0.0.0:8642:8642`。

### Bridge 在 Windows，Hermes 在腾讯云

Bridge 必须通过腾讯云的私网 VPN 或 Hermes 公网 HTTPS 地址访问 Gateway，同时 Bridge 自己还要通过 Tunnel 暴露给灵珠平台。链路更长，也依赖 Windows 一直开机。更推荐把 Bridge 移到腾讯云与 Hermes 同机。

### Hermes 与 Bridge 在不同云服务器

优先使用同一 VPC 的内网 IP，并在安全组中只允许 Bridge 服务器访问 Hermes 的 `8642`。不要对整个公网开放 Gateway。

## 修改后的操作

每次修改 `.env`：

```bash
python scripts/doctor.py
sudo systemctl restart rokid-hermes-bridge
sudo systemctl status rokid-hermes-bridge --no-pager
```

`.env` 已被 Git 忽略。提交前仍建议检查：

```bash
git status --short
```

输出中不应出现 `.env`。
