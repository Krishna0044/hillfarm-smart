# HillFarm Smart — Backend API Documentation (v2.1.0)

Base URL (Local Development): `http://127.0.0.1:8000`  
Interactive Swagger Docs: `http://127.0.0.1:8000/docs`

---

## System
- `GET /health` — Health status, timestamp, API version, `gemini_configured` boolean.
- `GET /` — Serves the HillFarm Smart SPA (`index.html`).

## Authentication (`/api/auth`)
- `POST /api/auth/register` — Register user (`username`, `email`, `password`, `full_name`). Password hashed with PBKDF2-HMAC-SHA256 + 16-byte salt; returns HMAC-signed bearer token.
- `POST /api/auth/login` — Authenticate by username or email + password; returns bearer token.
- `GET /api/auth/me` — Verify bearer token and return current user profile.

## ML Crop Recommendation (`/api/predict`)
- `POST /api/predict` — Body: `{N, P, K, temperature, humidity, ph, rainfall, slope_angle, soil_type, farm_id}`. Returns top-5 crops with Random Forest probabilities, soil/climate/rainfall/slope compatibility, explanation, and input validation warnings. Saves record to `crop_predictions`.
- `GET /api/predict/model-info` — Returns trained model metadata, model comparison (Random Forest vs Decision Tree vs Gradient Boosting), feature importance, and dataset class distribution.
- `GET /api/predict/history?farm_id=default&limit=20` — Recent persisted predictions.

## HillFarm AI Assistant (`/api/assistant`)
- `GET /api/assistant/status` — Reports `gemini_configured` (`true`/`false`) and active model (`gemini-2.5-flash` or fallback).
- `POST /api/assistant/chat` — Body: `{question, context, farm_id, session_id, language}`. Enriches context from DB (farm profile, latest sensor reading, last prediction, last irrigation), calls Gemini API if `GEMINI_API_KEY` is configured in `.env`, otherwise uses context-aware agronomic knowledge base. Persists turns in `ai_conversations`.
- `GET /api/assistant/history?farm_id=default&session_id=default` — Retrieve persisted conversation history.
- `DELETE /api/assistant/history?farm_id=default&session_id=default` — Clear conversation history.
- `GET /api/assistant/suggestions` — Suggested practical farming questions.

## Plant Disease Detection (`/api/disease`)
- `GET /api/disease/status` — Reports `model_trained: false` (`AWAITING_TRAINING_DATA`, demo color heuristic active).
- `POST /api/disease/detect?farm_id=default` — Multipart image upload (`file`). Returns demo color-heuristic classification, honest disclaimer, prevention/treatment guidance, and persists scan to `disease_detections`.
- `GET /api/disease/history?farm_id=default` — Recent scan logs.
- `GET /api/disease/info` — Supported condition metadata.

## IoT Sensors (`/api/sensors`)
- `POST /api/sensors/readings` — Persists sensor reading (`moisture`, `temperature`, `humidity`, `rainfall`, `rain_detected`, optional `ph`/`N`/`P`/`K`, `source`, `farm_id`, `slope_angle`) and auto-generates threshold notifications.
- `GET /api/sensors/readings?farm_id=default&limit=100` — Recent sensor readings.
- `GET /api/sensors/latest?farm_id=default` — Latest reading.
- `GET /api/sensors/stats?farm_id=default&days=7` — Aggregated stats.

## Smart Irrigation (`/api/irrigation`)
- `POST /api/irrigation/decision` — Evaluates crop-specific moisture thresholds, rainfall interlock, hardware source check (`LIVE_HARDWARE` vs `SIMULATED`), explicit auto-mode confirmation, max runtime (`<=30` min), and estimated water liters.
- `POST /api/irrigation/log` — Logs irrigation event (returns `403` if `mode=AUTO` with non-live source, `400` if `duration > 30`).
- `POST /api/irrigation/emergency-stop` — Logs `EMERGENCY_OFF` and creates critical notification.
- `GET /api/irrigation/history?farm_id=default` — Logged irrigation events & total water estimate.
- `GET /api/irrigation/thresholds` — Crop moisture & flow-rate table.

## Farms, Notifications, Weather & Analytics
- `GET/POST /api/farms`, `GET/PUT/DELETE /api/farms/{farm_id}` — Farm plot CRUD.
- `GET/POST /api/notifications`, `PATCH /api/notifications/{id}/read`, `PATCH /api/notifications/read-all`, `DELETE /api/notifications/{id}`, `DELETE /api/notifications/clear` — Alert management.
- `POST /api/weather/log`, `GET /api/weather/history` — Weather snapshot persistence.
- `GET /api/analytics/overview?days=7`, `GET /api/analytics/sensors/chart`, `GET /api/analytics/predictions/chart`, `GET /api/analytics/irrigation/history` — Chart & KPI endpoints.
- `GET /api/analytics/export/csv`, `/api/analytics/export/excel`, `/api/analytics/export/pdf` — Real downloadable CSV, XLSX, and PDF reports.
