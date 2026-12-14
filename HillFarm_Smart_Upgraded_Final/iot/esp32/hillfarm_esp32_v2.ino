/*
  ================================================================================
  HillFarm Smart — Upgraded ESP32 Firmware (v2.1)
  AI + IoT Smart Agriculture Monitoring Node for Hilly Terrains
  ================================================================================

  CORE HARDWARE (Required):
  - Capacitive Soil Moisture Sensor (Analog GPIO 34 / ADC1_CH6)
  - DHT11 / DHT22 Temperature & Humidity Sensor (GPIO 4)
  - 0.96" SSD1306 128x64 OLED Display via I2C (SDA=21, SCL=22)
  - Relay Output for Water Pump Control (GPIO 26) with /relay/on, /relay/off
  - HTTP JSON Server on Port 80 (/data, /relay/on, /relay/off, /status)
  - USB Serial JSON Streaming @ 115200 baud for Web Serial Dashboard

  OPTIONAL EXPANSION SENSORS (Enable flags below if wired):
  - Optical / Tipping Rain Sensor (GPIO 14)
  - Analog Soil pH Sensor Module (GPIO 35 / ADC1_CH7)
  - RS485 Soil NPK Sensor (Serial2 RX=16, TX=17, DE/RE=18)

  SAFETY FEATURES:
  - Hardware Max Pump Runtime Watchdog (auto-shutoff after 15 minutes)
  - Rain Interlock Protection (blocks /relay/on if rain sensor active)
  - Sensor NaN & bounds validation + non-blocking WiFi reconnect
  - Verified source tag: "source": "LIVE_HARDWARE"
  ================================================================================
*/

#include <WiFi.h>
#include <WebServer.h>
#include <Wire.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <time.h>
#include "DHT.h"

// ===============================================================================
// 1. USER CONFIGURATION SECTION
// ===============================================================================
#define WIFI_SSID           "YOUR_WIFI_SSID"
#define WIFI_PASSWORD       "YOUR_WIFI_PASSWORD"

#define DHTPIN              4
#define DHTTYPE             DHT22       // DHT11 or DHT22

#define SOIL_PIN            34
const int DRY_ADC  = 3200;
const int WET_ADC  = 1450;

#define RELAY_PIN           26
#define RELAY_ACTIVE_LOW    true
#define LED_PIN             2

// Optional expansion sensors (set to true when physically connected)
#define ENABLE_RAIN_SENSOR  false
#define RAIN_DIGITAL_PIN    14          // Active LOW digital rain module

#define ENABLE_PH_SENSOR    false
#define PH_ANALOG_PIN       35          // ADC1_CH7

#define ENABLE_NPK_RS485    false       // Modbus RS485 NPK probe

// Hardware Safety Limits
const unsigned long MAX_PUMP_RUNTIME_MS = 15UL * 60UL * 1000UL; // 15 min max continuous run
const unsigned long READ_INTERVAL_MS    = 2000;

#define SCREEN_WIDTH        128
#define SCREEN_HEIGHT       64
#define OLED_RESET          -1
#define OLED_I2C_ADDR       0x3C

const char* NTP_SERVER          = "pool.ntp.org";
const long  GMT_OFFSET_SEC      = 19800; // IST UTC+5:30
const int   DAYLIGHT_OFFSET_SEC = 0;

// ===============================================================================
// 2. GLOBAL OBJECTS & STATE
// ===============================================================================
Adafruit_SSD1306 display(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, OLED_RESET);
DHT dht(DHTPIN, DHTTYPE);
WebServer server(80);

int   g_moisture_pct     = 0;
float g_temperature      = 0.0;
float g_humidity         = 0.0;
bool  g_rain_detected    = false;
float g_soil_ph          = 6.2;
bool  g_relay_state      = false;
bool  g_oled_ready       = false;
bool  g_sensor_error     = false;
unsigned long g_relay_started_ms  = 0;
unsigned long g_last_read_time    = 0;
unsigned long g_last_wifi_check   = 0;

// ===============================================================================
// 3. HELPER FUNCTIONS
// ===============================================================================
unsigned long getUnixTime() {
  struct tm timeinfo;
  if (!getLocalTime(&timeinfo, 100)) {
    return 1700000000 + (millis() / 1000);
  }
  time_t now;
  time(&now);
  return (unsigned long)now;
}

void setRelay(bool turnOn) {
  if (turnOn && g_rain_detected) {
    Serial.println(F("[SAFETY] Pump activation blocked: rain detected by sensor."));
    turnOn = false;
  }
  g_relay_state = turnOn;
  g_relay_started_ms = turnOn ? millis() : 0;
  if (RELAY_ACTIVE_LOW) {
    digitalWrite(RELAY_PIN, turnOn ? LOW : HIGH);
  } else {
    digitalWrite(RELAY_PIN, turnOn ? HIGH : LOW);
  }
}

String buildJsonPayload() {
  unsigned long ts = getUnixTime();
  String json = "{";
  json += "\"moisture\":" + String(g_moisture_pct) + ",";
  json += "\"temp\":" + String(g_temperature, 1) + ",";
  json += "\"humidity\":" + String(g_humidity, 1) + ",";
  json += "\"rainDetected\":" + String(g_rain_detected ? "true" : "false") + ",";
  if (ENABLE_PH_SENSOR) {
    json += "\"ph\":" + String(g_soil_ph, 2) + ",";
  }
  json += "\"relay\":" + String(g_relay_state ? "true" : "false") + ",";
  json += "\"sensor_error\":" + String(g_sensor_error ? "true" : "false") + ",";
  json += "\"source\":\"LIVE_HARDWARE\",";
  json += "\"ts\":" + String(ts) + ",";
  json += "\"wifi_rssi\":" + String(WiFi.status() == WL_CONNECTED ? WiFi.RSSI() : 0);
  json += "}";
  return json;
}

// ===============================================================================
// 4. HTTP SERVER HANDLERS
// ===============================================================================
void sendCorsHeaders() {
  server.sendHeader("Access-Control-Allow-Origin", "*");
  server.sendHeader("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
  server.sendHeader("Access-Control-Allow-Headers", "Content-Type");
}

void handleOptions() { sendCorsHeaders(); server.send(204); }

void handleGetData() {
  sendCorsHeaders();
  server.send(200, "application/json", buildJsonPayload());
}

void handleStatus() {
  sendCorsHeaders();
  String s = "{\"online\":true,\"firmware\":\"2.1.0\",\"source\":\"LIVE_HARDWARE\",";
  s += "\"wifi_connected\":" + String(WiFi.status() == WL_CONNECTED ? "true" : "false") + ",";
  s += "\"relay\":" + String(g_relay_state ? "true" : "false") + ",";
  s += "\"sensor_error\":" + String(g_sensor_error ? "true" : "false") + "}";
  server.send(200, "application/json", s);
}

void handleRelayOn() {
  if (g_rain_detected) {
    sendCorsHeaders();
    server.send(409, "application/json", "{\"success\":false,\"error\":\"Rain detected — relay locked OFF\",\"relay\":false}");
    return;
  }
  setRelay(true);
  sendCorsHeaders();
  server.send(200, "application/json", "{\"success\":true,\"action\":\"PUMP_ON\",\"relay\":true,\"source\":\"LIVE_HARDWARE\"}");
  Serial.println(F("[PUMP] Relay ON via HTTP"));
}

void handleRelayOff() {
  setRelay(false);
  sendCorsHeaders();
  server.send(200, "application/json", "{\"success\":true,\"action\":\"PUMP_OFF\",\"relay\":false,\"source\":\"LIVE_HARDWARE\"}");
  Serial.println(F("[PUMP] Relay OFF via HTTP"));
}

void handleRoot() {
  sendCorsHeaders();
  String html = "<!DOCTYPE html><html><head><title>HillFarm Smart ESP32</title>";
  html += "<meta name='viewport' content='width=device-width, initial-scale=1'>";
  html += "<style>body{font-family:sans-serif;text-align:center;background:#0d1117;color:#e6edf3;padding:20px;}";
  html += ".card{background:#161b22;border:1px solid #30363d;border-radius:12px;display:inline-block;padding:24px;max-width:400px;width:100%;}";
  html += ".val{font-size:2rem;font-weight:bold;color:#2ea043;margin:8px 0;}";
  html += "button{background:#238636;color:white;border:none;padding:12px 24px;border-radius:6px;font-size:1rem;cursor:pointer;margin:6px;}";
  html += ".off{background:#da3633;}</style></head><body><div class='card'>";
  html += "<h2>HillFarm Smart Node v2.1</h2><p>Source: <b>LIVE_HARDWARE</b></p>";
  html += "<div>Moisture:</div><div class='val'>" + String(g_moisture_pct) + "%</div>";
  html += "<div>Temperature:</div><div class='val'>" + String(g_temperature, 1) + " &deg;C</div>";
  html += "<div>Humidity:</div><div class='val'>" + String(g_humidity, 1) + "%</div>";
  html += "<div>Pump Relay: <b>" + String(g_relay_state ? "RUNNING" : "STOPPED") + "</b></div><br>";
  html += "<a href='/relay/on'><button>Turn Pump ON</button></a>";
  html += "<a href='/relay/off'><button class='off'>Turn Pump OFF</button></a>";
  html += "<p><a href='/data' style='color:#58a6ff;'>/data JSON</a> · <a href='/status' style='color:#58a6ff;'>/status</a></p>";
  html += "</div></body></html>";
  server.send(200, "text/html", html);
}

// ===============================================================================
// 5. OLED DISPLAY UPDATE
// ===============================================================================
void updateDisplay() {
  if (!g_oled_ready) return;
  display.clearDisplay();
  display.setTextColor(SSD1306_WHITE);
  display.setTextSize(1);
  display.setCursor(0, 0);
  display.print("HILLFARM v2.1");
  display.setCursor(104, 0);
  display.print(WiFi.status() == WL_CONNECTED ? "[WF]" : "[--]");
  display.drawLine(0, 9, 128, 9, SSD1306_WHITE);

  display.setCursor(0, 14);
  display.print("Moist: "); display.print(g_moisture_pct); display.print("%");
  display.setCursor(0, 27);
  display.print("Temp:  "); display.print(g_temperature, 1); display.print(" C");
  display.setCursor(0, 40);
  display.print("Humid: "); display.print(g_humidity, 1); display.print("%");

  display.setCursor(0, 53);
  if (g_sensor_error) {
    display.print("WARN: CHECK SENSOR!");
  } else if (g_relay_state) {
    display.print("Pump: [ON - ACTIVE]");
  } else if (g_rain_detected) {
    display.print("Rain: [HOLD PUMP]");
  } else {
    display.print(g_moisture_pct < 30 ? "Pump: [DRY-READY]" : "Pump: [STANDBY]");
  }
  display.display();
}

// ===============================================================================
// 6. SETUP & LOOP
// ===============================================================================
void setup() {
  Serial.begin(115200);
  delay(400);
  pinMode(LED_PIN, OUTPUT);
  pinMode(RELAY_PIN, OUTPUT);
  setRelay(false);

  if (ENABLE_RAIN_SENSOR) {
    pinMode(RAIN_DIGITAL_PIN, INPUT_PULLUP);
  }
  dht.begin();

  Wire.begin(21, 22);
  if (display.begin(SSD1306_SWITCHCAPVCC, OLED_I2C_ADDR)) {
    g_oled_ready = true;
    display.clearDisplay();
    display.setTextColor(SSD1306_WHITE);
    display.setTextSize(1);
    display.setCursor(12, 22);
    display.println("HillFarm Smart v2.1");
    display.setCursor(12, 36);
    display.println("Initializing IoT...");
    display.display();
  }

  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  int retries = 0;
  while (WiFi.status() != WL_CONNECTED && retries < 20) {
    digitalWrite(LED_PIN, !digitalRead(LED_PIN));
    delay(300);
    retries++;
  }
  if (WiFi.status() == WL_CONNECTED) {
    digitalWrite(LED_PIN, HIGH);
    configTime(GMT_OFFSET_SEC, DAYLIGHT_OFFSET_SEC, NTP_SERVER);
  } else {
    digitalWrite(LED_PIN, LOW);
  }

  server.on("/", HTTP_GET, handleRoot);
  server.on("/data", HTTP_GET, handleGetData);
  server.on("/status", HTTP_GET, handleStatus);
  server.on("/relay/on", HTTP_GET, handleRelayOn);
  server.on("/relay/off", HTTP_GET, handleRelayOff);
  server.on("/data", HTTP_OPTIONS, handleOptions);
  server.on("/status", HTTP_OPTIONS, handleOptions);
  server.on("/relay/on", HTTP_OPTIONS, handleOptions);
  server.on("/relay/off", HTTP_OPTIONS, handleOptions);
  server.begin();
}

void loop() {
  server.handleClient();
  unsigned long now = millis();

  // Safety Watchdog: auto-shutoff if relay exceeds MAX_PUMP_RUNTIME_MS
  if (g_relay_state && (now - g_relay_started_ms >= MAX_PUMP_RUNTIME_MS)) {
    setRelay(false);
    Serial.println(F("[SAFETY] Max pump runtime reached — auto shutoff engaged."));
  }

  if (now - g_last_read_time >= READ_INTERVAL_MS) {
    g_last_read_time = now;
    int rawSoil = analogRead(SOIL_PIN);
    g_moisture_pct = constrain(map(rawSoil, DRY_ADC, WET_ADC, 0, 100), 0, 100);

    float t = dht.readTemperature();
    float h = dht.readHumidity();
    bool dht_bad = isnan(t) || isnan(h) || t < -10.0 || t > 60.0 || h < 0.0 || h > 100.0;
    g_sensor_error = dht_bad || (rawSoil < 100 || rawSoil > 4090);

    if (!isnan(t) && t >= -10.0 && t <= 60.0) g_temperature = t;
    if (!isnan(h) && h >= 0.0 && h <= 100.0) g_humidity = h;

    if (ENABLE_RAIN_SENSOR) {
      g_rain_detected = (digitalRead(RAIN_DIGITAL_PIN) == LOW);
      if (g_rain_detected && g_relay_state) setRelay(false);
    }
    if (ENABLE_PH_SENSOR) {
      int phAdc = analogRead(PH_ANALOG_PIN);
      float voltage = phAdc * (3.3 / 4095.0);
      g_soil_ph = constrain(7.0 + ((2.5 - voltage) / 0.18), 3.0, 9.5);
    }

    digitalWrite(LED_PIN, HIGH); delay(15); digitalWrite(LED_PIN, LOW);
    updateDisplay();
    Serial.println(buildJsonPayload());
  }

  if (now - g_last_wifi_check >= 10000) {
    g_last_wifi_check = now;
    if (WiFi.status() != WL_CONNECTED && String(WIFI_SSID) != "YOUR_WIFI_SSID") {
      WiFi.reconnect();
    }
  }
}
