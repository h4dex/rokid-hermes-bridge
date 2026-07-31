# 让 Hermes 自动部署 Bridge

这个仓库提供 `deploy-rokid-hermes-bridge` Skill，让服务器上的 Hermes Agent 自己识别部署方式、寻找 Gateway、配置 Bridge，并逐层验证。

它适合以下情况：

- 你知道 Hermes 已经能运行，但不熟悉 Linux、systemd 或 Nginx。
- Hermes 在 Docker 中，不确定 Bridge 应该填哪个地址。
- 已经部署过一次，希望 Hermes 检查并修复。

Hermes 无法凭空知道你的域名、DNS 管理权限或 Rokid 账号，所以这些信息仍可能需要你确认。一个靠谱的自动部署助手应该知道什么时候停下来问，而不是勇敢地把服务器配置成抽象艺术。

## 第 1 步：安装 Skill

在 Hermes 所在服务器执行：

```bash
hermes skills install h4dex/rokid-hermes-bridge/skills/deploy-rokid-hermes-bridge
```

确认：

```bash
hermes skills list | grep deploy-rokid-hermes-bridge
```

如果当前会话已经打开，使用 `/reset` 开启新会话，或安装时增加 `--now`。

也可以先把仓库克隆下来，再手动复制：

```bash
mkdir -p ~/.hermes/skills/devops
cp -r skills/deploy-rokid-hermes-bridge ~/.hermes/skills/devops/
```

## 第 2 步：给 Hermes 明确任务

在 Hermes 会话中输入：

```text
/deploy-rokid-hermes-bridge

请在这台服务器上部署 Rokid Hermes Bridge。
先只读检查 Hermes Gateway 的部署方式、端口、服务用户和反向代理，不要猜配置。
优先让 Bridge 与 Hermes 走 localhost 或私网，只向公网开放 HTTPS 443。
任何命令都不要输出 API_SERVER_KEY、ROKID_AK 或其他密钥。
修改现有 Nginx、systemd、Docker Compose 或防火墙前先备份。
完成后依次验证 Gateway、Bridge 本机健康、公网健康和模拟 SSE 请求。
如果缺少域名、DNS 权限或 Rokid AK，再向我询问。
```

如果你已经知道域名，可以一起告诉它：

```text
公网域名是 rokid.example.com，DNS 已指向本机公网 IP。
Hermes 可以修改 Nginx 和 systemd，但不要改动现有 Hermes 模型配置。
```

不要把真实 Key 写在会话里。Skill 会指导 Hermes 从本机受保护的配置文件读取，或者让你在终端中自行填写。

## Hermes 应该自动完成什么

Skill 要求 Agent：

1. 确认操作系统、当前用户、磁盘空间和 Python 版本。
2. 识别 Hermes 是 systemd、Docker 还是其他方式运行。
3. 确认 Gateway 实际监听地址和端口。
4. 只检查 `API_SERVER_KEY` 是否存在，不把值打印出来。
5. 克隆或更新本仓库。
6. 创建 `.venv`、安装依赖并生成 `.env`。
7. 使用 `scripts/doctor.py` 校验配置。
8. 安装并启动 systemd 服务。
9. 备份后配置 Nginx/HTTPS，或者配置 Cloudflare Tunnel。
10. 逐层测试并给出不含密钥的结果摘要。

它不应该自动完成：

- 在不确认域名的情况下随便改 DNS。
- 把 `8642` 或 `8900` 开放给整个公网。
- 在日志或聊天中展示密钥。
- 自动点击灵珠平台“提审”。
- 为了让部署通过而关闭系统防火墙或 TLS 校验。

## 第 3 步：自己核验结果

即使由 Hermes 部署，也建议亲自运行：

```bash
sudo systemctl status rokid-hermes-bridge --no-pager
curl http://127.0.0.1:8900/health
curl https://你的域名/health
```

最后使用：

```bash
python scripts/test_sse.py --url https://你的域名/api/sse
```

工具会安全地从 `.env` 读取 `ROKID_AK`，不会把它放进命令历史。

## 更新 Skill

仓库更新后：

```bash
hermes skills check
hermes skills update deploy-rokid-hermes-bridge
```

也可以直接重新安装：

```bash
hermes skills install h4dex/rokid-hermes-bridge/skills/deploy-rokid-hermes-bridge --force
```

社区来源 Skill 会经过 Hermes 的安全扫描。安装前可运行 inspect：

```bash
hermes skills inspect h4dex/rokid-hermes-bridge/skills/deploy-rokid-hermes-bridge
```
