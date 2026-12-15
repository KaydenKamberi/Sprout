#!/usr/bin/env bash
# Deploy the latest main on the live server (task card B16; spec 15.4 step 10):
# git pull, migrations, dashboard build, restart sprout-api.
#
# Run it on the server as the sprout user (it owns /opt/sprout and can read
# /etc/sprout/sprout.env):
#   sudo -u sprout /opt/sprout/server/deploy/deploy.sh
# The last step needs `sudo systemctl restart sprout-api`; see docs/server-setup.md.
#
# Stops at the first failing step (set -euo pipefail).
set -euo pipefail

REPO_DIR=/opt/sprout
ENV_FILE=/etc/sprout/sprout.env

# Alembic reads DATABASE_URL from the environment (never from a file in the repo).
# Load it from the same file systemd uses, unless it is already set.
if [[ -z "${DATABASE_URL:-}" ]]; then
  echo "==> Loading settings from ${ENV_FILE}"
  set -a
  # shellcheck source=/dev/null
  source "${ENV_FILE}"
  set +a
fi

echo "==> git pull (${REPO_DIR})"
cd "${REPO_DIR}"
git pull --ff-only

echo "==> Database migrations (alembic upgrade head)"
cd "${REPO_DIR}/server"
uv run alembic upgrade head

echo "==> Dashboard build (npm ci, npm run build -> web/dist)"
cd "${REPO_DIR}/web"
npm ci
# Mock data on purpose for now: no plant is recording yet, and a plain build uses the
# built-in mock data (web/src/api/client.ts). Switching to real data
# (VITE_USE_MOCKS=0 npm run build) is planned in GitHub issue #31.
npm run build

echo "==> Restarting sprout-api"
sudo systemctl restart sprout-api

echo "==> Deploy finished"
