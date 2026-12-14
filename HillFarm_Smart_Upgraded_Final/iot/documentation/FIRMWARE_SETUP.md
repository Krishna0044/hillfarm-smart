# HillFarm Smart — ESP32 Firmware Setup Guide

This guide walks you through installing tools, libraries, configuring, and flashing the **HillFarm Smart v2.0** firmware (`hillfarm_esp32_v2.ino`) onto your ESP32 microcontroller board using the Arduino IDE.

---

## 1. Prerequisites & Software Installation

### 1.1 Download Arduino IDE
Download and install **Arduino IDE 2.3+** (recommended) or 1.8.19 from [arduino.cc/en/software](https://www.arduino.cc/en/software).

### 1.2 USB-to-UART Drivers
Most ESP32 development boards use either the **CP2102** or **CH340** USB bridge chip.
- **Silicon Labs CP210x Driver**: [Download CP210x Driver](https://www.silabs.com/developers/usb-to-uart-bridge-vcp-drivers)
- **WCH CH340 Driver**: [Download CH340/CH341 Driver](https://sparks.gogo.co.nz/ch340.html)
- Once installed, connect the ESP32 via USB and verify that a COM port appears under **Device Manager > Ports (COM & LPT)** (e.g., `COM3`, `COM5`).

---

## 2. Install the ESP32 Board Package

1. Open **Arduino IDE**.
2. Go to **File > Preferences** (or `Ctrl + ,`).
3. In the field labeled **Additional boards manager URLs**, add:
   ```
   https://raw.githubusercontent.com/espressif/arduino-esp32/gh-pages/package_esp32_index.json
   ```
   *(If you already have URLs in this box, separate them with a comma).*
4. Click **OK**.
5. Open the **Boards Manager** (icon on left sidebar in IDE 2.x, or **Tools > Board > Boards Manager...**).
6. In the search box, type `esp32`.
7. Locate **esp32 by Espressif Systems** and click **Install** (version 2.0.14 or later recommended).

---

## 3. Install Required Arduino Libraries

Open the **Library Manager** (icon on left sidebar, or **Sketch > Include Library > Manage Libraries...**). Search and install each of the following:

| Library Name | Author | Purpose | Notes |
|--------------|--------|---------|-------|
| **DHT sensor library** | Adafruit | DHT11/DHT22 temperature & humidity | When prompted, click **Install All** to install `Adafruit Unified Sensor` |
| **Adafruit SSD1306** | Adafruit | Monochrome OLED driver | When prompted, click **Install All** to install `Adafruit GFX Library` |

*(Note: `WiFi.h`, `WebServer.h`, `Wire.h`, and `time.h` are included automatically with the Espressif ESP32 board core and do not need external installation).*

---

## 4. Open and Configure the Firmware

1. In Arduino IDE, click **File > Open** and browse to:
   ```
   iot/esp32/hillfarm_esp32_v2.ino
   ```
2. Locate the **Configuration Section** at the top of the file:

```cpp
// 1. WiFi Credentials
#define WIFI_SSID           "YOUR_WIFI_SSID"      // Replace with your 2.4GHz WiFi name
#define WIFI_PASSWORD       "YOUR_WIFI_PASSWORD"  // Replace with your WiFi password

// 2. DHT Sensor Type
#define DHTTYPE             DHT11                 // Set to DHT22 if using white sensor

// 3. Calibration Values (see WIRING_GUIDE.md Section 5)
const int DRY_ADC  = 3200;                        // Value in dry air
const int WET_ADC  = 1450;                        // Value in cup of water

// 4. Relay Trigger Level
#define RELAY_ACTIVE_LOW    true                  // true for standard active-low relay boards
```

> **Important:** ESP32 only supports **2.4 GHz WiFi networks**. It cannot connect to 5 GHz-only SSIDs.

---

## 5. Board Settings & Flashing

1. Connect the ESP32 to your computer using a data-capable Micro-USB cable.
2. Select the board and port under **Tools**:
   - **Board**: `ESP32 Dev Module` (or `DOIT ESP32 DEVKIT V1`)
   - **Port**: Select the COM port assigned to your ESP32 (e.g. `COM4`)
   - **Upload Speed**: `921600` (or `115200` if upload fails)
   - **Flash Frequency**: `80MHz`
   - **Flash Mode**: `QIO` or `DIO`
   - **Partition Scheme**: `Default 4MB with spiffs (1.2MB APP/1.5MB SPIFFS)`
3. Click the **Upload** button (arrow pointing right).
4. *Troubleshooting Tip:* If the output shows `Connecting........_____.....` and fails:
   - Press and hold the **BOOT** button on the ESP32 board while the upload starts.
   - Release the button when the upload percentage progress begins.

---

## 6. Verifying Operation

### 6.1 Serial Monitor Verification
1. Open **Tools > Serial Monitor** (`Ctrl + Shift + M`).
2. Set the baud rate to **115200 baud** in the bottom right corner.
3. Press the **EN (Reset)** button on your ESP32 board.
4. You should observe:
   ```
   ==============================================
    HillFarm Smart — ESP32 Sensor Node v2.0
    Mode: LIVE_HARDWARE
   ==============================================
   Connecting to WiFi: MyFarmNetwork
   ....
   [WIFI] Connected successfully!
   [WIFI] IP Address: 192.168.1.45
   [HTTP] Web server started on port 80
   {"moisture":44,"temp":23.8,"humidity":74.5,"relay":false,"source":"LIVE_HARDWARE","ts":1700142800,"wifi_rssi":-58}
   ```

### 6.2 OLED Screen Verification
- On boot, the OLED displays:
  ```
  HILLFARM SMART v2        [WF]
  -----------------------------
  Soil Moist: 44%
  Air Temp:   23.8 C
  Air Humid:  74.5%
  Pump: [STANDBY-OK]
  ```

### 6.3 HTTP Web & API Endpoints
Open a browser on the same local network:
- `http://192.168.1.45/` — Interactive web status dashboard with pump ON/OFF buttons
- `http://192.168.1.45/data` — Clean JSON data endpoint for HillFarm Smart backend or frontend
- `http://192.168.1.45/relay/on` — Manually activate irrigation pump
- `http://192.168.1.45/relay/off` — Manually deactivate irrigation pump

---

## 7. Connecting with HillFarm Smart Web App

The HillFarm Smart web application supports two live data acquisition channels:

1. **Direct Web Serial API (USB Cable):**
   - Click **Connect Sensor** on the dashboard.
   - Select the ESP32 COM port.
   - The browser reads the JSON stream directly at 115200 baud without needing WiFi.
   - The stream is tagged with `"source": "LIVE_HARDWARE"` to unlock automatic hardware safeguards.

2. **Network Polling (WiFi / LAN):**
   - Provide the ESP32 IP address (e.g. `http://192.168.1.45`) in the dashboard settings.
   - The frontend or backend polls `/data` periodically to sync readings with the database.
