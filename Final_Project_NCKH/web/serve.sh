#!/usr/bin/env bash
set -euo pipefail
PORT="${1:-8080}"
DIR="$(cd "$(dirname "$0")" && pwd)"
echo "Mo trinh duyet: http://localhost:${PORT}/supabase.html"
echo "(Chay qua HTTP localhost de quyen Notification & am bao hoat dong chuan)"
exec python3 -m http.server "${PORT}" -d "${DIR}"
