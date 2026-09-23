# Sprint 6 — Physical Vessel Prototype

Connects the Ocean Sentinel software to a physical ESP32 edge controller. A
real **Fusion Engine result** travels over Wi-Fi to the board and drives
**LEDs + buzzer**; an **MPU-6050** and **magnetometer** stream real vessel
telemetry back into the backend for the dashboard.

## Honesty commitments (applied throughout this sprint)

- The MPU-6050 measures **vessel motion** — it does **not** detect rogue waves.
- The magnetometer measures the **local magnetic field** — it does **not**
  reproduce geomagnetic storms.
- The LED/buzzer state is always derived **server-side** from a real
  `/fusion/predict` result (`app/services/hardware/alerting.py`) — never
  fabricated by the frontend, the demo, or the firmware.
- The navigation advisory is **deterministic geometry** (route vs. hazard-zone
  great-circle cone test), explicitly labelled as *not* an AI prediction.

## Architecture

```
ESP32 (edge)  ──REST/JSON──►  FastAPI backend  ──►  React dashboard
  MPU-6050            POST /hardware/telemetry      Vessel Telemetry page
  Magnetometer        GET  /hardware/status
  LEDs (green/        GET  /hardware/command   ◄──  Fusion Engine result
   yellow/red)        POST /hardware/command/ack     (/fusion/predict)
  Buzzer              POST /hardware/command         navigation advisory
  Firmware: hardware/esp32/firmware/firmware.ino
```

Transport is **plain REST polling** (2 s telemetry, 1 s command poll) — the
most failure-tolerant option for a demo and consistent with the rest of the
REST-only codebase. WebSocket/MQTT were consciously rejected: extra transport
+ keepalive complexity with no benefit for this deliverable.

## Backend (all under `/api/v1`)

| Endpoint | Purpose |
|---|---|
| `POST /hardware/telemetry` | ESP32 heartbeat + sensor readings; deduped by `(device_id, sequence)` |
| `GET /hardware/status` | Device presence + sensor health; `online` derived server-side (15 s timeout) |
| `GET /hardware/command` | Latest command for a device (ESP32 polls this); 404 = nothing new |
| `POST /hardware/command/ack` | Idempotent ack so the UI can show "applied" |
| `POST /hardware/command` | Demo/admin: `{ device_id, risk_tier, source, nav_advisory }` → command string derived from tier |
| `POST /navigation/advisory` | Deterministic advisory: `{ vessel_lat/lon/heading, hazard_center_lat/lon, radius, safety_margin, risk_tier }` |

Fusion integration: every `POST /fusion/predict` automatically dispatches a
command for the default device (`esp32-001`) with the real `overall_risk`
tier and `source="fusion"` — so Mission Control and the Fusion dashboard drive
the hardware with zero extra work.

### Risk → command mapping (single source of truth in `alerting.py`)

| Fusion tier | Command | LEDs | Buzzer |
|---|---|---|---|
| SAFE / LOW | SAFE | green | off |
| MODERATE | WARNING | yellow | off |
| HIGH / CRITICAL | CRITICAL | red | on |

## Telemetry JSON (ESP32 → backend)

```json
{
  "device_id": "esp32-001",
  "sequence": 1234,
  "timestamp_ms": 843210,
  "firmware_version": "1.0.0",
  "uptime_s": 650,
  "device_status": "online",
  "accelerometer": { "x": 0.12, "y": -0.08, "z": 9.81 },
  "gyroscope": { "x": 0.42, "y": 0.05, "z": -0.31 },
  "magnetic_field": { "x": 48.2, "y": 1.1, "z": -12.4 },
  "sensor_status": {
    "mpu6050": "ok",
    "magnetometer": "ok",
    "magnetometer_model": "HMC5883L"
  }
}
```

Units: m/s², °/s, µT. A sensor that fails to initialize reports
`"unavailable"` and zeros — never fabricated readings.

## Frontend

`src/pages/hardware/HardwarePage.tsx` + `src/components/hardware/`:

- **HardwareTelemetryPanel** — device presence (ONLINE/OFFLINE), last-update
  age, firmware, sensor health pills, and live X/Y/Z acceleration, gyro and
  magnetic-field values. Polls `/status` every 2 s, `/telemetry` every 4 s.
- **HardwareAlertPanel** — LED readout (green/yellow/red), buzzer state,
  current command message with its embedded navigation advisory, and command
  history. Polls `/commands` every 5 s.
- **HardwareDemoPanel** — *SIMULATE ROGUE WAVE* / *NORMAL OPERATION* buttons
  that run the **real** fusion engine, compute the advisory, and dispatch a
  physical command, showing the full chain's outputs.

## Firmware (`hardware/esp32/firmware/`)

- `firmware.ino` — single sketch, register-level I2C drivers (no sensor
  libraries), only ArduinoJson v6 as a dependency.
- Auto-detects HMC5883L (0x1E) vs QMC5883L (0x0D) magnetometer.
- Pins (edit `config.h`): SCL=22, SDA=21, LEDs=25/26/27, buzzer=14.
- Safety: Wi-Fi loss forces buzzer **off** + yellow blink; safe boot default
  (all off); unknown command → SAFE.

## Demo procedure

1. Start backend + frontend; open **Vessel Telemetry** (`/hardware`).
2. Power the ESP32 → panel shows ONLINE and live readings within ~2 s.
3. Press **SIMULATE ROGUE WAVE** → red LED + buzzer fire within ~1 s as the
   fusion risk becomes HIGH/CRITICAL, the advisory computes an alteration, and
   the command reaches the board. The dashboard shows all three outputs.
4. Press **NORMAL OPERATION** → green, buzzer off.
5. Kill the backend / Wi-Fi → buzzer forces off, yellow blinks (link-lost).

## Tests

- `backend/tests/test_hardware_api.py`
- `backend/tests/services/test_hardware_service.py`
- `backend/tests/services/test_hardware_alerting.py`
- `backend/tests/services/test_navigation_advisory.py`

Run: `cd backend && .venv/bin/python -m pytest`. Full suite: **166 passed**.
Frontend: `npm run build`, `npm run lint`, `npm run format:check` all green.

## Firmware verification on real hardware (Sprint 6)

Compiled with `arduino-cli` (esp32 Arduino core 3.x, ArduinoJson v6) and
uploaded to a physical ESP32-D0WD-V3 dev board (CP2102 USB-UART, board MAC
`30:76:f5:e6:49:a0`). `esptool` wrote all four images and hash-verified them:

| Image | Offset | Result |
|---|---|---|
| bootloader | 0x1000 | written + verified |
| partitions | 0x8000 | written + verified |
| boot_app0 | 0xe000 | written + verified |
| firmware.ino.bin (1,054,768 B) | 0x10000 | written + verified |

Boot output captured from the serial port at 115200 8N1 (firmware runs exactly
as written — one status dot per `delay(400)`):

```
Ocean Sentinel ESP32 edge controller boot
[mpu] MPU-6050 unavailable
[mag] magnetometer unavailable (unknown)
[wifi] connecting to YourNetworkName
.....<15 s of dots @ 400 ms each>.....
[wifi] FAILED — will keep retrying in loop()
[wifi] connection lost — actuators forced safe
[wifi] connecting to YourNetworkName
.....<repeats every ~5 s>.....
```

Notes on the run:

- `[mpu]`/`[mag]` report `unavailable` because no I2C sensor was wired to the
  board during this test — the honest "not detected" path, not fabricated data.
- Wi-Fi uses the placeholder credentials in `config.h`, so the board correctly
  never associates and the heartbeat/command chain cannot be observed until a
  real SSID is set. The Wi-Fi retry state machine, LED-safe link-lost handler,
  and the 15 s connect timeout + 5 s reconnect cadence are all confirmed on
  silicon.
- The ROM bootloader banner appears at its ROM-default baud (aliased as noise
  when the capture is at 115200); the app runs at 115200.

## Remaining / not done

- Live end-to-end run (backend + board on a real SSID) to observe telemetry
  heartbeat and command-driven LEDs/buzzer. Requires setting `WIFI_SSID` /
  `WIFI_PASSWORD` in `config.h` and re-flashing.
- Magnetometer output is uncalibrated (no hard/soft-iron correction) — the
  demo claims only relative field changes, never absolute precision.
