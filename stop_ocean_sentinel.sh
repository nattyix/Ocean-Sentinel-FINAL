#!/usr/bin/env bash
# =============================================================================
# Ocean Sentinel — STOP (kill backend + frontend started by start_ocean_sentinel.sh)
# =============================================================================
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

log() { printf '\033[1;36m[ocean]\033[0m %s\n' "$*"; }
ok()  { printf '\033[1;32m[ ok  ]\033[0m %s\n' "$*"; }

# Find and kill the uvicorn backend bound to port 8000 / launched from this project.
BACK_PID="$(lsof -ti tcp:8000 2>/dev/null)"
if [ -n "${BACK_PID:-}" ]; then
    kill "$BACK_PID" 2>/dev/null && ok "Backend stopped (pid $BACK_PID)" || warn "Could not kill backend $BACK_PID"
else
    ok "Backend not running."
fi

# Kill the Vite dev server bound to port 5173.
FRONT_PID="$(lsof -ti tcp:5173 2>/dev/null)"
if [ -n "${FRONT_PID:-}" ]; then
    kill "$FRONT_PID" 2>/dev/null && ok "Frontend stopped (pid $FRONT_PID)" || warn "Could not kill frontend $FRONT_PID"
else
    ok "Frontend not running."
fi

# Also clean up any orphaned npm/vite/uvicorn processes from this project.
pkill -f "uvicorn app.main:app" 2>/dev/null && ok "Cleaned up any stray uvicorn." || true
pkill -f "$ROOT/frontend/node_modules/.bin/vite" 2>/dev/null && ok "Cleaned up any stray vite." || true

# Stop the Piper TTS (voice) server on port 5174.
PIPER_PID="$(lsof -ti tcp:5174 2>/dev/null)"
if [ -n "${PIPER_PID:-}" ]; then
    kill "$PIPER_PID" 2>/dev/null && ok "Piper TTS stopped (pid $PIPER_PID)" || warn "Could not stop Piper $PIPER_PID"
else
    ok "Piper TTS not running."
fi

log "Done."
exit 0
