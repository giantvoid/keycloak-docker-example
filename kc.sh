#!/usr/bin/env bash
# Wrapper around the Keycloak development stack.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

COMPOSE=(docker compose)

usage() {
  cat <<'EOF'
Usage: ./kc.sh <command>

Commands:
  up        Generate from init.yaml and start the stack
  down      Stop containers (keep the database volume)
  reset     Delete data, regenerate from init.yaml, start again
  reload    Same as reset
  status    Show container status
  logs      Follow logs (optional service name)
  urls      Print Keycloak, docs, and admin URLs
  generate  Validate init.yaml and write generated files
  help      Show this help

Bare Compose also works after a generate step:
  docker compose up -d
EOF
}

need_docker() {
  if ! command -v docker >/dev/null 2>&1; then
    echo "docker is required" >&2
    exit 1
  fi
  if ! docker compose version >/dev/null 2>&1; then
    echo "docker compose is required" >&2
    exit 1
  fi
}

sync_env() {
  mkdir -p generated
  "${COMPOSE[@]}" build generator
  "${COMPOSE[@]}" run --rm --no-deps generator \
    --init /config/init.yaml --out /out --dotenv /out/stack.env
  cp generated/stack.env .env
}

wait_up() {
  "${COMPOSE[@]}" up -d --wait --wait-timeout 180
}

cmd_up() {
  sync_env
  wait_up
  cmd_urls
}

cmd_down() {
  "${COMPOSE[@]}" down
}

cmd_reset() {
  "${COMPOSE[@]}" down -v --remove-orphans
  sync_env
  wait_up
  cmd_urls
}

cmd_status() {
  "${COMPOSE[@]}" ps
}

cmd_logs() {
  if [[ $# -gt 0 ]]; then
    "${COMPOSE[@]}" logs -f "$@"
  else
    "${COMPOSE[@]}" logs -f
  fi
}

read_env() {
  local key="$1"
  local fallback="$2"
  if [[ -f .env ]]; then
    local value
    value="$(grep -E "^${key}=" .env | tail -n1 | cut -d= -f2- || true)"
    if [[ -n "${value}" ]]; then
      printf '%s' "$value"
      return
    fi
  fi
  printf '%s' "$fallback"
}

cmd_urls() {
  local public_url docs_url admin_user
  public_url="$(read_env PUBLIC_URL http://localhost:8080)"
  docs_url="$(read_env DOCS_URL http://localhost:8000)"
  admin_user="$(read_env KC_ADMIN_USER admin)"
  cat <<EOF
Docs:           ${docs_url}
Keycloak:       ${public_url}
Admin console:  ${public_url}/admin/
Admin user:     ${admin_user}
Discovery:      ${public_url}/realms/shop/.well-known/openid-configuration
EOF
}

cmd_generate() {
  sync_env
}

main() {
  local command="${1:-help}"
  shift || true
  case "$command" in
    up) need_docker; cmd_up "$@" ;;
    down) need_docker; cmd_down "$@" ;;
    reset|reload) need_docker; cmd_reset "$@" ;;
    status) need_docker; cmd_status "$@" ;;
    logs) need_docker; cmd_logs "$@" ;;
    urls) cmd_urls "$@" ;;
    generate) need_docker; cmd_generate "$@" ;;
    help|-h|--help) usage ;;
    *)
      echo "Unknown command: $command" >&2
      usage >&2
      exit 1
      ;;
  esac
}

main "$@"
