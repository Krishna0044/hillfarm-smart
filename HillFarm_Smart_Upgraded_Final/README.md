# HillFarm Smart — AI + IoT Precision Agriculture System for Hilly Regions

**HillFarm Smart** is an end-to-end full-stack AI + IoT Smart Agriculture Management System built for hilly and mountainous farming terrains. It combines a trained Scikit-learn ML crop recommender, FastAPI + SQLAlchemy backend, persistent SQLite/PostgreSQL database, Open-Meteo multi-location weather intelligence, ESP32 IoT sensor/relay firmware, safety-interlocked smart irrigation, and a responsive multilingual PWA frontend.

---

## Core Modules (13-Section Dashboard)
1. **Overview** — Live field snapshot, source-labeled telemetry (`SIMULATED`, `MANUAL`, `LIVE_HARDWARE`, `WEATHER API`), trend chart, and quick actions.
2. **Live Monitoring** — ESP32 Web Serial (USB) and WiFi HTTP telemetry receiver + manual/simulated field controls.
3. **Weather Intelligence** — Live Open-Meteo weather & 5-day forecasts for Coorg, Ooty, Shimla, Darjeeling, and custom geocoded hill towns with agricultural advisories.
4. **AI Crop Recommendation** — Real Scikit-learn **Random Forest** classifier (`99.38%` test accuracy on the 800-row ICAR hill dataset, 10 crops, 7 soil classes) with top-5 probabilities, soil/climate/rainfall/slope compatibility, validation warnings, and model analytics.
5. **Plant Disease Detection** — Leaf upload & live camera capture, persistent scan history, and honest demo-mode RGB heuristic labeling (awaiting labeled PlantVillage dataset for CNN training).
6. **Smart Irrigation** — Crop-specific moisture thresholds, rain-based irrigation prevention, `LIVE_HARDWARE` safety lock, explicit auto-mode confirmation, max runtime watchdog, water estimates, and Emergency OFF.
7. **Hillside Intelligence** — Phone inclinometer & camera 2-point slope estimator, erosion risk indicator, contour/terrace/drainage guidance, and interactive OpenStreetMap farm map (with explicit disclaimer that camera slope checks do not predict landslides).
8. **Farm Management** — Multi-plot farm CRUD persisted to database.
9. **Analytics & Reports** — Daily/weekly/monthly telemetry & irrigation charts, reading/alert history, and real **CSV**, **Excel (`.xlsx`)**, and **PDF** report exports.
10. **HillFarm AI Assistant** — Context-aware farming companion powered by **Gemini API (`gemini-2.5-flash`)** when `GEMINI_API_KEY` is configured in `.env`, with persisted conversation history and an automatic agronomic knowledge-base fallback when unconfigured.
11. **Notifications** — Severity-tagged in-app alerts (`critical`, `warning`, `info`) with read/unread state and automatic threshold triggering.
12. **Hardware Config** — ESP32 GPIO pinout, optional NPK/pH/rain expansion documentation, live connection status, and ADC calibration offsets.
13. **Settings** — PBKDF2-SHA256 user authentication, dark/light theme, API URL configuration, server Gemini status, and JSON backups.

---

## Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure Environment (`.env`)
Copy `.env.example` to `.env`:
```env
DATABASE_URL=sqlite:///./hillfarm.db
GEMINI_API_KEY=your_gemini_api_key_here   # Optional; assistant uses knowledge base if blank
SECRET_KEY=change-this-in-production
```

### 3. Train / Verify ML Model (Optional — Pre-trained Artifacts Included)
```bash
python ml/training/train_model.py
python ml/training/verify_predictions.py
```

### 4. Run Backend + Frontend Server
```bash
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Open **`http://127.0.0.1:8000`** in Chrome/Edge (required for Web Serial USB ESP32 support).  
API interactive docs: **`http://127.0.0.1:8000/docs`**.

### 5. Run Tests
```bash
python -m pytest backend/tests/test_full_system.py -v
```

---

## Documentation
- [FINAL_IMPLEMENTATION_REPORT.md](FINAL_IMPLEMENTATION_REPORT.md) — Verified metrics, test results, and honest status matrix
- [PROJECT_AUDIT.md](PROJECT_AUDIT.md) — Project audit & resolved gaps
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md) — Complete FastAPI endpoint reference
- [HARDWARE_SETUP.md](HARDWARE_SETUP.md) — ESP32 v2.1 wiring, calibration & flashing guide
