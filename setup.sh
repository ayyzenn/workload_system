#!/usr/bin/env bash
# FWMS setup — Arch Linux or Ubuntu
#
# Usage (from repo root):
#   chmod +x setup.sh
#   ./setup.sh
#
# Optional flags:
#   ./setup.sh --skip-system
#   ./setup.sh --skip-db
#   ./setup.sh --skip-firewall
#   ./setup.sh --yes
#   ./setup.sh --os arch|ubuntu   # skip interactive OS prompt
#
# Ports after setup (GUI / API):
#   Local  (`python run.py`)  →  http://127.0.0.1:8085  /  http://127.0.0.1:8000
#   Docker (`docker compose`) →  http://127.0.0.1:8086  /  http://127.0.0.1:8001

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

SKIP_SYSTEM=0
SKIP_DB=0
SKIP_FIREWALL=0
ASSUME_YES=0
OS_CHOICE=""

for arg in "$@"; do
  case "$arg" in
    --skip-system) SKIP_SYSTEM=1 ;;
    --skip-db) SKIP_DB=1 ;;
    --skip-firewall) SKIP_FIREWALL=1 ;;
    --yes|-y) ASSUME_YES=1 ;;
    --os=arch|--os=ubuntu)
      OS_CHOICE="${arg#--os=}"
      ;;
    --os)
      echo "Use --os=arch or --os=ubuntu" >&2
      exit 2
      ;;
    -h|--help)
      sed -n '1,25p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      exit 2
      ;;
  esac
done

log() { printf '\n==> %s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }

need_sudo() {
  if [[ "${EUID}" -eq 0 ]]; then
    return 0
  fi
  if ! have sudo; then
    echo "sudo is required for system packages / PostgreSQL setup." >&2
    exit 1
  fi
}

confirm() {
  local prompt="$1"
  if [[ "$ASSUME_YES" -eq 1 ]]; then
    return 0
  fi
  read -r -p "$prompt [y/N] " ans
  [[ "$ans" == "y" || "$ans" == "Y" ]]
}

wait_for_postgres() {
  local i
  for i in $(seq 1 30); do
    if sudo -u postgres psql -tAc "SELECT 1" >/dev/null 2>&1; then
      return 0
    fi
    sleep 0.5
  done
  echo "PostgreSQL did not become ready in time." >&2
  return 1
}

# ---------------------------------------------------------------------------
# 1) Arch Linux system packages + Postgres init
# ---------------------------------------------------------------------------
setup_arch() {
  log "Setting up Arch Linux system packages"

  if [[ "$SKIP_SYSTEM" -eq 0 ]]; then
    need_sudo
    sudo pacman -Syu --needed --noconfirm \
      python \
      python-pip \
      python-virtualenv \
      nodejs \
      npm \
      postgresql \
      postgresql-libs \
      git \
      base-devel
  else
    log "Skipping system packages (--skip-system)"
  fi

  if [[ "$SKIP_DB" -eq 1 ]]; then
    return 0
  fi

  need_sudo
  if [[ ! -d /var/lib/postgres/data ]] || [[ -z "$(ls -A /var/lib/postgres/data 2>/dev/null || true)" ]]; then
    log "Initializing PostgreSQL data directory (Arch)"
    sudo -u postgres initdb -D /var/lib/postgres/data
  fi

  sudo systemctl enable --now postgresql
  wait_for_postgres

  if [[ -f /var/lib/postgres/data/pg_hba.conf ]]; then
    if ! sudo grep -qE '^host[[:space:]]+fwms[[:space:]]+fwms[[:space:]]+127\.0\.0\.1/32[[:space:]]+scram-sha-256' \
      /var/lib/postgres/data/pg_hba.conf 2>/dev/null; then
      echo "host fwms fwms 127.0.0.1/32 scram-sha-256" | sudo tee -a /var/lib/postgres/data/pg_hba.conf >/dev/null || true
      echo "host fwms fwms ::1/128 scram-sha-256" | sudo tee -a /var/lib/postgres/data/pg_hba.conf >/dev/null || true
      sudo systemctl reload postgresql || sudo systemctl restart postgresql
      wait_for_postgres || true
    fi
  fi
}

# ---------------------------------------------------------------------------
# 2) Ubuntu system packages + Postgres service
# ---------------------------------------------------------------------------
setup_ubuntu() {
  log "Setting up Ubuntu system packages"

  if [[ "$SKIP_SYSTEM" -eq 0 ]]; then
    need_sudo
    sudo apt-get update
    sudo DEBIAN_FRONTEND=noninteractive apt-get install -y \
      python3 \
      python3-pip \
      python3-venv \
      nodejs \
      npm \
      postgresql \
      postgresql-contrib \
      git \
      build-essential \
      curl
  else
    log "Skipping system packages (--skip-system)"
  fi

  if [[ "$SKIP_DB" -eq 1 ]]; then
    return 0
  fi

  need_sudo
  sudo systemctl enable --now postgresql
  wait_for_postgres

  # Best-effort localhost password auth for fwms (Ubuntu cluster path varies by version).
  local hba
  hba="$(sudo -u postgres psql -tAc "SHOW hba_file" 2>/dev/null | tr -d '[:space:]' || true)"
  if [[ -n "${hba:-}" && -f "$hba" ]]; then
    if ! sudo grep -qE '^host[[:space:]]+fwms[[:space:]]+fwms[[:space:]]+127\.0\.0\.1/32[[:space:]]+(scram-sha-256|md5)' \
      "$hba" 2>/dev/null; then
      echo "host fwms fwms 127.0.0.1/32 scram-sha-256" | sudo tee -a "$hba" >/dev/null || true
      echo "host fwms fwms ::1/128 scram-sha-256" | sudo tee -a "$hba" >/dev/null || true
      sudo systemctl reload postgresql || sudo systemctl restart postgresql
      wait_for_postgres || true
    fi
  fi
}

# ---------------------------------------------------------------------------
# Shared app setup (venv, npm, env, DB role/schema, firewall)
# ---------------------------------------------------------------------------
setup_common() {
  if ! have python3; then
    echo "python3 not found on PATH" >&2
    exit 1
  fi
  if ! have npm; then
    echo "npm not found on PATH — install Node.js" >&2
    exit 1
  fi

  log "Creating / refreshing virtualenv at $ROOT/venv"
  if [[ ! -d "$ROOT/venv" ]]; then
    python3 -m venv "$ROOT/venv"
  fi
  # shellcheck disable=SC1091
  source "$ROOT/venv/bin/activate"
  python -m pip install --upgrade pip
  python -m pip install -r "$ROOT/backend/requirements.txt"

  log "Installing frontend npm dependencies"
  (
    cd "$ROOT/frontend"
    npm install
  )

  log "Ensuring .env files and backup folders"
  mkdir -p \
    "$ROOT/backup/settings" \
    "$ROOT/backup/preferences" \
    "$ROOT/uploads" \
    "$ROOT/exports"
  # Keep empty dirs in git checkouts that use .gitkeep.
  for keep in \
    "$ROOT/backup/.gitkeep" \
    "$ROOT/backup/settings/.gitkeep" \
    "$ROOT/backup/preferences/.gitkeep" \
    "$ROOT/uploads/.gitkeep" \
    "$ROOT/exports/.gitkeep"
  do
    [[ -e "$keep" ]] || : >"$keep"
  done

  if [[ ! -f "$ROOT/.env" && -f "$ROOT/.env.example" ]]; then
    cp "$ROOT/.env.example" "$ROOT/.env"
    if have python3; then
      db_pass="$(python3 -c 'import secrets; print(secrets.token_urlsafe(24))')"
      admin_token="$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')"
      sed -i "s|^POSTGRES_USER=.*|POSTGRES_USER=fwms|" "$ROOT/.env"
      sed -i "s|^POSTGRES_PASSWORD=.*|POSTGRES_PASSWORD=${db_pass}|" "$ROOT/.env"
      sed -i "s|^POSTGRES_DB=.*|POSTGRES_DB=fwms|" "$ROOT/.env"
      sed -i "s|^FWMS_ADMIN_TOKEN=.*|FWMS_ADMIN_TOKEN=${admin_token}|" "$ROOT/.env"
    fi
    echo "Created gitignored project-root .env for Docker Compose (POSTGRES_* + FWMS_ADMIN_TOKEN)"
  fi
  if [[ ! -f "$ROOT/backend/.env" && -f "$ROOT/backend/.env.example" ]]; then
    cp "$ROOT/backend/.env.example" "$ROOT/backend/.env"
    echo "Created backend/.env from .env.example"
  fi
  if [[ ! -f "$ROOT/frontend/.env" && -f "$ROOT/frontend/.env.example" ]]; then
    cp "$ROOT/frontend/.env.example" "$ROOT/frontend/.env"
    echo "Created frontend/.env from .env.example"
  fi

  # Keep local CORS in sync with the GUI port (8085).
  if [[ -f "$ROOT/backend/.env" ]]; then
    if grep -qE '^CORS_ORIGINS=' "$ROOT/backend/.env"; then
      sed -i 's|^CORS_ORIGINS=.*|CORS_ORIGINS=http://localhost:8085,http://127.0.0.1:8085|' \
        "$ROOT/backend/.env"
    else
      printf '\nCORS_ORIGINS=http://localhost:8085,http://127.0.0.1:8085\n' >>"$ROOT/backend/.env"
    fi
    echo "backend/.env CORS_ORIGINS → local GUI :8085"
  fi

  if [[ "$SKIP_DB" -eq 0 ]]; then
    log "Configuring PostgreSQL role, database, and schema"
    need_sudo
    wait_for_postgres

    if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='fwms'" | grep -q 1; then
      sudo -u postgres psql -c "CREATE USER fwms WITH PASSWORD 'fwms';"
    else
      echo "Role fwms already exists"
    fi

    if ! sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='fwms'" | grep -q 1; then
      sudo -u postgres psql -c "CREATE DATABASE fwms OWNER fwms;"
    else
      echo "Database fwms already exists"
    fi

    sudo -u postgres psql -d fwms -c "CREATE EXTENSION IF NOT EXISTS pgcrypto;"

    log "Applying database/schema.sql"
    if [[ -f "$ROOT/database/schema.sql" ]]; then
      PGPASSWORD=fwms psql -U fwms -d fwms -h localhost -v ON_ERROR_STOP=0 -f "$ROOT/database/schema.sql" \
        || sudo -u postgres psql -d fwms -v ON_ERROR_STOP=0 -f "$ROOT/database/schema.sql"
    else
      echo "WARNING: database/schema.sql not found" >&2
    fi
  else
    log "Skipping PostgreSQL setup (--skip-db)"
  fi

  local fw_script="$ROOT/scripts/allow_lan_fwms.sh"
  if [[ "$SKIP_FIREWALL" -eq 1 ]]; then
    log "Skipping firewall helper (--skip-firewall)"
  elif [[ -f "$fw_script" ]]; then
    chmod +x "$fw_script" 2>/dev/null || true
    log "LAN firewall helper (local GUI :8085 + API :8000)"
    if [[ "$ASSUME_YES" -eq 1 ]] || confirm "Open FWMS local HTTP ports (8085 + 8000) on the host firewall for same-LAN access?"; then
      if FWMS_FE_PORT=8085 FWMS_API_PORT=8000 "$fw_script" --enable; then
        echo "Firewall rules applied (or reported)."
      else
        echo "WARNING: firewall helper failed (often needs sudo)." >&2
        echo "Re-run later:  FWMS_FE_PORT=8085 FWMS_API_PORT=8000 $fw_script --enable" >&2
      fi
    else
      echo "Skipped. When you want LAN access:"
      echo "  FWMS_FE_PORT=8085 FWMS_API_PORT=8000 $fw_script --enable"
      echo "For Docker LAN instead:"
      echo "  FWMS_FE_PORT=8086 FWMS_API_PORT=8001 $fw_script --enable"
    fi
  else
    log "No scripts/allow_lan_fwms.sh found — skipping firewall"
  fi
}

print_done() {
  local lan_hint="" lan_ip=""
  if have ip; then
    lan_ip="$(ip -4 -o addr show scope global 2>/dev/null | awk '{print $4}' | cut -d/ -f1 | head -n1 || true)"
    if [[ -n "${lan_ip:-}" ]]; then
      lan_hint="
Colleague on same Wi-Fi:
  http://${lan_ip}:8085/
"
    fi
  fi

  cat <<EOF

========================================================================
FWMS setup complete.

The database is the source of truth. Startup does not reseeding data.
Use Settings → Export all / Import all (files land in backup/settings/).
Preferences exports land in backup/preferences/.

Ports
  Local GUI     http://127.0.0.1:8085
  Local API     http://127.0.0.1:8000/docs
  Docker GUI    http://127.0.0.1:8086
  Docker API    http://127.0.0.1:8001/docs

Start locally (Arch / Ubuntu):
  cd $ROOT
  source venv/bin/activate
  python run.py

Or with Docker (set POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_DB, and
FWMS_ADMIN_TOKEN in a gitignored project-root .env first; see README):
  docker compose up --build -d
${lan_hint}
========================================================================
EOF
}

choose_os() {
  if [[ -n "$OS_CHOICE" ]]; then
    case "$OS_CHOICE" in
      arch|ubuntu) return 0 ;;
      *)
        echo "Invalid --os value: $OS_CHOICE (use arch or ubuntu)" >&2
        exit 2
        ;;
    esac
  fi

  echo
  echo "Which OS do you want to set up?"
  echo "  1) Arch Linux"
  echo "  2) Ubuntu"
  echo
  local choice=""
  if [[ "$ASSUME_YES" -eq 1 ]]; then
    # Auto-detect when non-interactive
    if [[ -f /etc/arch-release ]]; then
      OS_CHOICE="arch"
    elif [[ -f /etc/os-release ]] && grep -qi ubuntu /etc/os-release; then
      OS_CHOICE="ubuntu"
    else
      echo "Could not auto-detect OS. Pass --os=arch or --os=ubuntu." >&2
      exit 2
    fi
    echo "Auto-selected: $OS_CHOICE"
    return 0
  fi

  while true; do
    read -r -p "Enter 1 or 2: " choice
    case "$choice" in
      1)
        OS_CHOICE="arch"
        return 0
        ;;
      2)
        OS_CHOICE="ubuntu"
        return 0
        ;;
      *)
        echo "Please enter 1 (Arch) or 2 (Ubuntu)."
        ;;
    esac
  done
}

main() {
  choose_os
  case "$OS_CHOICE" in
    arch) setup_arch ;;
    ubuntu) setup_ubuntu ;;
    *)
      echo "Unknown OS choice: $OS_CHOICE" >&2
      exit 2
      ;;
  esac
  setup_common
  print_done
}

main
