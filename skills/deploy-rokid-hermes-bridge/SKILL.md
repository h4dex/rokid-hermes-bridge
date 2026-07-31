---
name: deploy-rokid-hermes-bridge
description: Deploy, configure, verify, update, or repair h4dex/rokid-hermes-bridge on a Linux Hermes Agent host. Use when an agent needs to connect Rokid glasses through the Lingzhu platform to a local, Dockerized, or private-network Hermes Gateway; install the Bridge as a systemd service; configure Nginx or Cloudflare Tunnel for SSE over HTTPS; diagnose an existing deployment; or guide a beginner through unknown Gateway URLs, model names, API keys, domains, and ports without exposing secrets.
---

# Deploy Rokid Hermes Bridge

Deploy the Bridge only after identifying how Hermes Gateway actually runs. Prefer same-host or private-network traffic, expose only HTTPS, preserve existing configuration, and verify the full SSE path.

## Safety Contract

- Perform read-only discovery before changing services, files, firewall rules, DNS, or containers.
- Never print `API_SERVER_KEY`, `HERMES_API_KEY`, `ROKID_AK`, tokens, cookies, or complete `.env` files.
- Never commit `.env` or put a secret in a shell argument, chat message, screenshot, unit file, or Nginx config.
- Back up an existing `.env`, systemd unit, Nginx site, Cloudflare config, or Compose file before editing it.
- Preserve unrelated local changes. Do not use `git reset --hard`, force checkout, or destructive cleanup.
- Bind Gateway and Bridge to localhost/private networks when possible. Do not expose ports `8642` or `8900` to the public internet.
- Do not weaken TLS verification, disable the host firewall, or open broad security-group rules to make a test pass.
- Do not change the user's Hermes model/provider configuration unless explicitly requested.
- Do not submit the Rokid Lingzhu agent for review. The owner can use an unsubmitted agent privately.
- Ask before modifying an existing shared Nginx server block, Docker Compose stack, DNS record, or cloud security group when ownership is ambiguous.

## Phase 1: Discover

Run a read-only inventory and summarize it without secrets:

```bash
uname -a
id
python3 --version
df -h /
command -v git curl nginx cloudflared hermes || true
ss -lntp | grep -E ':(8642|8900)\b' || true
systemctl list-units --type=service --all | grep -i hermes || true
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}' 2>/dev/null || true
```

Inspect service definitions, Compose files, and process command lines only as needed. Check whether an `API_SERVER_KEY` assignment exists, but do not emit its value. Prefer structured dotenv parsing in a local script over `cat`, `env`, `docker inspect` output, or broad log dumps.

Determine:

1. Hermes runtime: native/systemd, Docker, or remote host.
2. Gateway host and port.
3. Whether the Gateway port is reachable from the intended Bridge runtime.
4. The service user and a durable project directory.
5. The current Hermes model name accepted by the Gateway.
6. Existing ingress: Nginx, Cloudflare Tunnel, or neither.
7. A stable HTTPS domain and whether DNS already resolves to this host.

Read [references/deployment-matrix.md](references/deployment-matrix.md) when selecting a topology or diagnosing Docker/network behavior.

## Phase 2: Resolve Unknowns

Infer only values that have direct local evidence. Ask the user for values that cannot be discovered safely:

- Public domain or the decision to use Cloudflare Tunnel.
- Permission to edit shared ingress or Compose configuration.
- Model name when no active config or successful request identifies it.
- Preferred Linux service user when multiple owners are plausible.
- Rokid account/platform actions that require the user's signed-in browser.

Generate a new `ROKID_AK` locally with `openssl rand -hex 32`. Store it directly in `.env`; do not display it in the report. The user may explicitly request a one-time display when they are ready to paste it into Lingzhu.

Reuse the Hermes `API_SERVER_KEY` as Bridge `HERMES_API_KEY` by copying it locally between protected files. Never ask the user to paste an existing Hermes key into chat.

## Phase 3: Acquire the Project

Default repository:

```text
https://github.com/h4dex/rokid-hermes-bridge.git
```

For a new install, clone into a durable directory owned by the service user. For an existing install:

1. Run `git status --short --branch`.
2. Preserve local changes and `.env`.
3. Fetch and use a fast-forward-only update when clean.
4. Stop and explain conflicts instead of overwriting them.

Confirm attribution files `LICENSE` and `NOTICE` remain present.

## Phase 4: Configure

Create a Python virtual environment and install declared dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

Create `.env` from `.env.example`, set mode `600`, and populate:

```dotenv
HERMES_GATEWAY_URL=http://127.0.0.1:8642
HERMES_MODEL=<verified-model-name>
HERMES_API_KEY=<copied-locally-from-API_SERVER_KEY>
ROKID_AK=<new-random-secret>
BRIDGE_PORT=8900
```

Use the topology matrix instead of assuming `127.0.0.1` from habit. In particular, `127.0.0.1` inside a container is the container itself.

Run before service installation:

```bash
.venv/bin/python scripts/doctor.py
```

Fix every `[FAIL]`. Explain `[WARN]` entries and resolve security warnings when feasible.

## Phase 5: Install the Service

Use the repository installer when systemd is available:

```bash
sudo bash scripts/install-linux.sh --service-user <verified-user>
```

The script validates configuration, backs up an existing unit, enables the service, and checks local health. If it cannot be used, adapt `deploy/systemd/rokid-hermes-bridge.service` with absolute paths.

After installation:

```bash
systemctl is-active rokid-hermes-bridge
curl --fail --silent --show-error http://127.0.0.1:8900/health
```

Do not continue to public ingress until local Bridge health succeeds.

## Phase 6: Configure HTTPS Ingress

Choose one:

- **Tencent Cloud/Linux with domain:** use Nginx and a valid public certificate. Start from `deploy/nginx/rokid-hermes-bridge.conf`.
- **No inbound port or home network:** use a named Cloudflare Tunnel with a stable hostname. Do not use a temporary Quick Tunnel for Lingzhu.
- **Existing reverse proxy:** add the smallest isolated route or server block and preserve unrelated hosts.

For Nginx SSE, require:

```nginx
proxy_http_version 1.1;
proxy_buffering off;
proxy_cache off;
proxy_read_timeout 300s;
proxy_send_timeout 300s;
gzip off;
```

Validate before reload:

```bash
sudo nginx -t
```

Expose `80` only when needed for certificate issuance/redirect and expose `443` for Lingzhu. Keep `8642` and `8900` private.

## Phase 7: Verify in Layers

Do not skip layers:

1. Gateway TCP/health from the Bridge runtime.
2. `scripts/doctor.py --check-bridge`.
3. `curl https://<domain>/health` from outside the host when possible.
4. `.venv/bin/python scripts/test_sse.py --url https://<domain>/api/sse`.
5. Lingzhu platform URL and Bearer Token match.
6. Rokid AI App uses the same Rokid account and receives a reply.

A Bridge `/health` response alone does not verify the Hermes key, model, Gateway streaming, Nginx SSE behavior, or Lingzhu configuration. Treat `test_sse.py` as the minimum application-level success check.

## Phase 8: Handoff

Report:

- Detected topology and chosen internal Gateway URL, without credentials.
- Project directory, service name, ingress type, and public health URL.
- Results for Gateway reachability, local Bridge health, public health, and SSE test.
- Backup paths created.
- Exact remaining manual actions in Lingzhu and Tencent Cloud/DNS.
- Commands for status, logs, restart, update, and rollback.

Do not include raw request bodies, user location, image URLs, or secrets in the handoff.

## Repair Workflow

For an existing broken deployment, run the same discovery and layered verification first. Make the smallest change that repairs the first failing layer. Re-run that layer and every downstream layer after the change. Do not reinstall everything merely because the glasses show no reply.
