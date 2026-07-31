# 使用 Cloudflare Tunnel 提供公网 HTTPS

Cloudflare Tunnel 适合以下情况：

- Bridge 在家里的电脑上，没有固定公网 IP。
- 不想在腾讯云安全组开放 `80/443`。
- 域名已经托管到 Cloudflare。

灵珠平台需要稳定 URL，不要使用临时的 `trycloudflare.com` Quick Tunnel。临时 URL 重启就会变化。

## 前提

- Bridge 本机健康：`curl http://127.0.0.1:8900/health`
- 一个由 Cloudflare 管理 DNS 的域名
- 已安装 `cloudflared`

安装方式以 [Cloudflare 官方文档](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) 为准。安装后：

```bash
cloudflared --version
cloudflared tunnel login
```

登录命令会给出浏览器授权地址。

## 创建命名 Tunnel

```bash
cloudflared tunnel create rokid-hermes-bridge
```

记下输出中的 Tunnel ID。凭据文件通常位于：

```text
~/.cloudflared/<TUNNEL_ID>.json
```

创建 `~/.cloudflared/config.yml`：

```yaml
tunnel: <TUNNEL_ID>
credentials-file: /home/YOUR_USER/.cloudflared/<TUNNEL_ID>.json

ingress:
  - hostname: rokid.example.com
    service: http://127.0.0.1:8900
  - service: http_status:404
```

注意：

- 替换 Tunnel ID、Linux 用户名和域名。
- 最后一条 `http_status:404` 不能删除，且必须放在最后。
- 一个 Tunnel 可以增加多条 hostname，但每条路由的顺序很重要。

添加 DNS：

```bash
cloudflared tunnel route dns rokid-hermes-bridge rokid.example.com
```

前台试运行：

```bash
cloudflared tunnel run rokid-hermes-bridge
```

另开终端：

```bash
curl https://rokid.example.com/health
```

## 安装为后台服务

Linux：

```bash
sudo cloudflared service install
sudo systemctl enable --now cloudflared
sudo systemctl status cloudflared --no-pager
```

如果配置文件在普通用户目录，而 systemd 服务以 root 运行，需要确认服务命令明确使用该配置：

```bash
systemctl cat cloudflared
```

日志：

```bash
sudo journalctl -u cloudflared -f
```

## 灵珠平台配置

```text
URL: https://rokid.example.com/api/sse
鉴权: Bearer Token
AK: 与 Bridge .env 中 ROKID_AK 相同
```

端到端测试：

```bash
.venv/bin/python scripts/test_sse.py --url https://rokid.example.com/api/sse
```

## 腾讯云安全组

Tunnel 主动向 Cloudflare 建立出站连接，因此通常不需要给 Bridge 开放入站 `80/443`。仍然不要公开 `8642` 和 `8900`。

服务器必须允许正常的出站 HTTPS/QUIC。企业防火墙阻止 QUIC 时，cloudflared 会尝试回退；也可查看官方文档配置传输协议。

## 常见问题

### 公网返回 502

Tunnel 已连上 Cloudflare，但访问不了本机 Bridge：

```bash
curl http://127.0.0.1:8900/health
sudo systemctl status rokid-hermes-bridge --no-pager
```

### 公网返回 404

检查 hostname 是否拼写正确、DNS 路由是否已创建，以及对应 ingress 是否放在兜底规则之前。

### 修改配置没有生效

```bash
sudo systemctl restart cloudflared
sudo journalctl -u cloudflared -n 100 --no-pager
```

### SSE 一段时间后断开

Bridge 会发送心跳。确认 Tunnel 指向 Bridge 本身，不要再经过一个会缓冲响应的代理；如果还经过 Nginx，必须设置 `proxy_buffering off`。
