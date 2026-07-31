#!/usr/bin/env bash
set -Eeuo pipefail

SERVICE_NAME="rokid-hermes-bridge"
SERVICE_USER="${SUDO_USER:-}"
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

usage() {
  cat <<'EOF'
Usage: sudo bash scripts/install-linux.sh --service-user USER [options]

Options:
  --service-user USER   Linux user that will run the bridge (required)
  --project-dir PATH    Project directory (default: detected automatically)
  --service-name NAME   systemd service name (default: rokid-hermes-bridge)
  -h, --help            Show this help

The script installs Python dependencies, validates .env, writes a systemd
unit, and starts the bridge. It does not configure DNS, TLS, or Nginx.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --service-user) SERVICE_USER="$2"; shift 2 ;;
    --project-dir) PROJECT_DIR="$(cd "$2" && pwd)"; shift 2 ;;
    --service-name) SERVICE_NAME="$2"; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this script with sudo." >&2
  exit 1
fi
if [[ -z "${SERVICE_USER}" ]] || ! id "${SERVICE_USER}" >/dev/null 2>&1; then
  echo "A valid --service-user is required." >&2
  exit 1
fi
SERVICE_GROUP="$(id -gn "${SERVICE_USER}")"
if [[ ! -f "${PROJECT_DIR}/requirements.txt" || ! -f "${PROJECT_DIR}/src/main.py" ]]; then
  echo "Project directory is incomplete: ${PROJECT_DIR}" >&2
  exit 1
fi
if [[ ! -f "${PROJECT_DIR}/.env" ]]; then
  cp "${PROJECT_DIR}/.env.example" "${PROJECT_DIR}/.env"
  chown "${SERVICE_USER}:${SERVICE_GROUP}" "${PROJECT_DIR}/.env"
  chmod 600 "${PROJECT_DIR}/.env"
  echo "Created ${PROJECT_DIR}/.env. Fill in the required values, then run this script again." >&2
  exit 2
fi

chmod 600 "${PROJECT_DIR}/.env"

if [[ ! -x "${PROJECT_DIR}/.venv/bin/python" ]]; then
  runuser -u "${SERVICE_USER}" -- python3 -m venv "${PROJECT_DIR}/.venv"
fi
runuser -u "${SERVICE_USER}" -- "${PROJECT_DIR}/.venv/bin/python" -m pip install --upgrade pip
runuser -u "${SERVICE_USER}" -- "${PROJECT_DIR}/.venv/bin/python" -m pip install -r "${PROJECT_DIR}/requirements.txt"

cd "${PROJECT_DIR}"
runuser -u "${SERVICE_USER}" -- "${PROJECT_DIR}/.venv/bin/python" scripts/doctor.py

UNIT_PATH="/etc/systemd/system/${SERVICE_NAME}.service"
if [[ -f "${UNIT_PATH}" ]]; then
  cp "${UNIT_PATH}" "${UNIT_PATH}.bak.$(date +%Y%m%d%H%M%S)"
fi

cat >"${UNIT_PATH}" <<EOF
[Unit]
Description=Rokid to Hermes Bridge
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=${SERVICE_USER}
WorkingDirectory=${PROJECT_DIR}
ExecStart=${PROJECT_DIR}/.venv/bin/python ${PROJECT_DIR}/src/main.py
Restart=on-failure
RestartSec=5
Environment=PYTHONUNBUFFERED=1
Environment=PYTHONDONTWRITEBYTECODE=1
UMask=0077
NoNewPrivileges=true
PrivateTmp=true

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now "${SERVICE_NAME}"
sleep 2
systemctl is-active --quiet "${SERVICE_NAME}"
runuser -u "${SERVICE_USER}" -- "${PROJECT_DIR}/.venv/bin/python" scripts/doctor.py --check-bridge

echo "Installed ${SERVICE_NAME}."
echo "Status: sudo systemctl status ${SERVICE_NAME} --no-pager"
echo "Logs:   sudo journalctl -u ${SERVICE_NAME} -f"
