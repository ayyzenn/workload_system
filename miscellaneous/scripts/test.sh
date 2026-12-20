#!/usr/bin/env bash
# Run the backend test suite inside the dev backend image.
#
#   ./miscellaneous/scripts/test.sh                          all tests
#   ./miscellaneous/scripts/test.sh tests/test_admin_auth.py one file (any pytest args)
#
# The image leaves tests/ and pytest out, so this mounts the repository at
# /repo (some tests scan frontend/ and miscellaneous/) and installs the test
# dependencies into a throwaway container.
# Build the image first: docker compose -f docker-compose.dev.yml build backend

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

docker compose -f docker-compose.dev.yml run --rm --no-deps \
  -v "$ROOT:/repo" -w /repo/backend \
  -e APP_ENV=development \
  -e FWMS_BACKUP_DIR=/tmp/fwms-test-backup \
  --entrypoint sh backend \
  -c 'pip install -q -r requirements/dev.txt && python -m pytest -q -p no:cacheprovider "$@"' sh "$@"
