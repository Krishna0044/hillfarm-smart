# HillFarm Smart — Hardware Setup & Wiring Guide (ESP32 v2.1)

## 1. Required & Optional Hardware Components

| Component | Purpose | Interface | Status |
|---|---|---|---|
| **ESP32-WROOM-32** | Microcontroller (WiFi + USB Serial) | Micro-USB / WiFi 2.4GHz | Core |
| **Capacitive Soil Moisture v1.2** | Corrosion-resistant volumetric moisture | Analog ADC1 (`GPIO 34`) | Core |
| **DHT11 or DHT22 (AM2302)** | Ambient air temperature & humidity | Digital 1-Wire (`GPIO 4`) | Core |
| **0.96" SSD1306 OLED (128×64)** | Local field readout | I2C (`SDA=21`, `SCL=22`, `0x3C`) | Core |
| **5V 1-Channel Optocoupled Relay + DC Pump** | Drip irrigation pump switching | Digital Output (`GPIO 26`, Active LOW) | Core |
| **Digital Rain Sensor Module** | Immediate rain-detection interlock | Digital Input (`GPIO 14`, Active LOW) | Optional |
| **Analog Soil pH Probe** | In-situ soil acidity sensing | Analog ADC1 (`GPIO 35`) | Optional |
| **RS485 Soil NPK Probe (MAX485)** | Macronutrient sensing | UART2 (`RX=16`, `TX=17`) | Optional |

## 2. Wiring Table

| ESP32 Pin | Component | Component Pin | Notes |
|---|---|---|---|
| `GPIO 34` | Capacitive Soil Moisture | `AOUT` | ADC1 only (safe alongside WiFi) |
| `GPIO 4` | DHT11 / DHT22 | `DATA` | Add 10kΩ pull-up to 3.3V if bare sensor |
| `GPIO 21` | SSD1306 OLED | `SDA` | I2C Data |
| `GPIO 22` | SSD1306 OLED | `SCL` | I2C Clock |
| `GPIO 26` | Pump Relay | `IN` | Active LOW trigger |
| `GPIO 14` | Rain Sensor (Optional) | `DO` | Set `ENABLE_RAIN_SENSOR true` |
| `GPIO 35` | Soil pH (Optional) | `PO` | Set `ENABLE_PH_SENSOR true` |
| `3.3V` | Soil, DHT, OLED | `VCC` | 3.3V logic rail |
| `5V (VIN)` | Relay Module | `VCC` | Relay coil power |
| `GND` | All Modules | `GND` | Common ground required |

## 3. Flashing Firmware (`iot/esp32/hillfarm_esp32_v2.ino`)

1. Open `iot/esp32/hillfarm_esp32_v2.ino` in **Arduino IDE 2.x**.
2. Install **esp32 by Espressif Systems** via Boards Manager.
3. Install **DHT sensor library** (Adafruit) and **Adafruit SSD1306** (+ Adafruit GFX) via Library Manager.
4. Edit `WIFI_SSID`, `WIFI_PASSWORD`, `DHTTYPE` (`DHT11` or `DHT22`), `DRY_ADC`, `WET_ADC`, and optional sensor flags.
5. Select board `ESP32 Dev Module`, baud `115200`, and upload.

## 4. Calibration & Safety Interlocks

- **Dry/Wet Calibration:** Read Serial Monitor ADC values in dry air (`~3200`) and submerged up to the white line in water (`~1450`). Update `DRY_ADC` / `WET_ADC` and save offsets in the dashboard's **Hardware Config** page.
- **Safety Watchdog:** Firmware enforces a 15-minute (`MAX_PUMP_RUNTIME_MS`) hard shutoff and locks `/relay/on` OFF whenever `g_rain_detected` is true.
- **Dashboard Modes:**
  - **USB Web Serial:** Click **Connect USB Serial** on **Live Monitoring** (Chrome/Edge at `115200` baud).
  - **WiFi HTTP Polling:** Enter the ESP32 IP printed in Serial Monitor into **ESP32 IP** and click **Connect WiFi**.
  - **Data Labeling:** Hardware streams are tagged `"source": "LIVE_HARDWARE"`. Without hardware connected, the app clearly marks readings as `SIMULATED` or `MANUAL` and blocks physical/auto pump actuation.
