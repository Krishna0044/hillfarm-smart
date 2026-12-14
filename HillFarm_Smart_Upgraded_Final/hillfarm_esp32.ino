/*
  HillFarm Smart - ESP32 Firmware
  Components:
  - Capacitive Soil Moisture Sensor (Analog pin GPIO 34)
  - DHT11 / DHT22 Temp & Humidity Sensor (GPIO 4)
  - 0.96" I2C OLED Display SSD1306 (SDA: GPIO 21, SCL: GPIO 22)
  - USB Serial JSON Output @ 115200 baud (Web Serial API compatible)
  - Optional WiFi Server for wireless JSON streaming
*/

#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include "DHT.h"

// Set to 1 if you want to stream data wirelessly over WiFi, 0 for USB serial only
#define ENABLE_WIFI 0

#if ENABLE_WIFI
#include <WiFi.h>
#include <WebServer.h>
const char* ssid = "YOUR_WIFI_SSID";
const char* password = "YOUR_WIFI_PASSWORD";
WebServer server(80);
#endif

// OLED Configuration
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);

// DHT Sensor Configuration
#define DHTPIN 4
#define DHTTYPE DHT11   // Change to DHT22 if using white sensor
DHT dht(DHTPIN, DHTTYPE);

// Soil Moisture Sensor Configuration
#define SOIL_PIN 34     // ESP32 ADC pin (e.g., GPIO 34 or 35)

// Calibration values: calibrate in air (dry) vs cup of water (wet)
const int DRY_ADC = 3200;  // Raw value in dry air
const int WET_ADC = 1450;  // Raw value in water

// Global readings
int moisturePercent = 0;
float temperature = 0.0;
float humidity = 0.0;

#if ENABLE_WIFI
void handleDataEndpoint() {
  String json = "{";
  json += "\"moisture\":" + String(moisturePercent) + ",";
  json += "\"temp\":" + String(temperature, 1) + ",";
  json += "\"humidity\":" + String(humidity, 1);
  json += "}";
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.send(200, "application/json", json);
}
#endif

void setup() {
  Serial.begin(115200);
  dht.begin();

  // Initialize OLED
  if (!display.begin(SSD1306_SWITCHCAPVCC, 0x3C)) {
    Serial.println(F("[ERR] SSD1306 display allocation failed"));
  } else {
    display.clearDisplay();
    display.setTextColor(SSD1306_WHITE);
    display.setTextSize(1);
    display.setCursor(12, 18);
    display.println("HillFarm Smart");
    display.setCursor(12, 35);
    display.println("Hardware Init...");
    display.display();
    delay(1500);
  }

#if ENABLE_WIFI
  WiFi.begin(ssid, password);
  Serial.print("Connecting to WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }
  Serial.println("\nWiFi connected! IP address: ");
  Serial.println(WiFi.localIP());
  server.on("/data", handleDataEndpoint);
  server.begin();
#endif
}

void loop() {
#if ENABLE_WIFI
  server.handleClient();
#endif

  static unsigned long lastSensorRead = 0;
  if (millis() - lastSensorRead >= 2000) {
    lastSensorRead = millis();

    // 1. Read Soil Moisture & calculate %
    int rawSoil = analogRead(SOIL_PIN);
    moisturePercent = map(rawSoil, DRY_ADC, WET_ADC, 0, 100);
    moisturePercent = constrain(moisturePercent, 0, 100);

    // 2. Read Temperature and Humidity
    float t = dht.readTemperature();
    float h = dht.readHumidity();
    if (!isnan(t)) temperature = t;
    if (!isnan(h)) humidity = h;

    // 3. Update OLED Display
    display.clearDisplay();
    display.setTextSize(1);
    display.setCursor(0, 0);
    display.print("HILLFARM MONITOR");
    display.drawLine(0, 10, 128, 10, SSD1306_WHITE);

    display.setCursor(0, 16);
    display.print("Soil Moisture: ");
    display.print(moisturePercent);
    display.print("%");

    display.setCursor(0, 30);
    display.print("Air Temp:      ");
    display.print(temperature, 1);
    display.print(" C");

    display.setCursor(0, 44);
    display.print("Humidity:      ");
    display.print(humidity, 1);
    display.print("%");

    display.setCursor(0, 56);
    if (moisturePercent < 25) {
      display.print("Status: [DRY - IRRIGATE]");
    } else if (moisturePercent > 60) {
      display.print("Status: [MOIST - DRAIN]");
    } else {
      display.print("Status: [OPTIMAL]");
    }
    display.display();

    // 4. Output JSON over USB Serial for Web Dashboard
    Serial.print("{\"moisture\":");
    Serial.print(moisturePercent);
    Serial.print(",\"temp\":");
    Serial.print(temperature, 1);
    Serial.print(",\"humidity\":");
    Serial.print(humidity, 1);
    Serial.println("}");
  }
}
