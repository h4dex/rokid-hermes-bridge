# 开机自启动

生产环境建议使用操作系统服务管理器，而不是 `nohup`、`screen` 或一直开着 SSH。

## Linux systemd（推荐）

项目提供自动安装脚本：

```bash
sudo bash scripts/install-linux.sh --service-user "$USER"
```

它会创建 `rokid-hermes-bridge.service`，启用开机启动并立即启动。模板位于 `deploy/systemd/rokid-hermes-bridge.service`。

常用命令：

```bash
sudo systemctl status rokid-hermes-bridge --no-pager
sudo systemctl restart rokid-hermes-bridge
sudo systemctl stop rokid-hermes-bridge
sudo systemctl enable rokid-hermes-bridge
sudo systemctl disable rokid-hermes-bridge
sudo journalctl -u rokid-hermes-bridge -f
```

修改 `.env` 后必须重启服务：

```bash
python scripts/doctor.py
sudo systemctl restart rokid-hermes-bridge
```

## macOS launchd

先确认手动启动成功，并记录项目的绝对路径与虚拟环境 Python 路径：

```bash
pwd
realpath .venv/bin/python
```

创建 `~/Library/LaunchAgents/com.hermes.rokid-bridge.plist`，把 `/Users/YOU/rokid-hermes-bridge` 替换为真实绝对路径：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key>
  <string>com.hermes.rokid-bridge</string>
  <key>ProgramArguments</key>
  <array>
    <string>/Users/YOU/rokid-hermes-bridge/.venv/bin/python</string>
    <string>/Users/YOU/rokid-hermes-bridge/src/main.py</string>
  </array>
  <key>WorkingDirectory</key>
  <string>/Users/YOU/rokid-hermes-bridge</string>
  <key>RunAtLoad</key>
  <true/>
  <key>KeepAlive</key>
  <true/>
  <key>StandardOutPath</key>
  <string>/Users/YOU/Library/Logs/rokid-hermes-bridge.log</string>
  <key>StandardErrorPath</key>
  <string>/Users/YOU/Library/Logs/rokid-hermes-bridge.log</string>
</dict>
</plist>
```

加载：

```bash
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.hermes.rokid-bridge.plist
launchctl kickstart -k gui/$(id -u)/com.hermes.rokid-bridge
```

查看：

```bash
launchctl print gui/$(id -u)/com.hermes.rokid-bridge
tail -f ~/Library/Logs/rokid-hermes-bridge.log
```

## Windows 任务计划程序

先在 PowerShell 验证：

```powershell
Set-Location E:\path\to\rokid-hermes-bridge
.\.venv\Scripts\python.exe src\main.py
```

然后在“任务计划程序”中创建任务：

- 触发器：系统启动时，或用户登录时。
- 程序：`E:\path\to\rokid-hermes-bridge\.venv\Scripts\python.exe`
- 参数：`src\main.py`
- 起始于：`E:\path\to\rokid-hermes-bridge`
- 勾选失败后重新启动。

Windows 本地部署还需要稳定的 Cloudflare Tunnel；电脑睡眠或关机会让眼镜失去连接。长期使用更推荐腾讯云/Linux。
