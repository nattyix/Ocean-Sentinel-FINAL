// Ocean Sentinel ESP32 firmware configuration — EXAMPLE (placeholders only).
//
// Copy this file to config.h, fill in the real values, and upload
// firmware.ino from the Arduino IDE (Board: "ESP32 Dev Module").
//
// config.h is machine-local and excluded from git; do NOT commit real
// Wi-Fi credentials or the device token. See hardware/esp32/README.md for
// wiring/flashing instructions.

#pragma once

// --- Wi-Fi credentials ------------------------------------------------
const char* WIFI_SSID = "YourNetworkName";
const char* WIFI_PASSWORD = "YourNetworkPassword";

// --- Ocean Sentinel backend -------------------------------------------
//
// CLOUD (default): BACKEND_HOST is the hostname Render gave your service,
// e.g. "ocean-sentinel-xxxx.onrender.com" — no scheme, no trailing slash.
// The device then talks HTTPS to port 443 and needs no laptop at all.
//
// LOCAL DEMO (optional): comment out USE_HTTPS, set BACKEND_HOST to the LAN
// IP of the machine running uvicorn, and set BACKEND_PORT to 8000.
#define USE_HTTPS 1
const char* BACKEND_HOST = "your-service.onrender.com";
const int BACKEND_PORT = 443;
const char* API_PREFIX = "/api/v1";

// --- Device credential -------------------------------------------------
// Must equal DEVICE_TOKEN on the backend (Render -> ocean-sentinel ->
// Environment). Sent as the X-Device-Token header on telemetry, command
// polls and command acks; the backend rejects them without it. Set "" only
// when pointing at an unauthenticated local backend.
const char* DEVICE_TOKEN = "paste-device-token-here";

// --- TLS root CA -------------------------------------------------------
// Verifies the backend's HTTPS certificate. Render uses Let's Encrypt, so
// the ISRG Root X1 certificate below is correct as-is. Refresh it any time
// with:  curl -s https://letsencrypt.org/certs/isrgrootx1.pem
// Leave empty only for debugging: TLS stays encrypted but is NOT verified.
static const char* ROOT_CA = R"PEM(
-----BEGIN CERTIFICATE-----
MIIFazCCA1OgAwIBAgIRAIIQz7DSQONZRGPgu2OCiwAwDQYJKoZIhvcNAQELBQAw
TzELMAkGA1UEBhMCVVMxKTAnBgNVBAoTIEludGVybmV0IFNlY3VyaXR5IFJlc2Vh
cmNoIEdyb3VwMRUwEwYDVQQDEwxJU1JHIFJvb3QgWDEwHhcNMTUwNjA0MTEwNDM4
WhcNMzUwNjA0MTEwNDM4WjBPMQswCQYDVQQGEwJVUzEpMCcGA1UEChMgSW50ZXJu
ZXQgU2VjdXJpdHkgUmVzZWFyY2ggR3JvdXAxFTATBgNVBAMTDElTUkcgUm9vdCBY
MTCCAiIwDQYJKoZIhvcNAQEBBQADggIPADCCAgoCggIBAK3oJHP0FDfzm54rVygc
h77ct984kIxuPOZXoHj3dcKi/vVqbvYATyjb3miGbESTtrFj/RQSa78f0uoxmyF+
0TM8ukj13Xnfs7j/EvEhmkvBioZxaUpmZmyPfjxwv60pIgbz5MDmgK7iS4+3mX6U
A5/TR5d8mUgjU+g4rk8Kb4Mu0UlXjIB0ttov0DiNewNwIRt18jA8+o+u3dpjq+sW
T8KOEUt+zwvo/7V3LvSye0rgTBIlDHCNAymg4VMk7BPZ7hm/ELNKjD+Jo2FR3qyH
B5T0Y3HsLuJvW5iB4YlcNHlsdu87kGJ55tukmi8mxdAQ4Q7e2RCOFvu396j3x+UC
B5iPNgiV5+I3lg02dZ77DnKxHZu8A/lJBdiB3QW0KtZB6awBdpUKD9jf1b0SHzUv
KBds0pjBqAlkd25HN7rOrFleaJ1/ctaJxQZBKT5ZPt0m9STJEadao0xAH0ahmbWn
OlFuhjuefXKnEgV4We0+UXgVCwOPjdAvBbI+e0ocS3MFEvzG6uBQE3xDk3SzynTn
jh8BCNAw1FtxNrQHusEwMFxIt4I7mKZ9YIqioymCzLq9gwQbooMDQaHWBfEbwrbw
qHyGO0aoSCqI3Haadr8faqU9GY/rOPNk3sgrDQoo//fb4hVC1CLQJ13hef4Y53CI
rU7m2Ys6xt0nUW7/vGT1M0NPAgMBAAGjQjBAMA4GA1UdDwEB/wQEAwIBBjAPBgNV
HRMBAf8EBTADAQH/MB0GA1UdDgQWBBR5tFnme7bl5AFzgAiIyBpY9umbbjANBgkq
hkiG9w0BAQsFAAOCAgEAVR9YqbyyqFDQDLHYGmkgJykIrGF1XIpu+ILlaS/V9lZL
ubhzEFnTIZd+50xx+7LSYK05qAvqFyFWhfFQDlnrzuBZ6brJFe+GnY+EgPbk6ZGQ
3BebYhtF8GaV0nxvwuo77x/Py9auJ/GpsMiu/X1+mvoiBOv/2X/qkSsisRcOj/KK
NFtY2PwByVS5uCbMiogziUwthDyC3+6WVwW6LLv3xLfHTjuCvjHIInNzktHCgKQ5
ORAzI4JMPJ+GslWYHb4phowim57iaztXOoJwTdwJx4nLCgdNbOhdjsnvzqvHu7Ur
TkXWStAmzOVyyghqpZXjFaH3pO3JLF+l+/+sKAIuvtd7u+Nxe5AW0wdeRlN8NwdC
jNPElpzVmbUq4JUagEiuTDkHzsxHpFKVK7q4+63SM1N95R1NbdWhscdCb+ZAJzVc
oyi3B43njTOQ5yOf+1CceWxG1bQVs5ZufpsMljq4Ui0/1lvh+wjChP4kqKOJ2qxq
4RgqsahDYVvTH9w7jXbyLeiNdd8XM2w9U/t7y0Ff/9yi0GE44Za4rF2LN9d11TPA
mRGunUHBcnWEvgJBQl9nJEiU0Zsnvgc/ubhPgXRR4Xq37Z0j4r7g1SgEEzwxA57d
emyPxgcYxn/eR44/KJ4EBs+lVDR3veyJm+kXQ99b21/+jh5Xos1AnX5iItreGCc=
-----END CERTIFICATE-----
)PEM";

// --- Device identity ---------------------------------------------------
const char* DEVICE_ID = "esp32-001";
const char* FIRMWARE_VERSION = "1.1.0";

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
