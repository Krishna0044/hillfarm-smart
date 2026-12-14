# HillFarm Smart — Hardware Wiring Guide (ESP32 Node v2)

This guide provides complete, step-by-step wiring instructions for building the **HillFarm Smart** IoT edge node for hillside precision agriculture.

---

## 1. Bill of Materials (BOM)

| # | Component | Recommended Specification | Purpose |
|---|-----------|--------------------------|---------|
| 1 | **ESP32 NodeMCU** | ESP-WROOM-32 (30-pin or 38-pin) | Microcontroller, WiFi, ADC, Serial |
| 2 | **Capacitive Soil Moisture Sensor** | v1.2 or v2.0 (Corrosion-resistant) | Measures volumetric water content without electrode corrosion |
| 3 | **DHT11 or DHT22 Sensor** | DHT22 (AM2302) preferred for high humidity hills | Measures ambient air temperature & humidity |
| 4 | **0.96" I2C OLED Display** | SSD1306 128x64 (4 pins: VCC, GND, SCL, SDA) | Real-time on-field metric readout |
| 5 | **Relay Module** | 5V 1-Channel Relay with Optocoupler | Switches irrigation pump circuit |
| 6 | **Mini Water Pump** | 5V or 12V DC Submersible Pump | Drip/spray irrigation actuation |
| 7 | **Jumper Wires** | Male-to-Female, Female-to-Female | Breadboard / sensor connections |
| 8 | **Power Supply** | 5V 2.0A Micro-USB adapter | Reliable power for ESP32 and sensors |

---

## 2. Complete Pin Assignment Matrix

| ESP32 Pin | Component | Component Pin | Function / Notes |
|-----------|-----------|---------------|------------------|
| **GPIO 34** | Capacitive Soil Sensor | `AOUT` / `SIG` | Analog input (ADC1_CH6). *Crucial: ADC1 is safe to use while WiFi is active.* |
| **3.3V** | Capacitive Soil Sensor | `VCC` | Power supply (3.3V ensures 0–3.3V output range safe for ESP32 ADC) |
| **GND** | Capacitive Soil Sensor | `GND` | Ground reference |
| **GPIO 4** | DHT11 / DHT22 | `DATA` / `OUT` | Digital 1-wire bidirectional communication |
| **3.3V** | DHT11 / DHT22 | `VCC` | Power supply (3.3V) |
| **GND** | DHT11 / DHT22 | `GND` | Ground reference |
| **GPIO 21** | 0.96" OLED SSD1306 | `SDA` | I2C Data line |
| **GPIO 22** | 0.96" OLED SSD1306 | `SCL` | I2C Clock line |
| **3.3V** | 0.96" OLED SSD1306 | `VCC` | Power supply (3.3V) |
| **GND** | 0.96" OLED SSD1306 | `GND` | Ground reference |
| **GPIO 26** | Relay Module | `IN` | Digital output control (Active LOW trigger) |
| **5V (VIN)** | Relay Module | `VCC` | Coil power (requires 5V for reliable mechanical switching) |
| **GND** | Relay Module | `GND` | Common ground reference |
| **GPIO 2** | Built-in LED | Internal | Heartbeat indicator & WiFi status |

---

## 3. Subsystem Wiring Breakdown

### 3.1 Capacitive Soil Moisture Sensor (Analog)
> **Why Capacitive?** Resistive sensors corrode within days in acidic, moist hill soils. Capacitive sensors have no exposed copper electrodes and last for multiple seasons.

1. Connect **VCC** on the sensor to **3.3V** on the ESP32.
2. Connect **GND** on the sensor to **GND** on the ESP32.
3. Connect **AOUT** on the sensor to **GPIO 34** on the ESP32.

> **Note on Pin Choice:** GPIO 34 belongs to **ADC1**. Do NOT use ADC2 pins (GPIO 0, 2, 4, 12, 13, 14, 15, 25, 26, 27) for analog soil readings when WiFi is enabled, because the ESP32 WiFi driver monopolizes ADC2.

---

### 3.2 DHT11 / DHT22 Temperature & Humidity Sensor
1. Connect **VCC** to **3.3V** on the ESP32.
2. Connect **GND** to **GND** on the ESP32.
3. Connect **DATA** to **GPIO 4** on the ESP32.
4. *If using a 4-pin bare DHT sensor (not a 3-pin breakout board), place a 4.7kΩ to 10kΩ pull-up resistor between VCC and DATA.*

---

### 3.3 0.96" I2C OLED Display (SSD1306 128x64)
1. Connect **VCC** to **3.3V** on the ESP32.
2. Connect **GND** to **GND** on the ESP32.
3. Connect **SDA** to **GPIO 21** (ESP32 default I2C SDA).
4. Connect **SCL** to **GPIO 22** (ESP32 default I2C SCL).

---

### 3.4 Water Pump Relay Module
1. Connect **VCC** to **VIN (5V)** on the ESP32.
2. Connect **GND** to **GND** on the ESP32.
3. Connect **IN** to **GPIO 26** on the ESP32.
4. **Relay Terminal Wiring (High Voltage / Pump Power):**
   - Connect the pump power supply positive terminal (+) to the Relay **COM** (Common).
   - Connect the pump motor (+) wire to the Relay **NO** (Normally Open).
   - Connect the pump motor (-) wire directly back to the pump power supply negative terminal (-).
   - *This ensures that the pump remains safely OFF if the ESP32 restarts or loses power.*

---

## 4. Power Architecture & Best Practices

```
                 +-------------------+
                 | 5V 2A USB Supply  |
                 +---------+---------+
                           |
             +-------------+-------------+
             |                           |
             v                           v
      +--------------+            +--------------+
      |  ESP32 Board |            | Relay Coil   |
      |   VIN (5V)   |            |   VCC (5V)   |
      +------+-------+            +--------------+
             | (Internal LDO)
             v
         3.3V Rail
             +---> Capacitive Soil Sensor (VCC)
             +---> DHT22 Temp/Humidity (VCC)
             +---> SSD1306 OLED Display (VCC)
```

1. **Common Ground:** Ensure that all sensors, relay modules, and any external pump power supplies share a unified **GND** rail.
2. **Inductive Kickback Protection:** Use an optocoupled relay module with an onboard freewheeling diode (flyback diode) to prevent electromagnetic pulses from resetting the ESP32 when the pump turns off.
3. **Sensor Cable Length:** For terrace slopes, keep the analog sensor wire under 2 meters or use shielded twisted-pair cabling to minimize noise.

---

## 5. Soil Moisture Sensor Calibration Procedure

To get accurate volumetric moisture percentage (0–100%) in your specific hill soil:

1. **Dry Air Calibration:**
   - Hold the clean, dry sensor blade in the air (do not touch the blade).
   - Read the raw ADC value from the Serial Monitor (usually between 3000 and 3400).
   - Update `const int DRY_ADC = <your_reading>;` in `hillfarm_esp32_v2.ino`.

2. **Wet / Saturation Calibration:**
   - Submerge the sensor blade in a cup of water up to the indicated white boundary line (do NOT submerge the electronics at the top).
   - Read the raw ADC value from the Serial Monitor (usually between 1400 and 1600).
   - Update `const int WET_ADC = <your_reading>;` in `hillfarm_esp32_v2.ino`.

3. **In-Soil Field Verification:**
   - Insert the sensor vertically into the root zone of your terraced plot.
   - The OLED and Serial stream will report moisture from 0% (completely dry) to 100% (saturated mud).
