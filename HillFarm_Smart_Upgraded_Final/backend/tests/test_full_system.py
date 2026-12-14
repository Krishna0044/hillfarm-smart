"""Comprehensive End-to-End Backend & ML Integration Test Suite"""
import io
import os
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

# Use isolated test DB so production hillfarm.db isn't polluted by test runs
TEST_DB = BACKEND_DIR.parent / "hillfarm_test.db"
if TEST_DB.exists():
    TEST_DB.unlink()
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"

from app.main import app  # noqa: E402
from app.database.db import init_db  # noqa: E402

init_db()
client = TestClient(app)


def test_health_and_frontend_serving():
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "healthy"
    assert "gemini_configured" in data

    idx = client.get("/")
    assert idx.status_code == 200
    assert "HillFarm" in idx.text


def test_auth_register_login_me():
    reg = client.post("/api/auth/register", json={
        "username": "testfarmer",
        "email": "testfarmer@hillfarm.in",
        "password": "StrongPassword123",
        "full_name": "Test Farmer",
    })
    assert reg.status_code == 200
    token = reg.json()["access_token"]
    assert token

    bad = client.post("/api/auth/login", json={"username": "testfarmer", "password": "wrong"})
    assert bad.status_code == 401

    good = client.post("/api/auth/login", json={"username": "testfarmer", "password": "StrongPassword123"})
    assert good.status_code == 200
    assert good.json()["user"]["username"] == "testfarmer"

    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "testfarmer@hillfarm.in"


def test_ml_crop_prediction_and_history():
    info = client.get("/api/predict/model-info")
    assert info.status_code == 200
    info_json = info.json()
    assert info_json["model_loaded"] is True
    assert info_json["best_model"]["accuracy"] > 0.9

    # Tea scenario
    r1 = client.post("/api/predict", json={
        "N": 65, "P": 45, "K": 35,
        "temperature": 18.0, "humidity": 85.0,
        "ph": 4.8, "rainfall": 2100.0,
        "slope_angle": 25.0, "soil_type": "Loamy Acidic",
        "farm_id": "default",
    })
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["source"] == "ML_MODEL"
    assert d1["top_crop"] == "tea"
    assert len(d1["top5"]) == 5
    assert "soil_suitability" in d1["top5"][0]
    assert "slope_compatibility" in d1["top5"][0]
    assert "explanation" in d1["top5"][0]

    # Millet scenario with extreme slope warning
    r2 = client.post("/api/predict", json={
        "N": 45, "P": 25, "K": 30,
        "temperature": 30.0, "humidity": 45.0,
        "ph": 6.8, "rainfall": 550.0,
        "slope_angle": 32.0, "soil_type": "Sandy",
        "farm_id": "default",
    })
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["top_crop"] == "millet"
    assert len(d2["validation_warnings"]) >= 1

    hist = client.get("/api/predict/history?farm_id=default")
    assert hist.status_code == 200
    assert hist.json()["count"] >= 2


def test_sensors_and_auto_notifications():
    r = client.post("/api/sensors/readings", json={
        "moisture": 15.0,
        "temperature": 39.5,
        "humidity": 40.0,
        "rainfall": 60.0,
        "rain_detected": False,
        "source": "SIMULATED",
        "farm_id": "default",
        "location_name": "Coorg",
        "slope_angle": 28.0,
    })
    assert r.status_code == 200
    assert r.json()["alerts_generated"] >= 3

    notifs = client.get("/api/notifications?farm_id=default")
    assert notifs.status_code == 200
    assert notifs.json()["count"] >= 3

    nid = notifs.json()["notifications"][0]["id"]
    mr = client.patch(f"/api/notifications/{nid}/read")
    assert mr.status_code == 200


def test_irrigation_safety_interlocks():
    # Simulated reading must NEVER allow pump_safe_to_activate
    sim_res = client.post("/api/irrigation/decision", json={
        "moisture": 15.0,
        "rainfall_forecast": 0.0,
        "rain_detected": False,
        "crop": "tea",
        "source": "SIMULATED",
        "farm_id": "default",
        "auto_mode": True,
        "auto_confirmed": True,
    })
    assert sim_res.status_code == 200
    assert sim_res.json()["pump_safe_to_activate"] is False
    assert sim_res.json()["is_simulated"] is True

    # Auto log with simulated source must return 403
    bad_log = client.post("/api/irrigation/log?farm_id=default&action=AUTO_START&moisture=15&duration=10&mode=AUTO&source=SIMULATED")
    assert bad_log.status_code == 403

    # Live hardware with rain detected must SKIP
    rain_res = client.post("/api/irrigation/decision", json={
        "moisture": 15.0,
        "rainfall_forecast": 25.0,
        "rain_detected": True,
        "crop": "tea",
        "source": "LIVE_HARDWARE",
        "farm_id": "default",
    })
    assert rain_res.status_code == 200
    assert rain_res.json()["decision"] == "SKIP"
    assert rain_res.json()["pump_safe_to_activate"] is False

    # Live hardware, dry soil, confirmed auto_mode -> IRRIGATE & safe
    ok_res = client.post("/api/irrigation/decision", json={
        "moisture": 20.0,
        "rainfall_forecast": 0.0,
        "rain_detected": False,
        "crop": "tea",
        "source": "LIVE_HARDWARE",
        "farm_id": "default",
        "auto_mode": True,
        "auto_confirmed": True,
        "max_runtime_minutes": 10,
    })
    assert ok_res.status_code == 200
    assert ok_res.json()["decision"] == "IRRIGATE"
    assert ok_res.json()["pump_safe_to_activate"] is True

    em = client.post("/api/irrigation/emergency-stop?farm_id=default&moisture=20")
    assert em.status_code == 200
    assert em.json()["status"] == "EMERGENCY_STOPPED"


def test_assistant_context_and_history():
    status = client.get("/api/assistant/status")
    assert status.status_code == 200

    chat = client.post("/api/assistant/chat", json={
        "question": "Should I irrigate today if soil moisture is low?",
        "context": {"moisture": 18, "slope_angle": 20},
        "farm_id": "default",
        "session_id": "pytest-session",
        "language": "en",
    })
    assert chat.status_code == 200
    data = chat.json()
    assert data["success"] is True
    assert len(data["answer"]) > 20

    hist = client.get("/api/assistant/history?farm_id=default&session_id=pytest-session")
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) == 2

    clr = client.delete("/api/assistant/history?farm_id=default&session_id=pytest-session")
    assert clr.status_code == 200


def test_disease_demo_honesty_and_history():
    st = client.get("/api/disease/status")
    assert st.status_code == 200
    assert st.json()["model_trained"] is False

    img = Image.new("RGB", (64, 64), color=(30, 160, 40))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    det = client.post("/api/disease/detect?farm_id=default", files={"file": ("leaf.png", buf, "image/png")})
    assert det.status_code == 200
    dj = det.json()
    assert dj["model_trained"] is False
    assert dj["result"]["disease"] == "Healthy"

    hist = client.get("/api/disease/history?farm_id=default")
    assert hist.status_code == 200
    assert hist.json()["count"] >= 1


def test_farms_analytics_and_exports():
    farms = client.get("/api/farms")
    assert farms.status_code == 200
    assert len(farms.json()["farms"]) >= 1

    w = client.post("/api/weather/log", json={
        "farm_id": "default", "location_name": "Coorg",
        "temperature": 23.0, "humidity": 78.0, "rainfall": 12.0,
    })
    assert w.status_code == 200

    ov = client.get("/api/analytics/overview?farm_id=default&days=7")
    assert ov.status_code == 200

    csv_r = client.get("/api/analytics/export/csv?farm_id=default&days=30")
    assert csv_r.status_code == 200
    assert "Timestamp" in csv_r.text

    xlsx_r = client.get("/api/analytics/export/excel?farm_id=default&days=30")
    assert xlsx_r.status_code == 200
    assert xlsx_r.content[:2] == b"PK"

    pdf_r = client.get("/api/analytics/export/pdf?farm_id=default&days=30")
    assert pdf_r.status_code == 200
    assert pdf_r.content[:4] == b"%PDF"
