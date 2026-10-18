// Ocean Sentinel — ESP32 edge controller firmware (Sprint 6).
//
// The physical vessel prototype. Reads the MPU-6050 (vessel motion) and the
// magnetometer (local magnetic field), pushes them as JSON telemetry to the
// Ocean Sentinel backend over Wi-Fi, polls for risk-driven alert commands,
// and drives LEDs + buzzer accordingly.
//
// Honesty (per the Sprint 6 brief):
//   - The MPU-6050 measures vessel motion. It does NOT detect rogue waves.
//   - The magnetometer measures the local magnetic field. It does NOT
//     reproduce large-scale geomagnetic storms.
//   - The LED/buzzer state always comes from a REAL Fusion Engine result
//     pushed through the backend; nothing here fabricates risk.
//
// Libraries required (Arduino IDE -> Library Manager):
//   - ArduinoJson  (v6.x — this sketch uses the v6 StaticJsonDocument API)
// Board: "ESP32 Dev Module". See hardware/esp32/README.md for wiring.

#include <Arduino.h>
#include <ArduinoJson.h>
#include <HTTPClient.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <Wire.h>

#include "config.h"

// ---------------------------------------------------------------------------
// Minimal I2C helpers
// ---------------------------------------------------------------------------

bool i2cWriteByte(uint8_t addr, uint8_t reg, uint8_t value) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  Wire.write(value);
  return Wire.endTransmission() == 0;
}

int i2cReadBytes(uint8_t addr, uint8_t reg, uint8_t* out, uint8_t count) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission() != 0) return -1;
  Wire.requestFrom(addr, count);
  if (Wire.available() < count) return -1;
  for (uint8_t i = 0; i < count; i++) out[i] = Wire.read();
  return count;
}

int16_t i2cReadInt16(uint8_t addr, uint8_t regHi) {
  uint8_t buf[2];
  if (i2cReadBytes(addr, regHi, buf, 2) != 2) return 0;
  return (int16_t)((uint16_t)(buf[0] << 8) | buf[1]);
}

// ---------------------------------------------------------------------------
// MPU-6050 driver (accelerometer + gyroscope). Minimal register-level driver,
// no external sensor library, so the firmware needs only ArduinoJson + the
// ESP32 core. Configured for ±8g / ±500 dps.
// ---------------------------------------------------------------------------

bool mpuOk = false;

bool mpuBegin() {
  if (!i2cWriteByte(MPU6050_ADDR, 0x6B, 0x00)) return false;  // wake (PWR_MGMT_1)
  delay(10);
  if (!i2cWriteByte(MPU6050_ADDR, 0x1C, 0x10)) return false;  // ACCEL_CONFIG ±8g
  if (!i2cWriteByte(MPU6050_ADDR, 0x1B, 0x08)) return false;  // GYRO_CONFIG ±500 dps
  delay(10);
  uint8_t who = 0;
  if (i2cReadBytes(MPU6050_ADDR, 0x75, &who, 1) != 1) return false;
  return who == 0x68 || who == 0x70;  // MPU-6050 (0x68) or MPU-6500-family (0x70)
}

bool mpuRead(MpuReading& out) {
  out = {};
  if (!mpuOk) {
    return false;
  }
  uint8_t buf[14];
  if (i2cReadBytes(MPU6050_ADDR, 0x3B, buf, 14) != 14) return false;

  int16_t ax = (int16_t)((uint16_t)(buf[0] << 8) | buf[1]);
  int16_t ay = (int16_t)((uint16_t)(buf[2] << 8) | buf[3]);
  int16_t az = (int16_t)((uint16_t)(buf[4] << 8) | buf[5]);
  int16_t gx = (int16_t)((uint16_t)(buf[8] << 8) | buf[9]);
  int16_t gy = (int16_t)((uint16_t)(buf[10] << 8) | buf[11]);
  int16_t gz = (int16_t)((uint16_t)(buf[12] << 8) | buf[13]);

  const float ACCEL_SCALE = 9.80665f / 4096.0f;  // ±8g -> 4096 LSB/g
  const float GYRO_SCALE = 1.0f / 65.5f;         // ±500 dps -> 65.5 LSB/dps
  out.accelXMs2 = ax * ACCEL_SCALE;
  out.accelYMs2 = ay * ACCEL_SCALE;
  out.accelZMs2 = az * ACCEL_SCALE;
  out.gyroXDps = gx * GYRO_SCALE;
  out.gyroYDps = gy * GYRO_SCALE;
  out.gyroZDps = gz * GYRO_SCALE;
  return true;
}

// ---------------------------------------------------------------------------
// Magnetometer driver — auto-detects the two most common breakout ICs on the
// I2C bus: HMC5883L (0x1E) and the register-compatible QMC5883L (0x0D).
// Output is reported in microtesla (uT); scale constants are from each IC's
// datasheet. This is NOT a calibrated magnetometer — the demo only claims
// relative field changes, never absolute precision.
// ---------------------------------------------------------------------------

bool magOk = false;
String magModel = "unknown";
uint8_t magAddr = 0;
uint8_t magDataReg = 0;
float magScaleUt = 1.0f;  // uT per LSB

bool magBegin() {
  // QMC5883L at 0x0D (most cheap "HMC5883L" breakouts are actually this).
  // Control 1: OSR512, 8G, 50 Hz, continuous mode. Control 2 remains default.
  if (i2cWriteByte(MAG_QMC_ADDR, 0x09, 0x15)) {
    if (i2cWriteByte(MAG_QMC_ADDR, 0x0B, 0x01)) {  // set/reset period
      magAddr = MAG_QMC_ADDR;
      magDataReg = 0x00;
      magScaleUt = 100.0f / 3000.0f;  // 3000 LSB/gauss at 8G -> uT
      magModel = "QMC5883L";
      magOk = true;
      return true;
    }
  }
  // HMC5883L at 0x1E.
  if (i2cWriteByte(MAG_HMC_ADDR, 0x02, 0x00)) {  // mode: continuous
    if (i2cWriteByte(MAG_HMC_ADDR, 0x00, 0x70)) {  // config A: 8 samples, 15 Hz
      if (i2cWriteByte(MAG_HMC_ADDR, 0x01, 0x20)) {  // config B: ±1.3 gauss
        magAddr = MAG_HMC_ADDR;
        magDataReg = 0x03;
        magScaleUt = 100.0f / 1090.0f;  // 1090 LSB/gauss -> uT
        magModel = "HMC5883L";
        magOk = true;
        return true;
      }
    }
  }
  return false;
}

bool magRead(MagReading& out) {
  out = {};
  if (!magOk) {
    return false;
  }
  uint8_t buf[6];
  if (i2cReadBytes(magAddr, magDataReg, buf, 6) != 6) return false;
  // QMC data is little-endian X/Y/Z; HMC data is big-endian X/Z/Y.
  int16_t x, y, z;
  if (magAddr == MAG_QMC_ADDR) {
    x = (int16_t)((uint16_t)(buf[1] << 8) | buf[0]);
    y = (int16_t)((uint16_t)(buf[3] << 8) | buf[2]);
    z = (int16_t)((uint16_t)(buf[5] << 8) | buf[4]);
  } else {
    x = (int16_t)((uint16_t)(buf[0] << 8) | buf[1]);
    z = (int16_t)((uint16_t)(buf[2] << 8) | buf[3]);
    y = (int16_t)((uint16_t)(buf[4] << 8) | buf[5]);
  }
  out.xUt = x * magScaleUt;
  out.yUt = y * magScaleUt;
  out.zUt = z * magScaleUt;
  return true;
}

// ---------------------------------------------------------------------------
// LED + buzzer driver. Safe default on boot: everything off.
// ---------------------------------------------------------------------------

// Tracks the last actuator output so the debug prints fire only on real
// transitions (never a flood while a LED is blinking at 1 Hz).
bool lastGreen = false, lastYellow = false, lastRed = false, lastBuzzer = false;
bool actuatorsInited = false;

void setActuators(bool green, bool yellow, bool red, bool buzzer) {
  digitalWrite(PIN_LED_GREEN, green ? HIGH : LOW);
  digitalWrite(PIN_LED_YELLOW, yellow ? HIGH : LOW);
  digitalWrite(PIN_LED_RED, red ? HIGH : LOW);
  // The buzzer module is LOW-level-trigger: LOW = on, HIGH = off.
  digitalWrite(PIN_BUZZER, buzzer ? LOW : HIGH);

  if (actuatorsInited) {
    if (green != lastGreen) Serial.printf("[LED] GREEN %s\n", green ? "ON" : "OFF");
    if (yellow != lastYellow) Serial.printf("[LED] YELLOW %s\n", yellow ? "ON" : "OFF");
    if (red != lastRed) Serial.printf("[LED] RED %s\n", red ? "ON" : "OFF");
    if (buzzer != lastBuzzer) Serial.printf("[BUZZER] %s\n", buzzer ? "ON" : "OFF");
  }
  lastGreen = green;
  lastYellow = yellow;
  lastRed = red;
  lastBuzzer = buzzer;
  actuatorsInited = true;
}

// ---------------------------------------------------------------------------
// Alert state + non-blocking blink driver.
//   SAFE     -> green on
//   WARNING  -> yellow blinking (1 Hz, 50% duty)
//   CRITICAL -> red blinking + buzzer on
// Blink timing is driven from loop() with millis(), never delay(), so Wi-Fi,
// telemetry, and command polling are never blocked. Every new command clears
// the previous LED/buzzer output before applying the new state.
// ---------------------------------------------------------------------------

enum AlertLevel { ALERT_SAFE, ALERT_WARNING, ALERT_CRITICAL };

AlertLevel alertLevel = ALERT_SAFE;
bool blinkPhase = false;
unsigned long lastBlinkMs = 0;
const unsigned long BLINK_INTERVAL_MS = 500;  // 1 Hz blink, 50% duty

void renderAlertState() {
  switch (alertLevel) {
    case ALERT_WARNING:
      setActuators(false, blinkPhase, false, false);
      break;
    case ALERT_CRITICAL:
      setActuators(false, false, blinkPhase, true);
      break;
    default:  // ALERT_SAFE and anything unknown: safe default
      setActuators(true, false, false, false);
      break;
  }
}

void applyCommand(String command, String riskTier) {
  if (command == "WARNING") {
    alertLevel = ALERT_WARNING;
    Serial.println("LED ALERT: MODERATE");
  } else if (command == "CRITICAL") {
    alertLevel = ALERT_CRITICAL;
    Serial.printf("LED ALERT: %s\n", riskTier == "HIGH" ? "HIGH" : "CRITICAL");
  } else {  // SAFE and anything unknown: safe default
    alertLevel = ALERT_SAFE;
    Serial.println("LED ALERT: NORMAL");
  }
  // Reset the blink phase so a new command starts clean and the previous
  // LED/buzzer state is cleared immediately.
  blinkPhase = false;
  lastBlinkMs = millis();
  renderAlertState();
}

// Advances the blink phase and re-renders. Skipped while linkLost is set so
// it never fights the dedicated link-lost yellow blink.
void runAlertBlink(unsigned long now) {
  if (alertLevel == ALERT_SAFE) return;
  if (now - lastBlinkMs >= BLINK_INTERVAL_MS) {
    lastBlinkMs = now;
    blinkPhase = !blinkPhase;
    renderAlertState();
  }
}

// ---------------------------------------------------------------------------
// TEMPORARY actuator hardware self-test (diagnostic only — remove after use).
// Set ACTUATOR_SELFTEST_ENABLED to 0 to disable. Runs once at boot BEFORE
// Wi-Fi connects: drives each actuator in turn so you can confirm the real
// GPIO numbers, the LED polarity (active-high vs active-low), and the buzzer
// polarity/type (active-LOW, active-HIGH, or passive/PWM) on the physical
// board. Watch the serial output and the physical hardware.
// ---------------------------------------------------------------------------

#define ACTUATOR_SELFTEST_ENABLED 0

void runActuatorSelfTest() {
#if ACTUATOR_SELFTEST_ENABLED
  Serial.println("\n[SELFTEST] actuator self-test starting (watch the physical board)");
  Serial.printf("[SELFTEST] config: GREEN=GPIO%d YELLOW=GPIO%d RED=GPIO%d BUZZER=GPIO%d\n",
                PIN_LED_GREEN, PIN_LED_YELLOW, PIN_LED_RED, PIN_BUZZER);

  Serial.println("[SELFTEST] GREEN HIGH 1s (should light if active-high)");
  setActuators(true, false, false, false); delay(1000);
  Serial.println("[SELFTEST] GREEN LOW 1s (should go out)");
  setActuators(false, false, false, false); delay(1000);

  Serial.println("[SELFTEST] YELLOW HIGH 1s (should light if active-high)");
  setActuators(false, true, false, false); delay(1000);
  Serial.println("[SELFTEST] YELLOW LOW 1s (should go out)");
  setActuators(false, false, false, false); delay(1000);

  Serial.println("[SELFTEST] RED HIGH 1s (should light if active-high)");
  setActuators(false, false, true, false); delay(1000);
  Serial.println("[SELFTEST] RED LOW 1s (should go out)");
  setActuators(false, false, false, false); delay(1000);

  Serial.println("[SELFTEST] BUZZER LOW 1.5s (active-LOW module should sound now)");
  setActuators(false, false, false, true); delay(1500);
  Serial.println("[SELFTEST] BUZZER HIGH 1.5s (active-HIGH module should sound now)");
  setActuators(false, false, false, false); delay(1500);

  Serial.println("[SELFTEST] BUZZER PWM 2500Hz 1.5s (PASSIVE module should sound now)");
  ledcAttach(PIN_BUZZER, 2500, 8);
  ledcWrite(PIN_BUZZER, 128);  // ~50% duty
  delay(1500);
  ledcWrite(PIN_BUZZER, 0);
  ledcDetach(PIN_BUZZER);
  pinMode(PIN_BUZZER, OUTPUT);
  setActuators(false, false, false, false);

  Serial.println("[SELFTEST] done — all outputs cleared, booting normally\n");
#endif
}

// ---------------------------------------------------------------------------
// Backend client (plain REST — matches the Ocean Sentinel architecture).
//
// Cloud deployments terminate TLS at the platform (Render serves HTTPS on
// port 443), so when USE_HTTPS is defined the requests go through one
// persistent WiFiClientSecure configured with the platform's root CA, and
// every device-facing call carries the X-Device-Token secret the backend
// requires. Sensor drivers and the device identity are unchanged.
// ---------------------------------------------------------------------------

#ifdef USE_HTTPS
WiFiClientSecure secureTlsClient;

void backendTlsBegin() {
  if (ROOT_CA[0] != '\0') {
    secureTlsClient.setCACert(ROOT_CA);
    Serial.println("[tls] root CA loaded; certificate verification ON");
  } else {
    // Last resort so the node still boots if the CA block was not filled in.
    secureTlsClient.setInsecure();
    Serial.println("[tls] WARNING: ROOT_CA empty — TLS encryption ON, verification OFF");
  }
}
#endif

/** Open an HTTP(S) request on the shared backend base URL. */
void backendBegin(HTTPClient& http, const String& url) {
  http.setConnectTimeout(5000);
  http.setTimeout(8000);
#ifdef USE_HTTPS
  http.begin(secureTlsClient, url);
#else
  http.begin(url);
#endif
}

/** Attach the device credential (no-op when none is configured). */
void backendAuth(HTTPClient& http) {
  if (DEVICE_TOKEN[0] != '\0') http.addHeader("X-Device-Token", DEVICE_TOKEN);
}

String backendBase() {
#ifdef USE_HTTPS
  return String("https://") + BACKEND_HOST + ":" + BACKEND_PORT + API_PREFIX;
#else
  return String("http://") + BACKEND_HOST + ":" + BACKEND_PORT + API_PREFIX;
#endif
}

unsigned long lastTelemetryMs = 0;
unsigned long lastCommandPollMs = 0;
unsigned long sequence = 0;          // increments every telemetry interval, Wi-Fi or not
unsigned long totalSent = 0;         // total telemetry intervals elapsed
unsigned long lastAppliedCommandId = 0;
String appliedCommand = "";
String appliedRiskTier = "";
unsigned long pendingAckCommandId = 0;

const unsigned long BACKEND_LINK_LOSS_MS = 10000;
unsigned long backendFailureSinceMs = 0;
bool backendPollRequired = true;
bool linkLost = true;

void noteBackendResult(bool ok) {
  if (ok) {
    backendFailureSinceMs = 0;
    return;
  }
  if (WiFi.status() != WL_CONNECTED) return;
  unsigned long now = millis();
  if (backendFailureSinceMs == 0) backendFailureSinceMs = now;
  if (!linkLost && now - backendFailureSinceMs >= BACKEND_LINK_LOSS_MS) {
    linkLost = true;
    backendPollRequired = true;
    setActuators(false, false, false, false);
    Serial.println("[http] backend unavailable; actuators forced safe");
  }
}

/** Read sensors, build JSON payload, and POST to the backend.
 *  Returns true on HTTP success. */
bool postTelemetry(unsigned long seq) {
  MpuReading mpu = {};
  MagReading mag = {};
  bool mpuReadOk = mpuRead(mpu);
  bool magReadOk = magRead(mag);

  StaticJsonDocument<512> doc;
  doc["device_id"] = DEVICE_ID;
  doc["sequence"] = seq;
  doc["timestamp_ms"] = millis();
  doc["firmware_version"] = FIRMWARE_VERSION;
  doc["uptime_s"] = millis() / 1000UL;
  doc["device_status"] = "online";
  doc["total_sent"] = totalSent;
  doc["wifi_rssi_dbm"] = WiFi.RSSI();

  doc["accelerometer"]["x"] = round(mpu.accelXMs2 * 100.0) / 100.0;
  doc["accelerometer"]["y"] = round(mpu.accelYMs2 * 100.0) / 100.0;
  doc["accelerometer"]["z"] = round(mpu.accelZMs2 * 100.0) / 100.0;
  doc["gyroscope"]["x"] = round(mpu.gyroXDps * 100.0) / 100.0;
  doc["gyroscope"]["y"] = round(mpu.gyroYDps * 100.0) / 100.0;
  doc["gyroscope"]["z"] = round(mpu.gyroZDps * 100.0) / 100.0;
  doc["magnetic_field"]["x"] = round(mag.xUt * 10.0) / 10.0;
  doc["magnetic_field"]["y"] = round(mag.yUt * 10.0) / 10.0;
  doc["magnetic_field"]["z"] = round(mag.zUt * 10.0) / 10.0;

  doc["sensor_status"]["mpu6050"] = mpuReadOk ? "ok" : "unavailable";
  doc["sensor_status"]["magnetometer"] = magReadOk ? "ok" : "unavailable";
  doc["sensor_status"]["magnetometer_model"] = magModel;

  if (doc.overflowed()) {
    Serial.println("[telemetry] JSON document overflow; packet not sent");
    return false;
  }

  String payload;
  serializeJson(doc, payload);

  HTTPClient http;
  backendBegin(http, backendBase() + "/hardware/telemetry");
  backendAuth(http);
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(payload);
  bool ok = (code == 201 || code == 200);
  http.end();
  noteBackendResult(ok);
  return ok;
}

bool retryPendingAck() {
  if (pendingAckCommandId == 0) return true;

  StaticJsonDocument<128> ack;
  ack["device_id"] = DEVICE_ID;
  ack["command_id"] = pendingAckCommandId;
  String payload;
  serializeJson(ack, payload);

  HTTPClient http;
  backendBegin(http, backendBase() + "/hardware/command/ack");
  backendAuth(http);
  http.addHeader("Content-Type", "application/json");
  int code = http.POST(payload);
  http.end();
  bool ok = (code == 200 || code == 201);
  noteBackendResult(ok);
  if (ok) {
    Serial.printf("[ack] confirmed command %lu\n", pendingAckCommandId);
    pendingAckCommandId = 0;
  } else {
    Serial.printf("[ack] command %lu failed (HTTP %d); retrying\n", pendingAckCommandId, code);
  }
  return ok;
}

bool pollCommand() {
  HTTPClient http;
  backendBegin(http, backendBase() + "/hardware/command?device_id=" + DEVICE_ID);
  backendAuth(http);
  int code = http.GET();
  if (code != 200) {
    http.end();
    noteBackendResult(false);
    Serial.printf("[http] command poll failed (HTTP %d)\n", code);
    return false;
  }
  String body = http.getString();
  http.end();

  StaticJsonDocument<768> doc;
  DeserializationError err = deserializeJson(doc, body);
  if (err) {
    noteBackendResult(false);
    Serial.printf("[http] command JSON invalid: %s\n", err.c_str());
    return false;
  }

  noteBackendResult(true);
  if (backendPollRequired) {
    backendPollRequired = false;
    linkLost = false;
    Serial.println("[http] command poll restored; alert outputs enabled");
    if (!appliedCommand.isEmpty()) applyCommand(appliedCommand, appliedRiskTier);
  }

  unsigned long commandId = doc["commandId"] | 0UL;
  const char* command = doc["command"] | "";
  const char* riskTier = doc["riskTier"] | "";
  if (commandId == 0 || commandId == lastAppliedCommandId) {
    retryPendingAck();
    return true;
  }

  applyCommand(command, riskTier);
  lastAppliedCommandId = commandId;
  appliedCommand = command;
  appliedRiskTier = riskTier;
  pendingAckCommandId = commandId;
  Serial.printf("[cmd] applied %lu: %s\n", commandId, command);
  retryPendingAck();
  return true;
}

// ---------------------------------------------------------------------------
// Wi-Fi handling + connection-loss safety.
// ---------------------------------------------------------------------------

bool connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long start = millis();
  Serial.print("[wifi] connecting to ");
  Serial.println(WIFI_SSID);
  while (WiFi.status() != WL_CONNECTED && millis() - start < WIFI_CONNECT_TIMEOUT_MS) {
    delay(400);
    Serial.print(".");
  }
  if (WiFi.status() == WL_CONNECTED) {
    Serial.printf("\n[wifi] connected, IP %s\n", WiFi.localIP().toString().c_str());
    return true;
  }
  Serial.println("\n[wifi] FAILED — will keep retrying in loop()");
  return false;
}

void handleWifi() {
  if (WiFi.status() == WL_CONNECTED) {
    return;
  }
  if (!linkLost) {
    linkLost = true;
    backendPollRequired = true;
    backendFailureSinceMs = 0;
    // Connection loss safety: never leave the buzzer running without a live
    // risk link, and blink yellow to indicate "link lost".
    setActuators(false, false, false, false);
    Serial.println("[wifi] connection lost — actuators forced safe");
  }
}

// Yellow blink cadence for the "link lost" indicator.
void runLinkLostBlink(unsigned long now) {
  if (!linkLost) return;
  static unsigned long lastBlink = 0;
  static bool phase = false;
  if (now - lastBlink >= 500) {
    lastBlink = now;
    phase = !phase;
    digitalWrite(PIN_LED_YELLOW, phase ? HIGH : LOW);
  }
}

void attemptReconnect() {
  static unsigned long lastAttempt = 0;
  if (millis() - lastAttempt >= 5000) {
    lastAttempt = millis();
    WiFi.disconnect();
    connectWifi();
  }
}

// ---------------------------------------------------------------------------
// Setup / loop
// ---------------------------------------------------------------------------

void setup() {
  Serial.begin(115200);
  delay(200);
  Serial.println("\nOcean Sentinel ESP32 edge controller boot");

  // --- temporary I2C diagnostic ---
  pinMode(21, INPUT_PULLUP);
  pinMode(22, INPUT_PULLUP);
  delay(20);
  Serial.printf("[i2c-dbg] SDA(GPIO21)=%d SCL(GPIO22)=%d (1=idle high, 0=pulled low)\n", digitalRead(21), digitalRead(22));
  Wire.begin(21, 22);
  Wire.setClock(100000);
  Serial.print("[i2c-dbg] scan:");
  for (uint8_t a = 1; a < 127; a++) {
    Wire.beginTransmission(a);
    if (Wire.endTransmission() == 0) Serial.printf(" 0x%02X", a);
  }
  Serial.println(" (done)");
  for (int t = 0; t < 5; t++) {
    int w = i2cWriteByte(0x0D, 0x0A, 0x01);
    uint8_t dd[6] = {0};
    int n = i2cReadBytes(0x0D, 0x00, dd, 6);
    Serial.printf("[i2c-dbg] try%d: write=%d readn=%d %02X %02X %02X %02X %02X %02X\n", t, w, n, dd[0], dd[1], dd[2], dd[3], dd[4], dd[5]);
    delay(20);
  }
  uint8_t st = 0; int ns = i2cReadBytes(0x0D, 0x06, &st, 1);
  uint8_t id = 0; int ni = i2cReadBytes(0x0D, 0x0D, &id, 1);
  Serial.printf("[i2c-dbg] status(0x06) n=%d val=%02X | chipid(0x0D) n=%d val=%02X\n", ns, st, ni, id);

  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_LED_YELLOW, OUTPUT);
  pinMode(PIN_LED_RED, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  setActuators(false, false, false, false);  // safe default on boot

  runActuatorSelfTest();  // TEMPORARY diagnostic — see ACTUATOR_SELFTEST_ENABLED
  applyCommand("SAFE", "SAFE");
  setActuators(false, false, false, false);  // wait for a successful backend poll

  mpuOk = mpuBegin();
  Serial.printf("[mpu] %s\n", mpuOk ? "MPU-6050 OK" : "MPU-6050 unavailable");

  magOk = magBegin();
  Serial.printf("[mag] %s (%s)\n", magOk ? "magnetometer OK" : "magnetometer unavailable", magModel.c_str());

#ifdef USE_HTTPS
  backendTlsBegin();
#endif
  Serial.printf("[net] device=%s endpoint=%s auth=%s\n",
                DEVICE_ID, backendBase().c_str(),
                DEVICE_TOKEN[0] != '\0' ? "token" : "none");

  connectWifi();
}

void loop() {
  unsigned long now = millis();

  handleWifi();
  runLinkLostBlink(now);
  if (WiFi.status() != WL_CONNECTED) {
    attemptReconnect();
  } else if (!linkLost) {
    runAlertBlink(now);
  }

  // Telemetry tick: ALWAYS advance the sequence counter at the fixed interval,
  // regardless of Wi-Fi status.  This is critical for packet-loss detection:
  // when Wi-Fi drops, the backend stops receiving packets but the sequence
  // counter keeps advancing.  When Wi-Fi returns, the backend sees the gap
  // and calculates real packet loss from missing sequence numbers.
  if (now - lastTelemetryMs >= TELEMETRY_INTERVAL_MS) {
    lastTelemetryMs = now;
    sequence++;
    totalSent++;

    if (WiFi.status() == WL_CONNECTED) {
      if (!postTelemetry(sequence)) {
        Serial.println("[http] telemetry POST failed");
      }
    } else {
      Serial.printf("[wifi] seq %lu generated but Wi-Fi offline — packet will be lost\n", sequence);
    }
  }

  // Command polling requires Wi-Fi.
  if (WiFi.status() == WL_CONNECTED) {
    if (now - lastCommandPollMs >= COMMAND_POLL_INTERVAL_MS) {
      lastCommandPollMs = now;
      if (!pollCommand()) {
        // 404 = no command issued yet; network error = handleWifi will catch.
      }
    }
  }

  delay(10);  // small yield between iterations
}
