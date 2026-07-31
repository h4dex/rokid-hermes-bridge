# Rokid Hermes Bridge

把 Rokid AR 眼镜通过灵珠平台接入你自己的 Hermes Agent。眼镜负责听和看，Hermes 负责思考、调用 MCP/Skills，并把回答流式返回到眼镜。

> 本项目基于 [xingdongcai/rokid-hermes-bridge](https://github.com/xingdongcai/rokid-hermes-bridge) 二次整理和增强。原项目作者与 MIT 许可信息保留在 [LICENSE](LICENSE) 和 [NOTICE](NOTICE) 中，感谢原作者完成核心桥接协议与实现。

<img src="images/demo-in-car.jpg" width="50%" alt="Rokid 眼镜连接 Hermes 的实拍演示">

## 先看结论

眼镜不能直接连接 Hermes。完整链路是：

```text
Rokid 眼镜
  -> Rokid AI App
  -> Rokid 灵珠平台
  -> 公网 HTTPS 地址 /api/sse
  -> Rokid Hermes Bridge
  -> Hermes Gateway /v1/chat/completions
  -> LLM、MCP 和 Skills
```

如果你的 Hermes 已部署在腾讯云，推荐把 Bridge 也放在同一台腾讯云服务器：

- Bridge 访问 Hermes：`http://127.0.0.1:8642`
- Nginx 对公网提供：`https://你的域名/api/sse`
- 腾讯云安全组只开放 `443`，不要公开 `8642` 和 `8900`
- 灵珠平台只保存 Bridge 公网 URL 和一段独立的 `ROKID_AK`

第一次部署，请直接阅读 [零基础完整教程](docs/beginner-guide.md)。它从“什么是 SSH”开始写，不要求你预先懂 Linux、Nginx 或环境变量。

## 我该选哪种部署方式

| 你的情况 | 推荐方式 | 教程 |
| --- | --- | --- |
| Hermes 已在腾讯云/Linux 服务器 | Bridge 部署在同一台服务器，Nginx 提供 HTTPS | [腾讯云部署](docs/tencent-cloud.md) |
| Hermes 在家里电脑或 Mac | Bridge 与 Hermes 同机，使用 Cloudflare Tunnel | [Cloudflare Tunnel](docs/cloudflare-tunnel.md) |
| 只想先在 Windows 验证代码 | 本机虚拟环境启动，不接眼镜公网链路 | [零基础教程：本地测试](docs/beginner-guide.md#先在本机试运行可选) |
| 想让 Hermes 自己处理部署 | 安装仓库内置的部署 Skill | [让 Hermes 自动部署](docs/ask-hermes-to-deploy.md) |

## 开始前准备

必须具备：

- 支持 Rokid AI App 的 Rokid 眼镜
- 一个能登录 [Rokid 灵珠平台](https://agent-develop.rokid.com/) 的账号
- 已运行并开放 OpenAI 兼容 Gateway 的 Hermes Agent
- Python 3.10 或更高版本
- 一个公网 HTTPS 域名，或 Cloudflare Tunnel

你需要找到四个配置值：

| 配置 | 示例 | 从哪里获得 |
| --- | --- | --- |
| `HERMES_GATEWAY_URL` | `http://127.0.0.1:8642` | Hermes Gateway 的地址 |
| `HERMES_API_KEY` | 一段私密字符串 | Hermes 环境中的 `API_SERVER_KEY` |
| `HERMES_MODEL` | `mimo-v2.5` | Hermes 当前 Gateway 接受的模型名 |
| `ROKID_AK` | 自己生成的随机字符串 | `openssl rand -hex 32` |

不知道这些值在哪里时，查看 [配置逐项说明](docs/configuration.md)，或者把任务交给 [部署 Skill](docs/ask-hermes-to-deploy.md)。不要把真实密钥贴到 GitHub Issue、截图或聊天消息里。

## 五分钟启动 Bridge

下面假设 Hermes 与 Bridge 在同一台 Linux 服务器。

```bash
git clone https://github.com/h4dex/rokid-hermes-bridge.git
cd rokid-hermes-bridge

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
nano .env
```

最小 `.env`：

```dotenv
HERMES_GATEWAY_URL=http://127.0.0.1:8642
HERMES_MODEL=你的模型名
HERMES_API_KEY=与_Hermes_API_SERVER_KEY_相同的值
ROKID_AK=你自己生成的随机字符串
BRIDGE_PORT=8900
```

先检查配置，不显示密钥：

```bash
python scripts/doctor.py --skip-network
```

启动：

```bash
python src/main.py
```

另开一个 SSH 窗口验证：

```bash
curl http://127.0.0.1:8900/health
```

预期返回：

```json
{"status":"ok","service":"hermes-bridge","version":"3.0.0"}
```

生产环境不要一直开着 SSH 窗口。使用项目提供的 systemd 安装脚本：

```bash
sudo bash scripts/install-linux.sh --service-user "$USER"
```

完整的域名、HTTPS、Nginx 和腾讯云安全组配置见 [腾讯云部署教程](docs/tencent-cloud.md)。

## 接入灵珠平台

Bridge 获得公网 HTTPS 地址后：

1. 打开 [Rokid 灵珠平台](https://agent-develop.rokid.com/)。
2. 创建“三方智能体”，类型选择“自定义智能体”。
3. URL 填写 `https://你的域名/api/sse`。
4. 鉴权方式选择 `Bearer Token`。
5. AK 填写与 Bridge `.env` 中完全一致的 `ROKID_AK`。
6. 保存后先自己测试，不要点击“提审”。未提审的智能体仍可由创建者本人使用。
7. Rokid AI App 和灵珠平台使用同一个 Rokid 账号，在 App 中同步或选择刚创建的智能体。

配置示例：

<img src="images/lingzhu-config.jpg" width="50%" alt="Rokid 灵珠平台配置示例">

公网端到端测试命令见 [腾讯云部署教程](docs/tencent-cloud.md#第-8-步端到端测试)。

## 让 Hermes 自己部署

Hermes Agent 新版本支持从 GitHub 安装 Skill：

```bash
hermes skills install h4dex/rokid-hermes-bridge/skills/deploy-rokid-hermes-bridge
```

打开一个新会话，然后输入：

```text
/deploy-rokid-hermes-bridge

请检查当前服务器上的 Hermes Gateway，并把 Rokid Hermes Bridge 部署好。
优先使用同机内网连接，只公开 HTTPS 443。不要在输出中显示任何密钥。
遇到域名、DNS 或 Rokid AK 等无法推断的值时再问我。
```

Skill 会先审计环境、备份现有配置，再安装 Bridge、systemd 和反向代理，最后逐层验证。详细说明见 [让 Hermes 自动部署](docs/ask-hermes-to-deploy.md)。

## 功能

- 灵珠 SSE 协议适配与心跳保活
- Hermes Gateway 流式响应转发
- `X-Hermes-Session-Id` 多轮会话管理
- 眼镜拍照转视觉模型输入
- 自动去除不适合语音播报的 Markdown
- 时间、位置、天气、电量等眼镜上下文注入
- Gateway 短暂失败自动重试
- 可选的 Mnemosyne 记忆提取
- 默认拒绝未配置鉴权的 `/api/sse`
- 配置自检、systemd 与 Nginx 部署模板

## 文档导航

| 文档 | 适合解决什么问题 |
| --- | --- |
| [零基础完整教程](docs/beginner-guide.md) | 第一次使用服务器，想逐条照做 |
| [配置逐项说明](docs/configuration.md) | 不知道 URL、模型名和密钥从哪里找 |
| [腾讯云部署](docs/tencent-cloud.md) | Hermes 已经部署在腾讯云 |
| [让 Hermes 自动部署](docs/ask-hermes-to-deploy.md) | 让 Agent 自己检查和配置服务器 |
| [Cloudflare Tunnel](docs/cloudflare-tunnel.md) | 没有公网服务器或不想开放入站端口 |
| [开机自启动](docs/autostart.md) | systemd、macOS launchd 和 Windows 启动 |
| [故障排查](docs/troubleshooting.md) | 眼镜没回复、401、502、超时 |
| [灵珠 SSE 协议](docs/lingzhu-protocol.md) | 开发和调试协议 |

## 安全提醒

- 不要提交 `.env`；项目已在 `.gitignore` 中排除它。
- 不要把 Hermes 的 `8642` 和 Bridge 的 `8900` 直接暴露到公网。
- 公网只开放 Nginx/Cloudflare 的 HTTPS `443`。
- `ROKID_AK` 与 `HERMES_API_KEY` 必须使用不同的值。
- Bridge 日志默认不再记录完整请求正文，但故障截图仍应检查是否包含密钥和位置等隐私信息。
- 修改配置后运行 `python scripts/doctor.py`，再重启服务。

## 项目结构

```text
.
├── src/                         # Bridge 服务源码
├── scripts/                     # 安装、自检和端到端测试工具
├── deploy/                      # systemd 与 Nginx 模板
├── docs/                        # 面向用户的完整文档
├── skills/
│   └── deploy-rokid-hermes-bridge/  # Hermes/Codex 部署 Skill
├── tests/                       # 自动化测试
├── .env.example                 # 配置模板，不含真实密钥
└── requirements.txt
```

## 参考与许可

核心桥接实现来源于 [xingdongcai/rokid-hermes-bridge](https://github.com/xingdongcai/rokid-hermes-bridge)，本仓库在其基础上补充了新手文档、部署工具、配置校验、测试和部署 Skill。项目使用 MIT License，完整归属声明见 [NOTICE](NOTICE)。
