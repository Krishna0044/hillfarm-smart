"""Sensor Readings Routes (SQLAlchemy persisted + automatic threshold alerting)"""
from typing import Optional
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.db import get_session
from app.models.db_models import Notification, SensorReading

router = APIRouter()


class SensorReadingIn(BaseModel):
    moisture: float = Field(..., ge=0, le=100)
    temperature: float = Field(..., ge=-20, le=60)
    humidity: float = Field(..., ge=0, le=100)
    rainfall: float = Field(0, ge=0, le=5000)
    rain_detected: bool = False
    ph: Optional[float] = Field(None, ge=0, le=14)
    nitrogen: Optional[float] = Field(None, ge=0, le=300)
    phosphorus: Optional[float] = Field(None, ge=0, le=300)
    potassium: Optional[float] = Field(None, ge=0, le=400)
    source: str = "SIMULATED"
    farm_id: str = "default"
    location_name: str = "Unknown"
    lat: Optional[float] = None
    lon: Optional[float] = None
    irrigation_state: Optional[str] = None
    slope_angle: Optional[float] = None


@router.post("/sensors/readings")
async def save_reading(reading: SensorReadingIn, db: Session = Depends(get_session)):
    rec = SensorReading(
        moisture=reading.moisture,
        temperature=reading.temperature,
        humidity=reading.humidity,
        rainfall=reading.rainfall,
        rain_detected=int(reading.rain_detected),
        ph=reading.ph,
        nitrogen=reading.nitrogen,
        phosphorus=reading.phosphorus,
        potassium=reading.potassium,
        source=reading.source,
        farm_id=reading.farm_id,
        location_name=reading.location_name,
        lat=reading.lat,
        lon=reading.lon,
        irrigation_state=reading.irrigation_state,
    )
    db.add(rec)
    db.flush()

    alerts = []
    if reading.moisture < 20:
        alerts.append(("LOW_MOISTURE", "critical", "Critical: Low Soil Moisture",
                       f"Soil moisture dropped to {reading.moisture}% ({reading.source}). Inspect crop root zone."))
    elif reading.moisture > 85:
        alerts.append(("HIGH_MOISTURE", "warning", "High Soil Moisture Saturation",
                       f"Soil moisture at {reading.moisture}% — inspect hillside drainage channels."))
    if reading.temperature > 38:
        alerts.append(("HIGH_TEMP", "warning", "High Temperature Alert",
                       f"Temperature reached {reading.temperature}°C. Monitor transpiration & mulch cover."))
    if reading.rainfall > 50:
        alerts.append(("HEAVY_RAIN", "warning", "Heavy Rainfall Alert",
                       f"Rainfall at {reading.rainfall}mm. Inspect contour drains and suspend irrigation."))
    if reading.slope_angle is not None and reading.slope_angle > 25 and (reading.rainfall > 40 or reading.moisture > 75):
        alerts.append(("HIGH_EROSION_RISK", "critical", "High Hillside Erosion Risk",
                       f"Steep slope ({reading.slope_angle}°) combined with high moisture/rain. Check terrace bunds immediately."))

    for alert_type, severity, title, message in alerts:
        db.add(Notification(
            type=alert_type,
            severity=severity,
            title=title,
            message=message,
            farm_id=reading.farm_id,
        ))

    db.commit()
    return {"success": True, "id": rec.id, "alerts_generated": len(alerts)}


@router.get("/sensors/readings")
async def get_readings(farm_id: str = "default", limit: int = 100, source: Optional[str] = None, db: Session = Depends(get_session)):
    q = db.query(SensorReading).filter(SensorReading.farm_id == farm_id)
    if source:
        q = q.filter(SensorReading.source == source)
    rows = q.order_by(SensorReading.timestamp.desc()).limit(limit).all()
    return {
        "readings": [
            {
                "id": r.id,
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                "moisture": r.moisture,
                "temperature": r.temperature,
                "humidity": r.humidity,
                "rainfall": r.rainfall,
                "rain_detected": bool(r.rain_detected),
                "ph": r.ph,
                "nitrogen": r.nitrogen,
                "phosphorus": r.phosphorus,
                "potassium": r.potassium,
                "source": r.source,
                "farm_id": r.farm_id,
                "location_name": r.location_name,
                "irrigation_state": r.irrigation_state,
            }
            for r in rows
        ],
        "count": len(rows),
    }


@router.get("/sensors/latest")
async def get_latest(farm_id: str = "default", db: Session = Depends(get_session)):
    r = (
        db.query(SensorReading)
        .filter(SensorReading.farm_id == farm_id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    if not r:
        return {"reading": None}
    return {
        "reading": {
            "id": r.id,
            "timestamp": r.timestamp.isoformat() if r.timestamp else None,
            "moisture": r.moisture,
            "temperature": r.temperature,
            "humidity": r.humidity,
            "rainfall": r.rainfall,
            "rain_detected": bool(r.rain_detected),
            "source": r.source,
            "farm_id": r.farm_id,
            "location_name": r.location_name,
        }
    }


@router.get("/sensors/stats")
async def get_stats(farm_id: str = "default", days: int = 7, db: Session = Depends(get_session)):
    cutoff = datetime.utcnow() - timedelta(days=days)
    row = (
        db.query(
            func.count(SensorReading.id),
            func.avg(SensorReading.moisture),
            func.min(SensorReading.moisture),
            func.max(SensorReading.moisture),
            func.avg(SensorReading.temperature),
            func.avg(SensorReading.humidity),
            func.sum(SensorReading.rainfall),
        )
        .filter(SensorReading.farm_id == farm_id, SensorReading.timestamp >= cutoff)
        .first()
    )
    return {
        "stats": {
            "count": int(row[0] or 0),
            "avg_moisture": round(float(row[1]), 1) if row[1] is not None else None,
            "min_moisture": round(float(row[2]), 1) if row[2] is not None else None,
            "max_moisture": round(float(row[3]), 1) if row[3] is not None else None,
            "avg_temp": round(float(row[4]), 1) if row[4] is not None else None,
            "avg_humidity": round(float(row[5]), 1) if row[5] is not None else None,
            "total_rainfall": round(float(row[6]), 1) if row[6] is not None else 0.0,
        },
        "period_days": days,
    }
