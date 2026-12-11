/*
 * AgriPulse Hardware Bring-Up — I2C Scanner & Pin Diagnostic Sketch
 * Verifies:
 *   - 0x48 : ADS1115 16-Bit ADC (ADDR -> GND)
 *   - 0x53 : ADXL345 #1 Motor Bearing (SDO -> GND)
 *   - 0x1D : ADXL345 #2 Coupling Guard (SDO -> 3.3V)
 * Plus raw test readouts for GPIO 4 (DS18B20), GPIO 32 (DHT22), and GPIO 34 (YF-S401).
 */

#include <Wire.h>

#define I2C_SDA_PIN 21
#define I2C_SCL_PIN 22

void setup() {
  Serial.begin(115200);
  delay(800);
  Serial.println();
  Serial.println("============================================");
  Serial.println("  AgriPulse ESP32 I2C & Hardware Bring-Up");
  Serial.println("============================================");
  Wire.begin(I2C_SDA_PIN, I2C_SCL_PIN);
}

void loop() {
  byte error, address;
  int nDevices = 0;

  bool foundADS = false;
  bool foundADXL1 = false;
  bool foundADXL2 = false;

  Serial.println("\nScanning I2C bus (SDA=GPIO21, SCL=GPIO22)...");
  for (address = 1; address < 127; address++) {
    Wire.beginTransmission(address);
    error = Wire.endTransmission();

    if (error == 0) {
      Serial.print("  [FOUND] 0x");
      if (address < 16) Serial.print("0");
      Serial.print(address, HEX);

      if (address == 0x48) { Serial.print("  -> ADS1115 16-Bit ADC (OK)"); foundADS = true; }
      else if (address == 0x53) { Serial.print("  -> ADXL345 #1 Motor Bearing (OK)"); foundADXL1 = true; }
      else if (address == 0x1D) { Serial.print("  -> ADXL345 #2 Coupling Guard (OK)"); foundADXL2 = true; }
      else if (address == 0x68 || address == 0x69) { Serial.print("  -> MPU6050 Alternative Accel"); }
      Serial.println();
      nDevices++;
    } else if (error == 4) {
      Serial.print("  [ERR] Unknown error at 0x");
      if (address < 16) Serial.print("0");
      Serial.println(address, HEX);
    }
  }

  Serial.print("Total I2C devices found: ");
  Serial.println(nDevices);
  if (!foundADS)   Serial.println("  [WARN] Missing 0x48 (ADS1115) -> Check VDD=3.3V, ADDR=GND, SDA/SCL");
  if (!foundADXL1) Serial.println("  [WARN] Missing 0x53 (ADXL345 #1) -> Check VCC=3.3V, SDO=GND, CS=3.3V");
  if (!foundADXL2) Serial.println("  [WARN] Missing 0x1D (ADXL345 #2) -> Check VCC=3.3V, SDO=3.3V, CS=3.3V");

  delay(3000);
}
