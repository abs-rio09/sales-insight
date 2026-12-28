#!/usr/bin/env bash
# Run the whole app on this computer: local Supabase (Docker), backend and frontend.
#   bash scripts/local_app.sh        start; Ctrl+C stops the backend and frontend
#   bash scripts/local_app.sh stop   stop local Supabase; the data stays for next time
# Synthetic data only. Everything listens on 127.0.0.1.
set -euo pipefail
cd "$(dirname "$0")/.."

fail() { echo "ERROR: $*" >&2; exit 1; }
supabase() { npx --yes supabase@3.8.0 "$@" --agent no; }
network=sales-insight-local

command -v npx >/dev/null || fail "Node.js 22.16 or newer (below 25) is required."
node -e 'const [a,b]=process.versions.node.split(".").map(Number); process.exit((a===22&&b>=16)||a===23||a===24?0:1)' \
    || fail "Node.js 22.16 or newer (below 25) is required; found $(node --version)."
command -v docker >/dev/null || fail "Docker is required: sudo apt install docker.io"
docker info >/dev/null 2>&1 \
    || fail "Docker is not running, or this user cannot use it: sudo usermod -aG docker \$USER, then log out and in."

if [[ "${1:-}" == stop ]]; then supabase stop; exit; fi

for port in 3000 8000; do
    if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then fail "Port $port is already in use."; fi
done

python=""
for candidate in python3.13 python3.12; do
    if command -v "$candidate" >/dev/null; then python=$candidate; break; fi
done
[[ -n "$python" ]] || fail "Python 3.13 or 3.12 is required."

echo "1/4 Python packages"
[[ -x .venv/bin/python ]] || "$python" -m venv .venv || fail "Install venv first: sudo apt install $python-venv"
.venv/bin/python -m pip install --quiet --disable-pip-version-check --require-hashes -r backend/requirements.txt

echo "2/4 Frontend packages"
[[ -d frontend/node_modules ]] || (cd frontend && npm ci --no-fund --no-audit)

echo "3/4 Local Supabase (the first run downloads a few GB)"
# This network publishes container ports on 127.0.0.1 only; the CLI default is every interface.
docker network inspect "$network" >/dev/null 2>&1 || docker network create \
    -o com.docker.network.bridge.host_binding_ipv4=127.0.0.1 "$network" >/dev/null
supabase start --network-id "$network" \
    -x realtime,storage-api,imgproxy,mailpit,postgrest,postgres-meta,studio,edge-runtime,logflare,vector,supavisor
supabase migration up
key=$(supabase status -o env 2>/dev/null | sed -n 's/^PUBLISHABLE_KEY="\(.*\)"$/\1/p')
[[ -n "$key" ]] || fail "Could not read the local publishable key."
# A new random password for the runtime role on every start; it is never written to a file.
password=$(node -p 'require("crypto").randomBytes(24).toString("hex")')
docker exec -i supabase_db_sales-insight psql -X -q -v ON_ERROR_STOP=1 -U postgres \
    <<<"ALTER ROLE si_api PASSWORD '$password';"

echo "4/4 Open http://127.0.0.1:3000/signup   (Ctrl+C to stop)"
trap 'trap - EXIT; kill 0' EXIT INT TERM
SI_AUTH_ISSUER=http://127.0.0.1:54321/auth/v1 \
SI_DATABASE_DSN="postgresql://si_api:$password@127.0.0.1:54322/postgres" \
    .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log &
(cd frontend && NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000 \
    NEXT_PUBLIC_SUPABASE_URL=http://127.0.0.1:54321 NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY="$key" \
    npm run dev) &
wait -n
