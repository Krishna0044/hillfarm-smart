"""Smart Irrigation Routes — Safety-First Decision Engine & Pump Logging"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.db import get_session
from app.models.db_models import IrrigationHistory, Notification

router = APIRouter()

CROP_THRESHOLDS = {
    "tea": {"min": 60, "max": 80, "water_need": "high", "flow_lpm": 18.0},
    "coffee": {"min": 55, "max": 75, "water_need": "high", "flow_lpm": 16.0},
    "cardamom": {"min": 65, "max": 85, "water_need": "high", "flow_lpm": 20.0},
    "pepper": {"min": 55, "max": 75, "water_need": "high", "flow_lpm": 15.0},
    "ginger": {"min": 50, "max": 70, "water_need": "medium", "flow_lpm": 14.0},
    "turmeric": {"min": 45, "max": 70, "water_need": "medium", "flow_lpm": 14.0},
    "potato": {"min": 50, "max": 70, "water_need": "medium", "flow_lpm": 15.0},
    "apple": {"min": 45, "max": 65, "water_need": "medium", "flow_lpm": 12.0},
    "beans": {"min": 35, "max": 60, "water_need": "low", "flow_lpm": 10.0},
    "millet": {"min": 25, "max": 55, "water_need": "low", "flow_lpm": 8.0},
    "default": {"min": 40, "max": 70, "water_need": "medium", "flow_lpm": 14.0},
}

MAX_PUMP_RUNTIME_MINUTES = 30
LIVE_SOURCES = {"LIVE_HARDWARE", "LIVE", "ESP32_SERIAL", "ESP32_WIFI"}


class IrrigationDecision(BaseModel):
    moisture: float = Field(..., ge=0, le=100)
    rainfall_forecast: float = Field(0, ge=0, le=2000)
    rain_detected: bool = False
    crop: str = "default"
    source: str = "SIMULATED"
    farm_id: str = "default"
    temperature: float = Field(25, ge=-20, le=60)
    auto_mode: bool = False
    auto_confirmed: bool = False
    max_runtime_minutes: int = Field(15, ge=1, le=MAX_PUMP_RUNTIME_MINUTES)


class IrrigationLogRequest(BaseModel):
    farm_id: str = "default"
    action: str
    mode: str = "MANUAL"
    moisture: float = Field(..., ge=0, le=100)
    rain: float = 0.0
    reason: str = ""
    duration_minutes: int = Field(0, ge=0, le=180)
    crop: str = "default"
    source: str = "SIMULATED"


@router.post("/irrigation/decision")
async def get_decision(req: IrrigationDecision):
    """Smart irrigation decision engine with strict hardware & rain safety interlocks."""
    thresholds = CROP_THRESHOLDS.get(req.crop.lower(), CROP_THRESHOLDS["default"])
    is_live_hw = req.source.upper() in LIVE_SOURCES
    is_simulated = not is_live_hw

    safety_warnings = []
    decision = "CHECK"
    action = "check_first"
    reason = ""

    if req.rain_detected or req.rainfall_forecast >= 10:
        decision = "SKIP"
        action = "skip_rain"
        reason = f"Rain detected or {req.rainfall_forecast}mm forecast. Irrigation prevented to avoid hillside runoff and waterlogging."
    elif req.moisture < thresholds["min"]:
        if is_simulated:
            decision = "RECOMMEND"
            action = "recommend_verify"
            reason = f"Moisture {req.moisture}% is below {req.crop} minimum ({thresholds['min']}%). Connect verified hardware sensors before activating any physical pump."
            safety_warnings.append("Simulated/manual reading: hardware pump activation is BLOCKED.")
        else:
            decision = "IRRIGATE"
            action = "irrigate"
            reason = f"Live hardware moisture ({req.moisture}%) is below {req.crop} threshold ({thresholds['min']}%). Controlled drip irrigation recommended (max {req.max_runtime_minutes} min)."
    elif req.moisture > thresholds["max"]:
        decision = "SKIP"
        action = "skip_wet"
        reason = f"Soil moisture ({req.moisture}%) exceeds {req.crop} upper limit ({thresholds['max']}%). Hold irrigation."
    elif req.temperature > 38:
        decision = "RECOMMEND"
        action = "monitor_heat"
        reason = f"High temperature ({req.temperature}°C) increases evaporation. Monitor root zone closely."
    else:
        decision = "CHECK"
        action = "check_first"
        reason = f"Moisture ({req.moisture}%) is within optimal {req.crop} band ({thresholds['min']}–{thresholds['max']}%)."

    if is_simulated:
        safety_warnings.append("SAFETY INTERLOCK: Automatic pump activation requires LIVE_HARDWARE connectivity.")
    if req.auto_mode and not req.auto_confirmed:
        safety_warnings.append("Explicit user confirmation is required before enabling automatic pump operation.")

    pump_safe_to_activate = bool(
        is_live_hw
        and decision == "IRRIGATE"
        and (not req.auto_mode or req.auto_confirmed)
    )

    est_liters = round(req.max_runtime_minutes * thresholds["flow_lpm"], 1) if decision in ("IRRIGATE", "RECOMMEND") else 0.0

    return {
        "success": True,
        "decision": decision,
        "action": action,
        "reason": reason,
        "crop": req.crop,
        "thresholds": thresholds,
        "moisture_reading": req.moisture,
        "rainfall_forecast": req.rainfall_forecast,
        "safety_warnings": safety_warnings,
        "is_simulated": is_simulated,
        "is_live_hardware": is_live_hw,
        "max_runtime_minutes": req.max_runtime_minutes,
        "estimated_water_liters": est_liters,
        "pump_safe_to_activate": pump_safe_to_activate,
    }


@router.post("/irrigation/log")
async def log_action(
    farm_id: str = "default",
    action: str = "MANUAL",
    moisture: float = 0.0,
    rain: float = 0.0,
    reason: str = "",
    duration: int = 0,
    mode: str = "MANUAL",
    crop: str = "default",
    source: str = "SIMULATED",
    db: Session = Depends(get_session),
):
    if mode.upper() == "AUTO" and source.upper() not in LIVE_SOURCES:
        raise HTTPException(
            status_code=403,
            detail="Safety Interlock: Automatic pump activation is forbidden using simulated sensor readings.",
        )
    if duration > MAX_PUMP_RUNTIME_MINUTES:
        raise HTTPException(
            status_code=400,
            detail=f"Safety limit: maximum single pump runtime is {MAX_PUMP_RUNTIME_MINUTES} minutes.",
        )

    flow_lpm = CROP_THRESHOLDS.get(crop.lower(), CROP_THRESHOLDS["default"])["flow_lpm"]
    water_liters = round(max(0, duration) * flow_lpm, 1)

    rec = IrrigationHistory(
        farm_id=farm_id,
        action=action,
        mode=mode,
        moisture_at_action=moisture,
        rain_at_action=rain,
        reason=reason,
        duration_minutes=duration,
        water_liters_est=water_liters,
    )
    db.add(rec)

    if "EMERGENCY" in action.upper():
        db.add(Notification(
            type="PUMP_EMERGENCY_STOP",
            severity="critical",
            title="Emergency Pump Shutdown Triggered",
            message=f"Pump stopped immediately at {moisture}% moisture. Reason: {reason or 'Operator emergency stop'}.",
            farm_id=farm_id,
        ))

    db.commit()
    return {"success": True, "id": rec.id, "water_liters_est": water_liters}


@router.post("/irrigation/emergency-stop")
async def emergency_stop(farm_id: str = "default", moisture: float = 0.0, db: Session = Depends(get_session)):
    rec = IrrigationHistory(
        farm_id=farm_id,
        action="EMERGENCY_OFF",
        mode="SAFETY_INTERLOCK",
        moisture_at_action=moisture,
        rain_at_action=0.0,
        reason="Emergency pump shutoff activated by operator",
        duration_minutes=0,
        water_liters_est=0.0,
    )
    db.add(rec)
    db.add(Notification(
        type="PUMP_EMERGENCY_STOP",
        severity="critical",
        title="Emergency Irrigation Shutoff",
        message="Operator engaged emergency OFF safety stop.",
        farm_id=farm_id,
    ))
    db.commit()
    return {"success": True, "status": "EMERGENCY_STOPPED"}


@router.get("/irrigation/history")
async def get_history(farm_id: str = "default", limit: int = 50, db: Session = Depends(get_session)):
    rows = (
        db.query(IrrigationHistory)
        .filter(IrrigationHistory.farm_id == farm_id)
        .order_by(IrrigationHistory.timestamp.desc())
        .limit(limit)
        .all()
    )
    total_liters = round(sum(r.water_liters_est or 0.0 for r in rows), 1)
    return {
        "history": [
            {
                "id": r.id,
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                "farm_id": r.farm_id,
                "action": r.action,
                "mode": r.mode,
                "moisture_at_action": r.moisture_at_action,
                "rain_at_action": r.rain_at_action,
                "reason": r.reason,
                "duration_minutes": r.duration_minutes,
                "water_liters_est": r.water_liters_est,
            }
            for r in rows
        ],
        "count": len(rows),
        "total_water_liters_est": total_liters,
    }


@router.get("/irrigation/thresholds")
async def get_thresholds():
    return {"thresholds": CROP_THRESHOLDS, "max_runtime_minutes": MAX_PUMP_RUNTIME_MINUTES}
