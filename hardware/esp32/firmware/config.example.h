// Ocean Sentinel ESP32 firmware configuration — EXAMPLE (placeholders only).
//
// Copy this file to config.h, fill in the real values, and upload
// firmware.ino from the Arduino IDE (Board: "ESP32 Dev Module").
//
// config.h is machine-local and excluded from git; do NOT commit real
// Wi-Fi credentials. See hardware/esp32/README.md for wiring/flashing.

#pragma once

// --- Wi-Fi credentials ------------------------------------------------
const char* WIFI_SSID = "YourNetworkName";
const char* WIFI_PASSWORD = "YourNetworkPassword";

// --- Ocean Sentinel backend -------------------------------------------
// Address of the machine running `uvicorn app.main:app` (the laptop hosting
// the backend during the demo). Use the LAN IP, not "localhost", when the
// ESP32 is on the same Wi-Fi network.
const char* BACKEND_HOST = "192.168.1.100";
const int BACKEND_PORT = 8000;
const char* API_PREFIX = "/api/v1";

// --- Device identity ---------------------------------------------------
const char* DEVICE_ID = "esp32-001";
const char* FIRMWARE_VERSION = "1.0.0";

// --- Timing (milliseconds) --------------------------------------------
const unsigned long TELEMETRY_INTERVAL_MS = 2000;    // heartbeat / sensor push
const unsigned long COMMAND_POLL_INTERVAL_MS = 1000; // risk-command poll
const unsigned long WIFI_CONNECT_TIMEOUT_MS = 15000; // per connect attempt

// --- Pin mapping --------------------------------------------------------
// LED anodes go to GPIOs via 220-330 ohm resistors; cathode to GND.
// The buzzer module is LOW-level-trigger (label: "Buzzer module — Low level
// trigger"): LOW = on, HIGH = off. VCC to 5V, I/O to the GPIO, GND to GND.
const int PIN_LED_GREEN = 25;
const int PIN_LED_YELLOW = 26;
const int PIN_LED_RED = 27;
const int PIN_BUZZER = 14;

// --- I2C addresses ------------------------------------------------------
const uint8_t MPU6050_ADDR = 0x68;  // accelerometer + gyroscope
const uint8_t MAG_HMC_ADDR = 0x1E;  // HMC5883L magnetometer
const uint8_t MAG_QMC_ADDR = 0x0D;  // QMC5883L magnetometer (common on cheap breakouts)

// --- Sensor reading structs ----------------------------------------------
// Deliberately defined in this header (not the sketch): the Arduino sketch
// preprocessor auto-generates prototypes for functions that take these
// structs by reference and emits them BEFORE struct definitions that live in
// the sketch, which fails to compile. Relocation only — no design change.
struct MpuReading {
  float accelXMs2, accelYMs2, accelZMs2;  // m/s^2
  float gyroXDps, gyroYDps, gyroZDps;     // degrees/second
};

struct MagReading {
  float xUt, yUt, zUt;  // microtesla
};
