# Deployment Matrix

Use this reference after discovering how Hermes and Bridge run.

## Topology Selection

| Hermes | Bridge | `HERMES_GATEWAY_URL` | Required network action |
| --- | --- | --- | --- |
| Native on same Linux host | Native/systemd | `http://127.0.0.1:8642` | None; keep Gateway private |
| Docker on same host with `127.0.0.1:8642:8642` published | Native/systemd | `http://127.0.0.1:8642` | Confirm published port |
| Docker on same host without a published port | Native/systemd | No valid host route yet | Prefer publishing `127.0.0.1:8642:8642`; back up Compose first |
| Docker Compose service | Bridge in same Compose network | `http://<service-name>:8642` | Join the same named network |
| Native Linux host | Bridge container | `http://host.docker.internal:8642` | On Linux add `host-gateway`; verify host binding/firewall |
| Different hosts in one Tencent VPC | Native or container | `http://<private-ip>:8642` | Allow port only from Bridge private IP/security group |
| Remote public Gateway | Any | `https://<gateway-domain>` | Require trusted TLS and Gateway auth; prefer private networking |

Never use a cloud public IP for same-host traffic. Never bind Gateway to `0.0.0.0:8642` solely to make a local Bridge container reach it.

## Safe Secret Discovery

Check presence without output:

```bash
python3 - <<'PY'
from pathlib import Path

from dotenv import dotenv_values

path = Path.home() / ".hermes" / ".env"
values = dotenv_values(path) if path.is_file() else {}
raise SystemExit(0 if values.get("API_SERVER_KEY") else 1)
PY
```

When copying into the Bridge `.env`, use a local script that reads both dotenv files and calls `dotenv.set_key`. Do not interpolate the key into a visible command or output. Set `.env` mode to `600` afterward.

For Docker, identify the Compose env file or protected secret source. Avoid broad `docker inspect` output because it prints every environment variable.

## Model Discovery

Use, in order:

1. Existing successful Bridge/Hermes request configuration.
2. Hermes config output that does not contain secrets.
3. Gateway/service startup logs with secret filtering.
4. A models endpoint if the installed Gateway version supports it.
5. Ask the user when evidence remains ambiguous.

Do not change the Hermes provider or default model merely to satisfy the Bridge's example `mimo-v2.5` value.

## Ingress Selection

### Nginx

Prefer on a cloud VM with a stable domain and allowed inbound `443`. Use a dedicated server block. Require a publicly trusted certificate and disabled SSE buffering.

### Cloudflare Tunnel

Prefer when inbound ports are unavailable. Use a named tunnel and stable DNS hostname. Verify the tunnel service restarts automatically. Do not use a temporary URL in Lingzhu.

### Existing Proxy

Inspect ownership and configuration includes. Add a narrow site/path. Validate the whole proxy config before reload and retain a timestamped backup.

## Verification Interpretation

| First failing check | Likely layer |
| --- | --- |
| Gateway TCP | Hermes process, bind address, Docker port, VPC/security group |
| Local Bridge health | Python dependencies, `.env`, port conflict, systemd paths |
| Public health | DNS, TLS, Nginx/Tunnel, cloud firewall |
| SSE returns 401 | `ROKID_AK` mismatch or stale service configuration |
| SSE generic unavailable message | Gateway URL, `HERMES_API_KEY`, model, provider |
| SSE partial/stalled | Proxy buffering, timeouts, provider stream failure |
| Test script succeeds but glasses fail | Lingzhu URL/AK, Rokid account, App synchronization |

## Rollback Artifacts

Record any created backup paths for:

- `.env`
- `/etc/systemd/system/rokid-hermes-bridge.service`
- Nginx site/server block
- `~/.cloudflared/config.yml`
- Docker Compose file

Prefer restoring one changed component and revalidating over broad rollback.
