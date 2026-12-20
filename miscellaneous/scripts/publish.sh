#!/usr/bin/env bash
# Build every FWMS image from this checkout and push it to Docker Hub.
#
# Release flow:
#   1. docker-compose.dev.yml               build + test locally from source
#   2. ./miscellaneous/scripts/publish.sh   build + push ayyzenn/fwms-*:latest
#   3. docker-compose.server.yml            copy to the server, then `docker compose pull && docker compose up -d`
#
# Requires: docker login (as ayyzenn)

set -euo pipefail

if [[ $# -ne 0 ]]; then
  echo "Usage: $0" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

REPO="ayyzenn"
TAG="latest"

# image name | build context | extra docker build args
IMAGES=(
  "fwms-db|./miscellaneous/database|"
  "fwms-backend|./backend|"
  "fwms-frontend|./frontend|--build-arg VITE_API_BASE_URL="
)

echo "Building..."
for entry in "${IMAGES[@]}"; do
  IFS='|' read -r name context args <<<"$entry"
  # shellcheck disable=SC2086 # args is intentionally word-split
  docker build -t "${REPO}/${name}:${TAG}" $args "$context"
done

echo "Pushing..."
for entry in "${IMAGES[@]}"; do
  IFS='|' read -r name _ _ <<<"$entry"
  docker push "${REPO}/${name}:${TAG}"
done

echo
echo "Published ${#IMAGES[@]} images to ${REPO}/*:${TAG}."
echo "On the server: paste docker-compose.server.yml into the server's docker-compose.yml, then"
echo "  docker compose pull && docker compose up -d"
