#!/usr/bin/env bash
# Independent lifecycle entry for the Paw Langfuse deployment.
# Daily stop uses `compose stop`, never `compose down -v`.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COMPOSE_FILE="$ROOT/compose.yaml"
ENV_FILE="$ROOT/.env"
PROJECT="paw-langfuse"
WEB_URL="${LANGFUSE_WEB_URL:-http://127.0.0.1:3000}"

if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
  compose() { docker compose -p "$PROJECT" -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "$@"; }
elif command -v docker-compose >/dev/null 2>&1; then
  compose() { docker-compose -p "$PROJECT" -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "$@"; }
else
  echo "Docker Compose is not available. Install Docker/Colima and docker compose." >&2
  exit 1
fi

require_env() {
  if [[ ! -f "$ENV_FILE" ]]; then
    echo "Missing $ENV_FILE. Copy .env.example to .env and fill all CHANGEME values." >&2
    exit 1
  fi
}

case "${1:-}" in
  start)
    require_env
    compose up -d
    echo "Waiting for Langfuse web health at $WEB_URL/api/public/health ..."
    for _ in $(seq 1 90); do
      if curl -fsS "$WEB_URL/api/public/health" >/dev/null 2>&1; then
        echo "Langfuse is ready: $WEB_URL"
        exit 0
      fi
      sleep 2
    done
    echo "Langfuse did not become healthy in time. Inspect: $0 logs" >&2
    compose ps
    exit 1
    ;;
  stop)
    require_env
    compose stop
    echo "Stopped containers; named volumes and data are preserved."
    ;;
  status)
    require_env
    compose ps
    echo
    echo -n "health: "
    curl -fsS "$WEB_URL/api/public/health" || echo "unreachable"
    echo
    ;;
  logs)
    require_env
    shift || true
    compose logs --tail=200 -f "$@"
    ;;
  restart)
    "$0" stop
    "$0" start
    ;;
  *)
    cat <<EOF
Usage: $0 {start|stop|status|logs|restart}

  start    Start containers and wait for /api/public/health
  stop     Stop containers; preserve named volumes and data
  status   Show container state and health endpoint
  logs     Follow logs (optional service name)
  restart  Stop then start

Never use `docker compose down -v` for this deployment.
EOF
    exit 2
    ;;
esac
