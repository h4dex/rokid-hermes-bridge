# 零基础完整教程

这份教程默认你第一次接触 Linux 服务器。每一步都给出“做什么、为什么、看到什么算成功”。如果你已经熟悉服务器，可以直接看 [腾讯云部署](tencent-cloud.md)。

## 最终要完成什么

你不是把眼镜直接连到腾讯云 IP，而是搭出下面这条链路：

```text
眼镜 -> Rokid AI App -> 灵珠平台 -> HTTPS 域名 -> Bridge -> Hermes Gateway
```

其中：

- **Hermes Agent**：你的 AI 助手，负责模型、工具、MCP 和 Skills。
- **Hermes Gateway**：Hermes 提供的 OpenAI 兼容 HTTP 接口，通常监听 `8642`。
- **Bridge**：把灵珠平台的请求格式翻译成 Hermes Gateway 能理解的格式，监听 `8900`。
- **Nginx**：负责 HTTPS 证书和公网入口，只对外开放 `443`。
- **灵珠平台**：Rokid 官方平台，把眼镜的语音或照片发送到你的公网 Bridge。

## 开始前的清单

准备好：

- 腾讯云服务器公网 IP。
- 登录服务器的用户名，常见是 `ubuntu` 或 `root`。
- SSH 密码或私钥。
- 一个域名，例如 `rokid.example.com`。
- 域名管理权限，可以添加 DNS 记录。
- Hermes 已经能在腾讯云服务器上正常聊天。
- Rokid 眼镜和可登录灵珠平台的 Rokid 账号。

还没有域名时，可以先完成到“本机健康检查”，最后改用 [Cloudflare Tunnel](cloudflare-tunnel.md)。

## 第 1 步：连接腾讯云服务器

Windows 打开 PowerShell，macOS 打开“终端”，输入：

```bash
ssh ubuntu@你的服务器公网IP
```

例如：

```bash
ssh ubuntu@203.0.113.10
```

第一次连接会询问是否信任主机，输入 `yes`。随后输入密码；输入密码时屏幕不会显示字符，这是正常现象。

如果你的用户名是 `root`，改成：

```bash
ssh root@你的服务器公网IP
```

看到类似 `ubuntu@server:~$` 的提示符，说明已经进入服务器。

## 第 2 步：确认 Hermes Gateway 在运行

执行：

```bash
curl -i http://127.0.0.1:8642/health
```

只要收到 HTTP 响应，而不是 `Connection refused`，就说明端口可访问。某些 Hermes 版本可能没有 `/health` 路由并返回 `404`，这不代表 Gateway 一定坏了；继续运行：

```bash
ss -lntp | grep 8642
```

有输出说明有程序正在监听 `8642`。

没有输出时，先确认 Hermes 的部署方式：

```bash
systemctl list-units --type=service | grep -i hermes
docker ps --format 'table {{.Names}}\t{{.Ports}}' | grep -i hermes
```

如果仍然找不到，先修复 Hermes Gateway，再部署 Bridge。Bridge 不是另一个模型服务，它离不开 Gateway。

## 第 3 步：安装基础软件

Ubuntu/Debian：

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip curl nginx
```

CentOS/Rocky Linux：

```bash
sudo dnf install -y git python3 python3-pip curl nginx
```

确认 Python 版本：

```bash
python3 --version
```

必须是 Python 3.10 或更高版本。

## 第 4 步：下载 Bridge

```bash
cd ~
git clone https://github.com/h4dex/rokid-hermes-bridge.git
cd rokid-hermes-bridge
```

如果提示目录已经存在，不要反复克隆。进入原目录并更新：

```bash
cd ~/rokid-hermes-bridge
git pull
```

## 第 5 步：创建 Python 环境

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

命令行前面出现 `(.venv)`，表示虚拟环境已启用。它把项目依赖与服务器上的其他 Python 程序隔离开。

## 第 6 步：填写配置

复制模板：

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

编辑成：

```dotenv
HERMES_GATEWAY_URL=http://127.0.0.1:8642
HERMES_MODEL=你的模型名
ROKID_AK=你自己生成的随机字符串
BRIDGE_PORT=8900
HERMES_API_KEY=Hermes的API_SERVER_KEY
```

生成 `ROKID_AK`：

```bash
openssl rand -hex 32
```

复制结果到 `.env`，不要把命令本身写进 `.env`。

`HERMES_API_KEY` 必须与 Hermes Gateway 使用的 `API_SERVER_KEY` 完全相同。找不到时查看 [配置逐项说明](configuration.md)，或者让服务器上的 Hermes 使用 [部署 Skill](ask-hermes-to-deploy.md) 帮你定位。不要把密钥发送给陌生人。

在 nano 中按 `Ctrl+O` 保存，按回车确认文件名，再按 `Ctrl+X` 退出。

## 第 7 步：运行配置检查

```bash
python scripts/doctor.py --skip-network
```

全部显示 `[OK]` 才继续。检查器不会打印任何密钥。

再检查网络：

```bash
python scripts/doctor.py
```

如果 Gateway 网络检查失败，查看 [配置拓扑](configuration.md#hermes-和-bridge-不在同一种部署方式中)。

## 第 8 步：手动启动一次

```bash
python src/main.py
```

看到下面两类信息表示 Bridge 已启动：

```text
Rokid -> Hermes Bridge 启动 on port 8900
Uvicorn running on http://0.0.0.0:8900
```

保持这个窗口不要关闭，再打开第二个 SSH 窗口：

```bash
curl http://127.0.0.1:8900/health
```

预期：

```json
{"status":"ok","service":"hermes-bridge","version":"3.0.0"}
```

回到第一个窗口按 `Ctrl+C` 停止手动服务。

## 第 9 步：安装为后台服务

在项目目录执行：

```bash
sudo bash scripts/install-linux.sh --service-user "$USER"
```

查看状态：

```bash
sudo systemctl status rokid-hermes-bridge --no-pager
```

看到 `active (running)` 表示成功。以后服务器重启，Bridge 会自动启动。

常用命令：

```bash
sudo systemctl restart rokid-hermes-bridge
sudo systemctl stop rokid-hermes-bridge
sudo journalctl -u rokid-hermes-bridge -f
```

## 第 10 步：把域名指向腾讯云

进入域名服务商的 DNS 管理页面，添加一条记录：

| 类型 | 主机记录 | 记录值 |
| --- | --- | --- |
| A | `rokid` | 你的腾讯云公网 IP |

如果域名是 `example.com`，最终地址就是 `rokid.example.com`。

等待 DNS 生效后检查：

```bash
ping -c 1 rokid.example.com
```

显示的 IP 应与腾讯云公网 IP 一致。部分服务器禁用 ping 时，可以用：

```bash
getent hosts rokid.example.com
```

## 第 11 步：配置腾讯云安全组

在腾讯云控制台打开服务器实例的“安全组”，保留或添加：

| 端口 | 来源 | 用途 |
| --- | --- | --- |
| `22` | 你自己的公网 IP | SSH 管理 |
| `80` | `0.0.0.0/0` | 首次签发 HTTPS 证书 |
| `443` | `0.0.0.0/0` | 灵珠平台访问 |

不要开放 `8642` 和 `8900`。它们只供服务器内部使用。

## 第 12 步：配置 Nginx 和 HTTPS

详细命令在 [腾讯云部署](tencent-cloud.md#第-6-步配置-nginx)。完成后必须能从你自己的电脑访问：

```bash
curl https://rokid.example.com/health
```

浏览器也可以打开 `https://rokid.example.com/health`。必须是 `https://`，不能使用裸 IP 或自签名证书。

## 第 13 步：配置灵珠平台

打开 [Rokid 灵珠平台](https://agent-develop.rokid.com/)：

1. 创建三方智能体。
2. 类型选择“自定义智能体”。
3. URL 填 `https://rokid.example.com/api/sse`。
4. 鉴权方式选择 `Bearer Token`。
5. AK 填 `.env` 中的 `ROKID_AK`，不能填 `HERMES_API_KEY`。
6. 保存，不要提审。

Rokid AI App 与灵珠平台使用同一账号，然后同步或选择新建的智能体。

## 第 14 步：端到端验证

先从服务器外部模拟灵珠请求，命令见 [腾讯云部署：端到端测试](tencent-cloud.md#第-8-步端到端测试)。测试通过后再戴上眼镜讲话。

排查时按顺序检查：

```text
Bridge 本机健康 -> Hermes Gateway -> 公网健康 -> 模拟 SSE -> 灵珠平台 -> 眼镜
```

不要一上来就反复重启眼镜。链路有六层，按顺序测通常五分钟就能找到问题。

## 先在本机试运行（可选）

Windows PowerShell：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
python scripts\doctor.py --skip-network
python src\main.py
```

访问 `http://127.0.0.1:8900/health`。这只能证明 Bridge 能运行；灵珠平台无法访问你的 `localhost`，接眼镜仍需要公网 HTTPS。

## 完成标准

以下五项全部成立，才算真正部署完成：

- `curl http://127.0.0.1:8642/health` 能访问 Gateway，或端口检查正常。
- `curl http://127.0.0.1:8900/health` 返回 `status: ok`。
- `curl https://你的域名/health` 返回 `status: ok`。
- 模拟 `/api/sse` 请求能流式返回 Hermes 的回答。
- 眼镜通过同一 Rokid 账号调用自定义智能体并收到回复。
