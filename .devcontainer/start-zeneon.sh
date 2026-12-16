#!/usr/bin/env bash
# Starts the Zeneon server (8080) and name server (8081) inside a GitHub
# Codespace or any Linux box. Idempotent: stops earlier processes started
# by this script first.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
STATE="${HOME}/.zeneon"
mkdir -p "$STATE"
PORT="${ZENEON_PORT:-8080}"
NS_PORT="${ZENEON_NAME_SERVER_PORT:-8081}"

for f in server.pid nameserver.pid; do
  if [ -f "$STATE/$f" ]; then
    pid="$(cat "$STATE/$f" || true)"
    if [ -n "${pid:-}" ] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
    rm -f "$STATE/$f"
  fi
done

if [ -n "${CODESPACE_NAME:-}" ] && [ -n "${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-}" ]; then
  BASE_URL="https://${CODESPACE_NAME}-${PORT}.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN}"
else
  BASE_URL="${ZENEON_PUBLIC_BASE_URL:-http://127.0.0.1:${PORT}}"
fi

if [ ! -f "$STATE/jwt.secret" ]; then
  head -c 64 /dev/urandom | base64 | tr -d '\n' > "$STATE/jwt.secret"
  chmod 600 "$STATE/jwt.secret"
fi
JWT_SECRET="$(cat "$STATE/jwt.secret")"

PHOTON_APP_ID="${PHOTON_APP_ID:-00000000-0000-0000-0000-000000000000}"
PHOTON_VOICE_APP_ID="${PHOTON_VOICE_APP_ID:-$PHOTON_APP_ID}"
PHOTON_CLOUD_REGION="${PHOTON_CLOUD_REGION:-eu}"

SERVER_DIR="$ROOT/DorkNet.Server/bin/Release/net9.0"
if [ ! -f "$SERVER_DIR/DorkNet.Server.dll" ]; then
  echo "Server build missing; building..."
  dotnet build "$ROOT/DorkNet.Server/DorkNet.Server.csproj" -c Release --nologo -v m
fi

(
  cd "$SERVER_DIR"
  export ASPNETCORE_ENVIRONMENT=Development
  export ASPNETCORE_URLS="http://0.0.0.0:${PORT}"
  export Jwt__Secret="$JWT_SECRET"
  export Photon__AppId="$PHOTON_APP_ID"
  export Photon__VoiceAppId="$PHOTON_VOICE_APP_ID"
  export Photon__CloudRegion="$PHOTON_CLOUD_REGION"
  export Domain__Apex="localhost"
  export Domain__Scheme="https"
  export Domain__SingleOriginBaseUrl="$BASE_URL"
  export Database__Provider="sqlite"
  export Database__SqlitePath="$STATE/zeneon.db"
  nohup dotnet DorkNet.Server.dll > "$STATE/server.log" 2>&1 &
  echo $! > "$STATE/server.pid"
)

ready=0
for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:${PORT}/healthz" >/dev/null 2>&1; then
    ready=1
    break
  fi
  sleep 1
done
if [ "$ready" -ne 1 ]; then
  echo "Zeneon server did not become healthy. Log tail:"
  tail -40 "$STATE/server.log" || true
  exit 1
fi

# Fetch the service map from the local server (which already advertises
# $BASE_URL in single-origin mode), then serve it to the patched client.
nohup python3 "$ROOT/tools/zeneon-name-server.py" \
  --server "http://127.0.0.1:${PORT}" --listen 0.0.0.0 --port "$NS_PORT" \
  > "$STATE/nameserver.log" 2>&1 &
echo $! > "$STATE/nameserver.pid"

ns_ready=0
for _ in $(seq 1 15); do
  if ! kill -0 "$(cat "$STATE/nameserver.pid")" 2>/dev/null; then
    break
  fi
  if curl -fsS "http://127.0.0.1:${NS_PORT}/" >/dev/null 2>&1; then
    ns_ready=1
    break
  fi
  sleep 1
done
if [ "$ns_ready" -ne 1 ]; then
  echo "Zeneon name server did not start. Log tail:"
  tail -20 "$STATE/nameserver.log" || true
  exit 1
fi

# Codespaces forwards ports privately by default, and public visibility is
# reset on restart. Ask the GitHub CLI (authenticated inside Codespaces) to
# make both ports public so clients outside the Codespace can reach them.
if [ -n "${CODESPACE_NAME:-}" ] && command -v gh >/dev/null 2>&1; then
  if gh codespace ports visibility "${PORT}:public" "${NS_PORT}:public" -c "$CODESPACE_NAME" >/dev/null 2>&1; then
    echo "Codespaces ports made public: ${PORT}, ${NS_PORT}"
  else
    echo "Note: could not set Codespaces ports public automatically; set ${PORT} and ${NS_PORT} to Public in the Ports tab."
  fi
fi

echo "Zeneon server:  ${BASE_URL}  (local http://127.0.0.1:${PORT})"
echo "Service map:    ${BASE_URL}/__dn/ns/"
echo "Name server:    port ${NS_PORT} -> ${BASE_URL}/__dn/ns/"
echo "Logs:           $STATE/server.log  $STATE/nameserver.log"
