#!/usr/bin/env bash
# Enable or disable FWMS HTTP ports for same-LAN colleagues on Arch Linux.
# Does NOT touch PostgreSQL (5432) — DB stays on localhost.
#
# Usage (from repo root):
#   chmod +x miscellaneous/scripts/allow_lan_fwms.sh
#   ./miscellaneous/scripts/allow_lan_fwms.sh              # interactive: Enable / Disable
#   ./miscellaneous/scripts/allow_lan_fwms.sh --enable     # allow 8086 + 8001
#   ./miscellaneous/scripts/allow_lan_fwms.sh --disable    # remove those app-port rules only
#
# Optional:
#   FWMS_API_PORT=8001 FWMS_FE_PORT=8086 ./miscellaneous/scripts/allow_lan_fwms.sh --enable
#   ./miscellaneous/scripts/allow_lan_fwms.sh --enable --dry-run
#
# Start the app separately: docker compose -f docker-compose.dev.yml up -d --build
# Note: Docker publishes ports through its own iptables rules, which ufw does
# not filter; this script matters for hosts whose firewall blocks Docker ports.

set -euo pipefail

API_PORT="${FWMS_API_PORT:-8001}"
FE_PORT="${FWMS_FE_PORT:-8086}"
DRY_RUN=0
MODE="" # enable | disable

usage() {
  sed -n '1,17p' "$0"
}

for arg in "$@"; do
  case "$arg" in
    --enable|-e) MODE=enable ;;
    --disable|-d) MODE=disable ;;
    --dry-run) DRY_RUN=1 ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $arg" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if [[ -z "$MODE" ]]; then
  echo "FWMS LAN firewall helper"
  echo "  Ports: API ${API_PORT}/tcp, Frontend ${FE_PORT}/tcp (Postgres untouched)"
  echo
  echo "  1) Enable  — allow LAN access to those ports"
  echo "  2) Disable — remove/deny those app-port rules only"
  echo
  read -r -p "Choose [1/2]: " choice
  case "$choice" in
    1|e|E|enable|Enable) MODE=enable ;;
    2|d|D|disable|Disable) MODE=disable ;;
    *)
      echo "Cancelled." >&2
      exit 1
      ;;
  esac
fi

have() { command -v "$1" >/dev/null 2>&1; }

is_active() {
  local unit="$1"
  if have systemctl; then
    systemctl is-active --quiet "$unit" 2>/dev/null && return 0
  fi
  return 1
}

ufw_is_active() {
  if is_active ufw; then
    return 0
  fi
  if have ufw; then
    if ufw status 2>/dev/null | head -n1 | grep -qi 'Status: active'; then
      return 0
    fi
  fi
  # Fallback when systemctl/ufw status need root but conf is readable
  if [[ -f /etc/ufw/ufw.conf ]] && grep -qiE '^ENABLED=yes' /etc/ufw/ufw.conf; then
    return 0
  fi
  return 1
}

run() {
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] %s\n' "$*"
    return 0
  fi
  "$@"
}

need_root() {
  if [[ "${EUID}" -eq 0 ]]; then
    return 0
  fi
  if have sudo; then
    return 0
  fi
  echo "Need root or sudo to change firewall rules." >&2
  exit 1
}

sudo_run() {
  if [[ "${EUID}" -eq 0 ]]; then
    run "$@"
    return $?
  fi
  if [[ "$DRY_RUN" -eq 1 ]]; then
    printf '[dry-run] sudo %s\n' "$*"
    return 0
  fi
  if ! sudo "$@"; then
    echo "sudo failed for: $*" >&2
    echo "Run this script in a terminal where you can enter your sudo password." >&2
    return 1
  fi
}

# Best-effort delete of a specific ufw allow rule (ignore if missing).
ufw_delete_allow() {
  local port="$1"
  local comment="$2"
  # Try comment-aware and plain forms; ufw returns non-zero when rule absent.
  sudo_run ufw --force delete allow "${port}/tcp" comment "${comment}" 2>/dev/null || true
  sudo_run ufw --force delete allow "${port}/tcp" 2>/dev/null || true
}

detect_fw() {
  if have firewall-cmd && is_active firewalld; then
    echo firewalld
  elif have ufw && ufw_is_active; then
    echo ufw
  elif have nft && is_active nftables; then
    echo nftables
  elif have firewall-cmd; then
    echo firewalld-inactive
  elif have ufw; then
    echo ufw-inactive
  elif have nft; then
    echo nftables-inactive
  else
    echo none
  fi
}

lan_ips() {
  if have ip; then
    ip -4 -o addr show scope global 2>/dev/null \
      | awk '{print $4}' \
      | cut -d/ -f1
  elif have hostname; then
    hostname -I 2>/dev/null | tr ' ' '\n' | grep -E '^[0-9.]+$' || true
  fi
}

print_urls() {
  local ip
  echo
  if [[ "$MODE" == "enable" ]]; then
    echo "Ports opened for LAN HTTP (not Postgres):"
  else
    echo "App-port rules removed (not Postgres):"
  fi
  echo "  API       :${API_PORT}"
  echo "  Frontend  :${FE_PORT}"
  echo
  if [[ "$MODE" != "enable" ]]; then
    echo "LAN colleagues can no longer reach these ports (unless opened elsewhere)."
    return 0
  fi
  echo "On this machine:  http://127.0.0.1:${FE_PORT}/"
  local found=0
  while IFS= read -r ip; do
    [[ -z "$ip" ]] && continue
    found=1
    echo "Colleague URL:    http://${ip}:${FE_PORT}/"
    echo "API (direct):     http://${ip}:${API_PORT}/docs"
  done < <(lan_ips)
  if [[ "$found" -eq 0 ]]; then
    echo "Find your LAN IP with:  ip -4 addr show scope global"
    echo "Colleague opens:        http://<your-lan-ip>:${FE_PORT}/"
  fi
  echo
  echo "Same Wi-Fi / LAN only. Postgres stays on localhost (not opened)."
  echo "Start the app with:  docker compose -f docker-compose.dev.yml up -d --build"
}

enable_firewalld() {
  need_root
  sudo_run firewall-cmd --permanent --add-port="${API_PORT}/tcp"
  sudo_run firewall-cmd --permanent --add-port="${FE_PORT}/tcp"
  sudo_run firewall-cmd --reload
  echo "firewalld: allowed TCP ${API_PORT} and ${FE_PORT}."
}

disable_firewalld() {
  need_root
  sudo_run firewall-cmd --permanent --remove-port="${API_PORT}/tcp" || true
  sudo_run firewall-cmd --permanent --remove-port="${FE_PORT}/tcp" || true
  sudo_run firewall-cmd --reload
  echo "firewalld: removed TCP ${API_PORT} and ${FE_PORT}."
}

enable_ufw() {
  need_root
  sudo_run ufw allow "${API_PORT}/tcp" comment 'FWMS API'
  sudo_run ufw allow "${FE_PORT}/tcp" comment 'FWMS Vite'
  echo "ufw: allowed TCP ${API_PORT} and ${FE_PORT}."
}

disable_ufw() {
  need_root
  ufw_delete_allow "${API_PORT}" 'FWMS API'
  ufw_delete_allow "${FE_PORT}" 'FWMS Vite'
  echo "ufw: removed allow rules for TCP ${API_PORT} and ${FE_PORT}."
}

enable_nftables() {
  need_root
  if ! sudo_run nft list table inet filter >/dev/null 2>&1; then
    echo "nftables has no inet filter table — add rules manually, e.g.:" >&2
    echo "  sudo nft add rule inet filter input tcp dport { ${API_PORT}, ${FE_PORT} } accept" >&2
    exit 1
  fi
  sudo_run nft add rule inet filter input tcp dport "{ ${API_PORT}, ${FE_PORT} }" accept
  echo "nftables: added accept for TCP ${API_PORT} and ${FE_PORT}."
  echo "Persist with your distro method (e.g. nft list ruleset > /etc/nftables.conf)."
}

disable_nftables() {
  need_root
  if ! sudo_run nft list table inet filter >/dev/null 2>&1; then
    echo "nftables: no inet filter table — nothing to remove."
    return 0
  fi
  # Delete input-chain rules whose dport set mentions our API/FE ports only.
  local handles
  handles="$(
    sudo nft -a list chain inet filter input 2>/dev/null \
      | grep -E "dport.*( ${API_PORT}|${API_PORT},|, ${API_PORT}| ${FE_PORT}|${FE_PORT},|, ${FE_PORT})" \
      | grep -oE 'handle [0-9]+' \
      | awk '{print $2}' \
      | sort -u || true
  )"
  if [[ -z "${handles}" ]]; then
    echo "nftables: no matching FWMS port rules found (ok)."
    return 0
  fi
  local h
  while IFS= read -r h; do
    [[ -z "$h" ]] && continue
    sudo_run nft delete rule inet filter input handle "$h"
  done <<< "$handles"
  echo "nftables: removed matching accept rules for TCP ${API_PORT}/${FE_PORT}."
}

FW="$(detect_fw)"
echo "Detected firewall: $FW"
echo "Mode: $MODE"

case "$FW" in
  firewalld)
    if [[ "$MODE" == "enable" ]]; then enable_firewalld; else disable_firewalld; fi
    ;;
  ufw)
    if [[ "$MODE" == "enable" ]]; then enable_ufw; else disable_ufw; fi
    ;;
  nftables)
    if [[ "$MODE" == "enable" ]]; then enable_nftables; else disable_nftables; fi
    ;;
  firewalld-inactive)
    if [[ "$MODE" == "disable" ]]; then
      echo "firewalld is inactive — no live rules to remove."
      echo "If rules were saved permanently, start firewalld and re-run with --disable."
      exit 0
    fi
    echo "firewalld is installed but not running."
    echo "Start it, then re-run this script:"
    echo "  sudo systemctl enable --now firewalld"
    echo "Or open ports manually after start."
    exit 1
    ;;
  ufw-inactive)
    need_root
    if [[ "$MODE" == "enable" ]]; then
      enable_ufw
      echo "Rules added. Enable with: sudo ufw enable"
    else
      disable_ufw
      echo "Rules removed from ufw config (ufw itself is still inactive)."
    fi
    ;;
  nftables-inactive)
    if [[ "$MODE" == "disable" ]]; then
      echo "nftables service inactive — nothing to remove."
      exit 0
    fi
    echo "nftables is installed but the service is inactive."
    echo "If you have no host firewall, LAN bind (0.0.0.0) is enough on a trusted Wi-Fi."
    echo "To use nftables: sudo systemctl enable --now nftables && re-run this script --enable."
    ;;
  none)
    if [[ "$MODE" == "disable" ]]; then
      echo "No firewalld / ufw / nftables detected — nothing to disable."
      exit 0
    fi
    echo "No firewalld / ufw / nftables detected."
    echo "On a typical home LAN with no host firewall, binding to 0.0.0.0 is enough."
    echo "If something still blocks access, check your router AP isolation."
    ;;
esac

print_urls
