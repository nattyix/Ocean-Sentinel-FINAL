#!/usr/bin/env python3
"""Simulates ESP32 telemetry heartbeats to keep the device online for demo/development.

Usage: python scripts/simulate_telemetry.py [--url URL] [--interval SECONDS]
"""

import argparse
import json
import random
import time
import urllib.request
from typing import Any, cast


def send_telemetry(url: str, sequence: int, uptime_ms: int) -> dict[str, Any]:
    payload = {
        "device_id": "esp32-001",
        "sequence": sequence,
        "timestamp_ms": uptime_ms,
        "firmware_version": "1.0.0",
        "uptime_s": uptime_ms // 1000,
        "accelerometer": {
            "x": random.uniform(-0.5, 0.5),
            "y": random.uniform(-0.5, 0.5),
            "z": 9.8 + random.uniform(-0.1, 0.1),
        },
        "gyroscope": {
            "x": random.uniform(-1.0, 1.0),
            "y": random.uniform(-1.0, 1.0),
            "z": random.uniform(-1.0, 1.0),
        },
        "magnetic_field": {
            "x": random.uniform(-30.0, 30.0),
            "y": random.uniform(-30.0, 30.0),
            "z": random.uniform(-30.0, 30.0),
        },
        "sensor_status": {
            "mpu6050": "ok",
            "magnetometer": "ok",
            "magnetometer_model": "HMC5883L",
        },
        "device_status": "online",
    }

    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as resp:
        return cast("dict[str, Any]", json.loads(resp.read()))


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate ESP32 telemetry")
    parser.add_argument("--url", default="http://localhost:8000/api/v1/hardware/telemetry")
    parser.add_argument("--interval", type=float, default=2.0, help="Heartbeat interval in seconds")
    args = parser.parse_args()

    seq = 0
    uptime_ms = 0
    start_time = time.time()
    print(f"Sending telemetry to {args.url} every {args.interval}s (Ctrl+C to stop)", flush=True)
    while True:
        try:
            result = send_telemetry(args.url, seq, uptime_ms)
            print(f"[seq={seq}] {result.get('status', 'unknown')}", flush=True)
        except Exception as e:
            print(f"[seq={seq}] ERROR: {e}", flush=True)
        seq += 1
        uptime_ms = int((time.time() - start_time) * 1000)
        time.sleep(args.interval)


if __name__ == "__main__":
    main()
