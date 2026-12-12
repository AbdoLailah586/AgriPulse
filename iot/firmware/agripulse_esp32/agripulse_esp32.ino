/*
 * AgriPulse Edge Controller Firmware (ESP32 DevKit V1 — 30/38-Pin)
 * ================================================================
 * Streams live Track A (Pump Predictive Maintenance) + Track B (Field Climate/Soil)
 * telemetry every 5 seconds to the AgriPulse Railway Cloud Unified Gateway:
 *   POST https://agripulse-production-b71c44e1.up.railway.app/api/v1/telemetry/ingest
 *
 * Verified Hardware Pinout & Substitutions:
 *   - I2C Bus (GPIO 21 SDA, GPIO 22 SCL, 3.3V logic):
 *       * ADS1115 (0x48, ADDR -> GND)
 *           - A0: ACS712 20A Current Sensor (VCC = 5V, 100 mV/A -> sensor_05)
 *           - A1: Resistive Soil Moisture FC-28/YL-69 A0 (VCC = 3.3V -> soil_moisture_pct)
 *           - A2: Raindrop Module AO (VCC = 3.3V -> is_raining)
 *       * ADXL345 #1 (0x53, SDO -> GND): Motor DE Bearing Vibration -> sensor_00
 *       * ADXL345 #2 (0x1D, SDO -> 3.3V): Coupling Guard Vibration -> sensor_13
 *   - 1-Wire (GPIO 4 + MANDATORY 4.7k pull-up to 3.3V): DS18B20 -> sensor_40
 *   - Digital (GPIO 32): DHT22 Air Temp & Humidity -> air_temp_c, air_humidity_pct
 *   - Interrupt (GPIO 34 via 10k:10k divider from 5V): YF-S401 Flow Meter -> sensor_28
 *       * Calibration: F = 98 * Q (5,880 pulses/L) -> L/min = pulses_per_sec / 98.0
 */

#include <Arduino.h>
#include <Wire.h>
#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <math.h>

#include <Adafruit_ADS1X15.h>
#include <Adafruit_Sensor.h>
#include <Adafruit_ADXL345_U.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include <DHT.h>
#include <ArduinoJson.h>

// ===================== USER CONFIGURATION =====================
const char* WIFI_SSID     = "3bdo";
const char* WIFI_PASSWORD = "not abdo";

const char* TELEMETRY_URL = "https://agripulse-production-b71c44e1.up.railway.app/api/v1/telemetry/ingest";
const char* PUMP_ID       = "P-04";
const char* SAMPLE_MODE   = "prototype";

const unsigned long PUBLISH_INTERVAL_MS = 5000UL;
const unsigned long SERIAL_PRINT_MS     = 2000UL;

// ===================== PIN DEFINITIONS ========================
#define PIN_I2C_SDA    21
#define PIN_I2C_SCL    22
#define PIN_DS18B20    4     // Requires 4.7k pull-up resistor to 3.3V
#define PIN_DHT22      32
#define PIN_FLOW_YFS401 34   // Input-only; must go through 10k:10k voltage divider!

#define DHTTYPE DHT22

// ===================== CALIBRATION CONSTANTS ==================
// ACS712 20A powered at 5.0V: sensitivity ~0.100 V/A around ~2.50V zero-current point
constexpr float ACS712_SENSITIVITY_V_PER_A = 0.100f;
constexpr float FLOW_YFS401_PULSES_PER_HZ  = 98.0f;  // Standard YF-S401: F(Hz) = 98 * Q(L/min)

// Resistive Soil (3.3V powered): high voltage when dry, lower voltage when wet
constexpr float SOIL_DRY_VOLTS  = 3.10f;
constexpr float SOIL_WET_VOLTS  = 0.90f;

// Raindrop (3.3V powered): drops below threshold when water bridges the plate
constexpr float RAIN_THRESHOLD_VOLTS = 2.30f;

// ===================== HARDWARE OBJECTS =======================
Adafruit_ADS1115 ads;
Adafruit_ADXL345_Unified adxlMotor    = Adafruit_ADXL345_Unified(101);
Adafruit_ADXL345_Unified adxlCoupling = Adafruit_ADXL345_Unified(102);

OneWire oneWire(PIN_DS18B20);
DallasTemperature tempSensors(&oneWire);
DHT dht(PIN_DHT22, DHTTYPE);

// Presence flags (allow graceful degradation during bench testing)
bool hasADS   = false;
bool hasADXL1 = false;
bool hasADXL2 = false;
bool hasDS    = false;

// Zero-current calibration midpoint
float acsZeroVolts = 2.50f;

// Last valid slow sensor caches (0.0 until physically read — no fake defaults)
float lastMotorTempC = 0.0f;
float lastAirTempC   = 0.0f;
float lastAirHumid   = 0.0f;

// Flow interrupt counter
volatile uint32_t flowPulseCount = 0;
unsigned long lastFlowMeasureMs  = 0;
float currentFlowLpm             = 0.0f;

unsigned long lastSerialMs       = 0;
unsigned long lastPublishMs      = 0;
unsigned long lastWifiAttemptMs  = 0;

void IRAM_ATTR onFlowPulse() {
  flowPulseCount++;
}

// Compute dynamic vibration RMS around the mean (removes gravity DC component)
float sampleVibrationRMS(Adafruit_ADXL345_Unified& accel, bool available, float fallbackVal) {
  if (!available) return fallbackVal;

  constexpr int N = 40;
  float mags[N];
  float meanMag = 0.0f;

  for (int i = 0; i < N; i++) {
    sensors_event_t ev;
    accel.getEvent(&ev);
    float m = sqrtf(
      ev.acceleration.x * ev.acceleration.x +
      ev.acceleration.y * ev.acceleration.y +
      ev.acceleration.z * ev.acceleration.z
    );
    mags[i] = m;
    meanMag += m;
    delay(4);
  }
  meanMag /= static_cast<float>(N);

  float sumSq = 0.0f;
  for (int i = 0; i < N; i++) {
    float ac = mags[i] - meanMag;
    sumSq += ac * ac;
  }
  float rms = sqrtf(sumSq / static_cast<float>(N));
  return (rms < 0.002f) ? 0.0f : rms;
}

float calibrateACSZero() {
  if (!hasADS) return 2.50f;
  double sumV = 0.0;
  constexpr int SAMPLES = 60;
  for (int i = 0; i < SAMPLES; i++) {
    int16_t raw = ads.readADC_SingleEnded(0);
    sumV += ads.computeVolts(raw);
    delay(5);
  }
  float avg = static_cast<float>(sumV / SAMPLES);
  // Sanity bounds so disconnected/unpowered 5V rail falls back cleanly to 2.50V
  if (avg < 1.80f || avg > 3.20f) {
    return 2.50f;
  }
  return avg;
}

void ensureWiFiConnected(bool initialBoot = false) {
  if (String(WIFI_SSID) == "YOUR_WIFI_SSID") return;
  if (WiFi.status() == WL_CONNECTED) return;

  unsigned long now = millis();
  if (!initialBoot && lastWifiAttemptMs != 0 && (now - lastWifiAttemptMs) < 20000UL) {
    return;  // Avoid blocking sensor Serial loop while mobile hotspot is off
  }
  lastWifiAttemptMs = now;

  WiFi.mode(WIFI_STA);
  WiFi.disconnect(false);
  delay(80);

  Serial.printf("[WiFi] Connecting to \"%s\"", WIFI_SSID);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);

  unsigned long timeoutMs = initialBoot ? 9000UL : 6000UL;
  unsigned long startAttempt = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - startAttempt < timeoutMs) {
    delay(350);
    Serial.print(".");
  }
  Serial.println();
  if (WiFi.status() == WL_CONNECTED) {
    Serial.print("[WiFi] Connected! IP: ");
    Serial.println(WiFi.localIP());
  } else {
    Serial.printf("[WiFi] Could not connect to \"%s\" (status=%d). Scanning 2.4GHz networks...\n",
                  WIFI_SSID, (int)WiFi.status());
    int n = WiFi.scanNetworks();
    if (n <= 0) {
      Serial.println("[WiFi] Scan found 0 2.4GHz networks (ESP32 does NOT support 5GHz!).");
    } else {
      for (int i = 0; i < min(n, 8); i++) {
        Serial.printf("   [%d] \"%s\" (RSSI %d dBm, ch %d)\n",
                      i + 1, WiFi.SSID(i).c_str(), WiFi.RSSI(i), WiFi.channel(i));
      }
    }
    WiFi.scanDelete();
  }
}

void setup() {
  Serial.begin(115200);
  delay(800);
  Serial.println("\n================================================");
  Serial.println("  AgriPulse ESP32 Edge Controller Initializing");
  Serial.println("================================================");

  // I2C Init
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);

  // 1. ADS1115 (0x48)
  if (ads.begin(0x48, &Wire)) {
    ads.setGain(GAIN_ONE);  // +/- 4.096V range (safe with VDD = 3.3V signals)
    hasADS = true;
    Serial.println("[OK] ADS1115 detected at 0x48 (GAIN_ONE +/-4.096V)");
    acsZeroVolts = calibrateACSZero();
    Serial.printf("     ACS712 zero-current midpoint calibrated: %.4f V\n", acsZeroVolts);
  } else {
    Serial.println("[WARN] ADS1115 NOT found at 0x48!");
  }

  // 2. ADXL345 #1 (0x53 -> SDO to GND)
  if (adxlMotor.begin(0x53)) {
    adxlMotor.setRange(ADXL345_RANGE_4_G);
    adxlMotor.setDataRate(ADXL345_DATARATE_200_HZ);
    hasADXL1 = true;
    Serial.println("[OK] ADXL345 #1 (Motor Bearing) detected at 0x53");
  } else {
    Serial.println("[WARN] ADXL345 #1 NOT found at 0x53!");
  }

  // 3. ADXL345 #2 (0x1D -> SDO to 3.3V) — optional if temporarily bypassed
  if (adxlCoupling.begin(0x1D)) {
    adxlCoupling.setRange(ADXL345_RANGE_4_G);
    adxlCoupling.setDataRate(ADXL345_DATARATE_200_HZ);
    hasADXL2 = true;
    Serial.println("[OK] ADXL345 #2 (Coupling Guard) detected at 0x1D");
  } else {
    Serial.println("[INFO] ADXL345 #2 not attached at 0x1D (deferred)");
  }

  // 4. DS18B20 (GPIO 4 + 4.7k pull-up) — optional if temporarily bypassed
  tempSensors.begin();
  if (tempSensors.getDeviceCount() > 0) {
    hasDS = true;
    Serial.printf("[OK] DS18B20 detected on GPIO %d (count=%d)\n", PIN_DS18B20, tempSensors.getDeviceCount());
  } else {
    Serial.printf("[INFO] DS18B20 not attached on GPIO %d (deferred)\n", PIN_DS18B20);
  }

  // 5. DHT22 (GPIO 32)
  dht.begin();
  Serial.printf("[OK] DHT22 initialized on GPIO %d\n", PIN_DHT22);

  // 6. YF-S401 Flow Interrupt (GPIO 34)
  pinMode(PIN_FLOW_YFS401, INPUT);  // GPIO 34 is input-only without internal pull-up
  attachInterrupt(digitalPinToInterrupt(PIN_FLOW_YFS401), onFlowPulse, FALLING);
  lastFlowMeasureMs = millis();
  Serial.printf("[OK] YF-S401 Flow Interrupt ready on GPIO %d (divider 10k:10k)\n", PIN_FLOW_YFS401);

  ensureWiFiConnected(true);
}

void loop() {
  unsigned long now = millis();

  // Compute YF-S401 flow rate cleanly every >= 1s
  unsigned long flowElapsed = now - lastFlowMeasureMs;
  if (flowElapsed >= 1000UL) {
    noInterrupts();
    uint32_t pulses = flowPulseCount;
    flowPulseCount = 0;
    interrupts();

    float hz = (static_cast<float>(pulses) * 1000.0f) / static_cast<float>(flowElapsed);
    currentFlowLpm = hz / FLOW_YFS401_PULSES_PER_HZ;
    lastFlowMeasureMs = now;
  }

  if (now - lastSerialMs < SERIAL_PRINT_MS && now - lastPublishMs < PUBLISH_INTERVAL_MS) {
    delay(20);
    return;
  }

  // --- Read ADS1115 Analog Channels (Current, Resistive Soil, Raindrop) ---
  float vA0 = acsZeroVolts, vA1 = SOIL_DRY_VOLTS, vA2 = 3.20f;
  float motorCurrentA = 0.0f;
  float soilPct       = 0.0f;
  bool  isRaining     = false;

  if (hasADS) {
    vA0 = ads.computeVolts(ads.readADC_SingleEnded(0));
    vA1 = ads.computeVolts(ads.readADC_SingleEnded(1));
    vA2 = ads.computeVolts(ads.readADC_SingleEnded(2));

    // ACS712 20A DC current (if 5V rail is off, vA0 drops near 0V -> guard)
    if (vA0 > 1.20f) {
      float rawAmps = fabsf(vA0 - acsZeroVolts) / ACS712_SENSITIVITY_V_PER_A;
      motorCurrentA = (rawAmps < 0.04f) ? 0.0f : rawAmps;
    }

    // Resistive Soil (inverted: higher voltage = drier soil)
    float norm = (SOIL_DRY_VOLTS - vA1) / (SOIL_DRY_VOLTS - SOIL_WET_VOLTS);
    soilPct = constrain(norm * 100.0f, 0.0f, 100.0f);

    // Raindrop AO
    isRaining = (vA2 < RAIN_THRESHOLD_VOLTS);
  }

  // --- Read ADXL345 Vibration RMS ---
  float vibMotorRMS    = sampleVibrationRMS(adxlMotor,    hasADXL1, 0.0f);
  float vibCouplingRMS = sampleVibrationRMS(adxlCoupling, hasADXL2, 0.0f);

  // --- Read DS18B20 Motor Bearing Temp ---
  if (hasDS) {
    tempSensors.requestTemperatures();
    float tC = tempSensors.getTempCByIndex(0);
    if (tC != DEVICE_DISCONNECTED_C && tC > -50.0f && tC < 125.0f) {
      lastMotorTempC = tC;
    }
  }

  // --- Read DHT22 Air Temp & Humidity ---
  float dTemp = dht.readTemperature();
  float dHum  = dht.readHumidity();
  if (!isnan(dTemp)) lastAirTempC = dTemp;
  if (!isnan(dHum))  lastAirHumid = dHum;

  // --- Serial Monitor Print ---
  if (now - lastSerialMs >= SERIAL_PRINT_MS) {
    lastSerialMs = now;
    Serial.println("------------------------------------------------");
    Serial.printf("Vibration  | Motor(0x53)=%.3f  Coupling(0x1D)=%.3f m/s2 RMS\n", vibMotorRMS, vibCouplingRMS);
    Serial.printf("Hydraulics | Current=%.2f A (A0=%.3fV) | Flow=%.2f L/min\n", motorCurrentA, vA0, currentFlowLpm);
    Serial.printf("Bearing    | DS18B20=%.2f C\n", lastMotorTempC);
    Serial.printf("Field Env  | Soil=%.1f%% (A1=%.3fV) | Rain=%s (A2=%.3fV) | DHT22=%.1fC / %.1f%%\n",
                  soilPct, vA1, isRaining ? "YES" : "NO", vA2, lastAirTempC, lastAirHumid);
  }

  // --- Publish JSON to AgriPulse Railway Backend ---
  if (now - lastPublishMs >= PUBLISH_INTERVAL_MS) {
    lastPublishMs = now;

    if (String(WIFI_SSID) != "YOUR_WIFI_SSID") {
      ensureWiFiConnected();
      if (WiFi.status() == WL_CONNECTED) {
        JsonDocument doc;
        doc["pump_id"]          = PUMP_ID;
        doc["device_id"]        = WiFi.macAddress();
        doc["mode"]             = SAMPLE_MODE;
        doc["firmware_version"] = "v3.1.0-esp32-live";
        doc["rssi"]             = WiFi.RSSI();

        JsonObject readings = doc["readings"].to<JsonObject>();
        readings["sensor_00"]         = vibMotorRMS;
        readings["sensor_04"]         = 2500.0;
        readings["sensor_05"]         = motorCurrentA;
        readings["sensor_11"]         = motorCurrentA;
        readings["sensor_13"]         = vibCouplingRMS;
        readings["sensor_28"]         = currentFlowLpm;
        readings["sensor_40"]         = lastMotorTempC;
        readings["soil_moisture_pct"] = soilPct;
        readings["air_temp_c"]        = lastAirTempC;
        readings["air_humidity_pct"]  = lastAirHumid;
        readings["is_raining"]        = isRaining;

        String jsonBody;
        serializeJson(doc, jsonBody);

        WiFiClientSecure client;
        client.setInsecure();
        HTTPClient http;
        if (http.begin(client, TELEMETRY_URL)) {
          http.addHeader("Content-Type", "application/json");
          int httpCode = http.POST(jsonBody);
          if (httpCode > 0) {
            String resp = http.getString();
            Serial.printf("[CLOUD] POST /api/v1/telemetry/ingest -> HTTP %d | %s\n",
                          httpCode, resp.substring(0, 140).c_str());
          } else {
            Serial.printf("[CLOUD] HTTP POST error: %s\n", http.errorToString(httpCode).c_str());
          }
          http.end();
        }
      }
    }
  }
}
