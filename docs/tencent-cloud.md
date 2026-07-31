# 腾讯云部署教程

本教程采用最稳妥的部署方式：Hermes Gateway 与 Bridge 位于同一台腾讯云 Linux 服务器，Nginx 只向公网开放 HTTPS。

```text
公网 443 -> Nginx -> 127.0.0.1:8900 Bridge -> 127.0.0.1:8642 Hermes Gateway
```

如果你第一次使用 SSH、nano 或 DNS，先看 [零基础完整教程](beginner-guide.md)。

## 第 1 步：确认服务器条件

推荐环境：

- Ubuntu 22.04/24.04 或 Debian 12
- Python 3.10+
- 至少 1 GB 可用内存
- Hermes Gateway 已运行
- 域名已备案或满足你的服务器地域与接入要求

检查：

```bash
python3 --version
df -h /
free -h
ss -lntp | grep 8642
```

腾讯云中国大陆地域使用域名提供公网服务时，可能涉及 ICP 备案要求。是否需要备案取决于服务器地域和接入方式；这不是 Bridge 本身的限制。

## 第 2 步：下载和安装依赖

```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip curl nginx

cd ~
git clone https://github.com/h4dex/rokid-hermes-bridge.git
cd rokid-hermes-bridge

python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 第 3 步：配置 Bridge

```bash
cp .env.example .env
chmod 600 .env
nano .env
```

同机部署示例：

```dotenv
HERMES_GATEWAY_URL=http://127.0.0.1:8642
HERMES_MODEL=你的Hermes模型名
ROKID_AK=使用openssl生成的随机字符串
BRIDGE_PORT=8900
HERMES_API_KEY=与Hermes的API_SERVER_KEY相同
```

生成 Rokid AK：

```bash
openssl rand -hex 32
```

配置来源和 Docker 场景见 [配置逐项说明](configuration.md)。

## 第 4 步：运行自检

```bash
.venv/bin/python scripts/doctor.py
```

自检会验证：

- Python 和项目文件是否完整
- 必填配置是否为空或仍为示例值
- 密钥长度是否合理，但不会打印密钥
- Gateway 主机和端口是否可达
- `.env` 文件权限是否安全

## 第 5 步：安装 systemd 服务

自动安装：

```bash
sudo bash scripts/install-linux.sh --service-user "$USER"
```

脚本会：

1. 安装 Python 依赖。
2. 再次检查 `.env`。
3. 备份同名的旧 systemd unit。
4. 写入并启动 `rokid-hermes-bridge.service`。
5. 检查本机 `/health`。

查看：

```bash
sudo systemctl status rokid-hermes-bridge --no-pager
sudo journalctl -u rokid-hermes-bridge -n 100 --no-pager
curl http://127.0.0.1:8900/health
```

如需手动安装，可复制 [systemd 模板](../deploy/systemd/rokid-hermes-bridge.service)，把用户名和项目路径替换成真实值。

## 第 6 步：配置 Nginx

假设域名是 `rokid.example.com`。

复制模板：

```bash
sudo cp deploy/nginx/rokid-hermes-bridge.conf /etc/nginx/sites-available/rokid-hermes-bridge
sudo nano /etc/nginx/sites-available/rokid-hermes-bridge
```

把 `YOUR_DOMAIN` 改为真实域名。模板的核心配置如下：

```nginx
location / {
    proxy_pass http://127.0.0.1:8900;
    proxy_http_version 1.1;

    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 300s;
    proxy_send_timeout 300s;
    gzip off;
}
```

`proxy_buffering off` 很重要。没有它，Nginx 可能攒够一批文本才发给眼镜，看起来就像 Hermes 卡住了。

启用站点：

```bash
sudo ln -s /etc/nginx/sites-available/rokid-hermes-bridge /etc/nginx/sites-enabled/rokid-hermes-bridge
sudo nginx -t
sudo systemctl reload nginx
```

如果软链接已经存在，不要重复创建；直接运行后两条命令。

## 第 7 步：配置 DNS、HTTPS 和安全组

在域名 DNS 控制台添加 A 记录：

```text
rokid.example.com -> 腾讯云公网 IP
```

腾讯云安全组：

| 端口 | 来源 | 备注 |
| --- | --- | --- |
| 22 | 你的固定公网 IP | SSH，尽量不要对所有人开放 |
| 80 | `0.0.0.0/0` | Let's Encrypt 验证和 HTTP 跳转 |
| 443 | `0.0.0.0/0` | 灵珠平台 HTTPS 入口 |

不要添加公网 `8642` 或 `8900` 规则。

安装证书：

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d rokid.example.com
```

Certbot 会修改 Nginx 配置并启用 HTTPS。检查：

```bash
sudo nginx -t
sudo systemctl reload nginx
curl https://rokid.example.com/health
```

预期返回 Bridge 的 `status: ok`。证书续期测试：

```bash
sudo certbot renew --dry-run
```

如果服务器启用了 UFW：

```bash
sudo ufw allow 'Nginx Full'
sudo ufw status
```

## 第 8 步：端到端测试

项目脚本会从 `.env` 安全读取 `ROKID_AK`，不会把 Key 留在 shell 历史：

```bash
.venv/bin/python scripts/test_sse.py \
  --url https://rokid.example.com/api/sse \
  --text "请只回答：连接成功"
```

成功输出类似：

```text
请求：https://rokid.example.com/api/sse
回答：连接成功
结果：SSE 流式协议测试通过。
```

这个测试同时验证：

- 公网 DNS 和 TLS
- Nginx SSE 转发
- `ROKID_AK` 鉴权
- Bridge 请求转换
- Hermes Gateway Key 和模型
- 流式结束事件

## 第 9 步：配置灵珠平台

1. 打开 [Rokid 灵珠平台](https://agent-develop.rokid.com/)。
2. 创建三方智能体，选择“自定义智能体”。
3. URL：`https://rokid.example.com/api/sse`。
4. 鉴权：`Bearer Token`。
5. AK：Bridge `.env` 中的 `ROKID_AK`。
6. 保存后自己测试，不要提审。

眼镜与 Rokid AI App 使用同一账号。平台配置图见项目 README。

## Hermes 在 Docker 中

Bridge 可以继续运行在宿主机。先检查端口映射：

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
```

推荐只发布到本机：

```yaml
ports:
  - "127.0.0.1:8642:8642"
```

Bridge 仍使用：

```dotenv
HERMES_GATEWAY_URL=http://127.0.0.1:8642
```

修改 Hermes Compose 前先备份文件，并确认现有容器的启动命令、卷挂载和环境变量。部署 Skill 会把这一项作为高风险变更，先检查再修改。

## 更新版本

```bash
cd ~/rokid-hermes-bridge
git pull --ff-only
source .venv/bin/activate
pip install -r requirements.txt
python scripts/doctor.py
sudo systemctl restart rokid-hermes-bridge
curl http://127.0.0.1:8900/health
```

查看更新后的日志：

```bash
sudo journalctl -u rokid-hermes-bridge -n 100 --no-pager
```

## 回滚

更新前记录当前提交：

```bash
git rev-parse HEAD
```

出现问题时，优先查看日志并修复配置。确需回滚代码时：

```bash
git log --oneline -10
git switch --detach 旧提交SHA
sudo systemctl restart rokid-hermes-bridge
```

不要用 `git reset --hard`，它可能删除服务器上的本地改动。

## 不使用 Nginx

可以用 [Cloudflare Tunnel](cloudflare-tunnel.md) 将 `127.0.0.1:8900` 映射到稳定 HTTPS 域名。这样腾讯云无需开放 `80/443` 入站端口，但仍需要域名和 Cloudflare 账号。
