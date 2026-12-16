#!/usr/bin/env bash
# Zeneon devcontainer setup: build the .NET 9 server once after the
# Codespace is created. Runs before start-zeneon.sh.
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p "$HOME/.zeneon"
chmod +x tools/zeneon-name-server.py .devcontainer/start-zeneon.sh 2>/dev/null || true
dotnet restore DorkNet.Server/DorkNet.Server.csproj --nologo -v m
dotnet build DorkNet.Server/DorkNet.Server.csproj -c Release --nologo -v m --no-restore
echo "Zeneon server built: $PWD/DorkNet.Server/bin/Release/net9.0/DorkNet.Server.dll"
