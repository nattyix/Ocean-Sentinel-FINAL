#!/usr/bin/env bash
# =============================================================================
# Ocean Sentinel — ONE-COMMAND startup
# -----------------------------------------------------------------------------
# Starts (or detects already-running) backend + frontend + Piper TTS voice server,
# then if an ESP32 is connected over USB, auto-detects its serial port, verifies
# the Arduino toolchain, compiles + uploads the existing firmware, and confirms
# the ESP32 reports ONLINE to the backend over Wi-Fi.
#
# SAFE / IDEMPOTENT :
#   * Never starts duplicate backend/frontend processes.
#   * Does NOT modify Wi-Fi credentials or firmware source.
#   * Does NOT change config.h unless you explicitly pass --fix-backend-host.
#   * If no ESP32 is connected over USB, it reports that clearly and skips the
#     hardware-upload portion (it does NOT pretend the board is online).
# =============================================================================
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT/backend"
FRONTEND_DIR="$ROOT/frontend"
FIRMWARE_DIR="$ROOT/hardware/esp32/firmware"
DEVICE_ID="esp32-001"
BACKEND_PORT=8000
FRONTEND_PORT=5173
FQBN="esp32:esp32:esp32"
ARD_CLI="${ARDUINO_CLI:-$HOME/.local/bin/arduino-cli}"
VENV_PY="$BACKEND_DIR/.venv/bin/python"

FIX_BACKEND_HOST=0
if [[ "${1:-}" == "--fix-backend-host" ]]; then FIX_BACKEND_HOST=1; fi

log()  { printf '\033[1;36m[ocean]\033[0m %s\n' "$*"; }
ok()   { printf '\033[1;32m[ ok  ]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[warn ]\033[0m %s\n' "$*"; }
err()  { printf '\033[1;31m[ err ]\033[0m %s\n' "$*"; }

LAN_IP="$(hostname -I 2>/dev/null | awk '{print $1}')"

# -----------------------------------------------------------------------------
log "Ocean Sentinel startup  (root: $ROOT)"

# --- 0. Preflight: required tools -------------------------------------------
command -v curl >/dev/null 2>&1 || { err "curl not found"; exit 1; }
command -v npm  >/dev/null 2>&1 || { err "npm not found"; exit 1; }
[ -x "$VENV_PY" ] || { err "backend venv missing: $VENV_PY"; exit 1; }
[ -d "$FRONTEND_DIR/node_modules" ] || {
    warn "frontend node_modules missing — running npm install (first run only)"
    ( cd "$FRONTEND_DIR" && npm install ) || { err "npm install failed"; exit 1; }
}

# -----------------------------------------------------------------------------
# Piper TTS server (voice alerts) on port 5174
# -----------------------------------------------------------------------------
PIPER_PORT=5174
PIPER_SERVER="$ROOT/hardware/piper_server.py"
if curl -sf "http://localhost:$PIPER_PORT/health" >/dev/null 2>&1; then
    ok "Piper TTS (voice) already running on :$PIPER_PORT — reusing it."
else
    log "Starting Piper TTS server (voice alerts) on :$PIPER_PORT ..."
    nohup bash "$ROOT/hardware/start_piper.sh" > "$ROOT/.ocean-piper.log" 2>&1 &
    for _ in $(seq 1 20); do
        curl -sf "http://localhost:$PIPER_PORT/health" >/dev/null 2>&1 && break
        sleep 1
    done
    if curl -sf "http://localhost:$PIPER_PORT/health" >/dev/null 2>&1; then
        ok "Piper TTS is up — voice alerts enabled."
    else
        warn "Piper TTS failed to start (voice alerts muted) — see $ROOT/.ocean-piper.log"
        warn "Verify ~/.local/bin/piper and the en_US-amy-medium.onnx voice model exist."
    fi
fi

# -----------------------------------------------------------------------------
# Backend (port 8000)
# -----------------------------------------------------------------------------
if curl -sf "http://localhost:$BACKEND_PORT/api/v1/health" >/dev/null 2>&1; then
    ok "Backend already running on :$BACKEND_PORT — reusing it."
else
    log "Starting FastAPI backend on :$BACKEND_PORT ..."
    ( cd "$BACKEND_DIR" && nohup "$VENV_PY" -m uvicorn app.main:app --host 0.0.0.0 --port "$BACKEND_PORT" \
        > "$ROOT/.ocean-backend.log" 2>&1 & )
    for _ in $(seq 1 30); do
        curl -sf "http://localhost:$BACKEND_PORT/api/v1/health" >/dev/null 2>&1 && break
        sleep 1
    done
    if curl -sf "http://localhost:$BACKEND_PORT/api/v1/health" >/dev/null 2>&1; then
        ok "Backend is up on :$BACKEND_PORT"
    else
        err "Backend failed to start — see $ROOT/.ocean-backend.log"
        exit 1
    fi
fi

# --- 0b. Backend-Host sanity check (informative only, no silent change) ------
if [ -n "$LAN_IP" ]; then
    CUR_HOST="$(grep -E 'BACKEND_HOST\s*=' "$FIRMWARE_DIR/config.h" 2>/dev/null | head -1 | grep -oE '"[0-9.]+"' | tr -d '"')"
    if [ -n "$CUR_HOST" ] && [ "$CUR_HOST" != "$LAN_IP" ]; then
        warn "config.h BACKEND_HOST=$CUR_HOST but this machine's LAN IP is $LAN_IP"
        warn "ESP32 cannot reach the backend until these match."
        if [ "$FIX_BACKEND_HOST" -eq 1 ]; then
            cp "$FIRMWARE_DIR/config.h" "$FIRMWARE_DIR/config.h.bak"
            sed -i "s|\(BACKEND_HOST\s*=\).*|\1\"$LAN_IP\";|" "$FIRMWARE_DIR/config.h"
            log "Updated BACKEND_HOST to $LAN_IP (backup saved as config.h.bak)."
        else
            warn "Re-run with:  $0 --fix-backend-host   (saves a backup first)"
        fi
    elif [ "$CUR_HOST" = "$LAN_IP" ]; then
        ok "config.h BACKEND_HOST matches LAN IP ($LAN_IP)."
    fi
fi

# -----------------------------------------------------------------------------
# ESP32 hardware
# -----------------------------------------------------------------------------
SERIAL="$({
    for d in /dev/ttyACM* /dev/ttyUSB*; do [ -e "$d" ] && echo "$d"; done
} | head -1)"

if [ -z "${SERIAL:-}" ]; then
    warn "No ESP32 USB serial device detected (/dev/ttyUSB* or /dev/ttyACM*)."
    warn "Skipping firmware compile/upload. If the board is plugged in, check the cable/USB/driver."
else
    ok "ESP32 detected on serial port: $SERIAL"

    # --- Arduino CLI + ESP32 core -------------------------------------------
    if [ ! -x "$ARD_CLI" ]; then
        warn "arduino-cli not found at $ARD_CLI — attempting install..."
        curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh \
            | BINDIR="$HOME/.local/bin" sh >/dev/null 2>&1 || { err "arduino-cli install failed"; exit 1; }
    fi
    ok "arduino-cli: $("$ARD_CLI" version 2>/dev/null | head -1 || echo present)"

    if ! "$ARD_CLI" core list 2>/dev/null | grep -q "esp32:esp32"; then
        log "Installing ESP32 board package (esp32:esp32)..."
        "$ARD_CLI" core update-index >/dev/null 2>&1 || true
        "$ARD_CLI" core install esp32:esp32 >/dev/null 2>&1 \
            || { err "ESP32 core install failed (may need internet)"; exit 1; }
    else
        COREVER="$("$ARD_CLI" core list 2>/dev/null | grep 'esp32:esp32' | awk '{print $2}')"
        ok "ESP32 core installed: $COREVER"
    fi

    # --- Ensure ArduinoJson library (>= v6, the sketch requires v6 API) ------
    if ! "$ARD_CLI" lib list 2>/dev/null | grep -qi "ArduinoJson"; then
        log "Installing ArduinoJson library..."
        "$ARD_CLI" lib install "ArduinoJson" >/dev/null 2>&1 \
            || { err "ArduinoJson install failed"; exit 1; }
    fi

    # --- Compile -------------------------------------------------------------
    log "Compiling firmware ($FQBN)..."
    if ! "$ARD_CLI" compile --fqbn "$FQBN" "$FIRMWARE_DIR" >/dev/null 2>&1; then
        warn "Compile reported messages; re-running to show them:"
        "$ARD_CLI" compile --fqbn "$FQBN" "$FIRMWARE_DIR" || { err "compile failed"; exit 1; }
    fi
    ok "Firmware compiled."

    # --- Upload --------------------------------------------------------------
    log "Uploading firmware to $SERIAL ..."
    "$ARD_CLI" upload -p "$SERIAL" --fqbn "$FQBN" "$FIRMWARE_DIR" >/dev/null 2>&1 \
        || "$ARD_CLI" upload -p "$SERIAL" --fqbn "$FQBN" "$FIRMWARE_DIR"
    ok "Upload complete. Board resets and runs the program automatically."

    # --- Wait for ONLINE -----------------------------------------------------
    log "Waiting for ESP32 to connect to Wi-Fi and send telemetry (device $DEVICE_ID)..."
    ONLINE=0
    for _ in $(seq 1 40); do
        if curl -sf "http://localhost:$BACKEND_PORT/api/v1/hardware/status?device_id=$DEVICE_ID" \
            | grep -Eq '"online"[[:space:]]*:[[:space:]]*true'; then
            ONLINE=1
            break
        fi
        sleep 3
    done

    if [ "$ONLINE" -eq 1 ]; then
        ok "ESP32 is ONLINE — live telemetry flowing to the backend."
    else
        warn "Backend reachable but ESP32 not yet ONLINE after ~120s."
        warn "Check config.h WIFI_SSID/PASSWORD and BACKEND_HOST (see note above)."
    fi
fi

# -----------------------------------------------------------------------------
# Frontend (port 5173)
# -----------------------------------------------------------------------------
if curl -sf "http://localhost:$FRONTEND_PORT" >/dev/null 2>&1; then
    ok "Frontend already running on :$FRONTEND_PORT — reusing it."
else
    log "Starting React/Vite frontend on :$FRONTEND_PORT ..."
    nohup npm --prefix "$FRONTEND_DIR" run dev > "$ROOT/.ocean-frontend.log" 2>&1 &
    for _ in $(seq 1 30); do
        curl -sf "http://localhost:$FRONTEND_PORT" >/dev/null 2>&1 && break
        sleep 1
    done
    if curl -sf "http://localhost:$FRONTEND_PORT" >/dev/null 2>&1; then
        ok "Frontend is up on :$FRONTEND_PORT"
    else
        warn "Frontend may still be booting — see $ROOT/.ocean-frontend.log"
    fi
fi

# -----------------------------------------------------------------------------
# Final status
# -----------------------------------------------------------------------------
echo
log "Ocean Sentinel should now be ready:"
echo "    Backend  http://localhost:$BACKEND_PORT/api/v1/docs"
echo "    Frontend http://localhost:$FRONTEND_PORT"
[ -n "${SERIAL:-}" ] && echo "    ESP32    serial=$SERIAL"
curl -sf "http://localhost:$BACKEND_PORT/api/v1/hardware/status?device_id=$DEVICE_ID" \
    | grep -Eo '"online"[[:space:]]*:[[:space:]]*[a-z]+' | sed 's/^/    status   /' || echo "    status   (no telemetry yet)"
echo
log "Stop everything with:  $ROOT/stop_ocean_sentinel.sh"
exit 0
