#!/usr/bin/env bash
# Reset the local development environment.
#
#   ./miscellaneous/scripts/clean.sh            remove build caches (node_modules, dist, __pycache__)
#   ./miscellaneous/scripts/clean.sh --docker   also stop the dev stack and delete its database
#                                               volume and the dev images
#
# Never touches .env, the server, or the backups in ./miscellaneous/storage.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

DO_DOCKER=0
case "${1:-}" in
  "") ;;
  --docker) DO_DOCKER=1 ;;
  *) echo "Usage: $0 [--docker]" >&2; exit 2 ;;
esac

if [[ "$DO_DOCKER" -eq 1 ]]; then
  echo "Stopping dev stack and removing its database volume and images..."
  docker compose -f docker-compose.dev.yml down -v --remove-orphans
  docker image rm fwms-db:dev fwms-backend:dev fwms-frontend:dev 2>/dev/null || true
fi

echo "Removing build caches..."
rm -rf frontend/node_modules frontend/dist
find . -path ./.git -prune -o -type d \( -name __pycache__ -o -name .pytest_cache -o -name .ruff_cache -o -name .mypy_cache \) -print0 \
  | xargs -0 rm -rf

echo "Done."
