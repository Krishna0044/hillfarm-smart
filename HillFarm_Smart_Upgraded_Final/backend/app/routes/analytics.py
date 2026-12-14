"""Analytics, Weather History & Export Routes (CSV, Excel, PDF)"""
import csv
import io
from datetime import datetime, timedelta
from typing import Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.db import get_session
from app.models.db_models import (
    CropPrediction,
    DiseaseDetection,
    IrrigationHistory,
    Notification,
    SensorReading,
    WeatherHistory,
)

router = APIRouter()


class WeatherLogIn(BaseModel):
    farm_id: str = "default"
    location_name: str
    lat: Optional[float] = None
    lon: Optional[float] = None
    temperature: float
    humidity: float
    rainfall: float = 0.0
    weather_code: int = 0
    wind_speed: float = 0.0


@router.post("/weather/log")
async def log_weather(w: WeatherLogIn, db: Session = Depends(get_session)):
    rec = WeatherHistory(
        farm_id=w.farm_id,
        location_name=w.location_name,
        lat=w.lat,
        lon=w.lon,
        temperature=w.temperature,
        humidity=w.humidity,
        rainfall=w.rainfall,
        weather_code=w.weather_code,
        wind_speed=w.wind_speed,
    )
    db.add(rec)
    db.commit()
    return {"success": True, "id": rec.id}


@router.get("/weather/history")
async def weather_history(farm_id: str = "default", limit: int = 30, db: Session = Depends(get_session)):
    rows = (
        db.query(WeatherHistory)
        .filter(WeatherHistory.farm_id == farm_id)
        .order_by(WeatherHistory.timestamp.desc())
        .limit(limit)
        .all()
    )
    return {
        "history": [
            {
                "id": r.id,
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                "location_name": r.location_name,
                "temperature": r.temperature,
                "humidity": r.humidity,
                "rainfall": r.rainfall,
                "weather_code": r.weather_code,
                "wind_speed": r.wind_speed,
            }
            for r in rows
        ]
    }


@router.get("/analytics/overview")
async def overview(farm_id: str = "default", days: int = 7, db: Session = Depends(get_session)):
    cutoff = datetime.utcnow() - timedelta(days=days)
    row = (
        db.query(
            func.count(SensorReading.id),
            func.avg(SensorReading.moisture),
            func.avg(SensorReading.temperature),
            func.avg(SensorReading.humidity),
            func.sum(SensorReading.rainfall),
        )
        .filter(SensorReading.farm_id == farm_id, SensorReading.timestamp >= cutoff)
        .first()
    )

    pred_count = db.query(CropPrediction).filter(CropPrediction.farm_id == farm_id).count()
    disease_count = db.query(DiseaseDetection).filter(DiseaseDetection.farm_id == farm_id).count()
    notif_count = (
        db.query(Notification)
        .filter(Notification.farm_id == farm_id, Notification.is_read == 0)
        .count()
    )
    water_sum = (
        db.query(func.sum(IrrigationHistory.water_liters_est))
        .filter(IrrigationHistory.farm_id == farm_id, IrrigationHistory.timestamp >= cutoff)
        .scalar()
    ) or 0.0
    irrig_events = (
        db.query(IrrigationHistory)
        .filter(IrrigationHistory.farm_id == farm_id, IrrigationHistory.timestamp >= cutoff)
        .count()
    )

    return {
        "period_days": days,
        "sensor_stats": {
            "readings_count": int(row[0] or 0),
            "avg_moisture": round(float(row[1]), 1) if row[1] is not None else None,
            "avg_temp": round(float(row[2]), 1) if row[2] is not None else None,
            "avg_humidity": round(float(row[3]), 1) if row[3] is not None else None,
            "total_rainfall": round(float(row[4]), 1) if row[4] is not None else 0.0,
        },
        "total_predictions": pred_count,
        "total_disease_detections": disease_count,
        "unread_notifications": notif_count,
        "irrigation_events": irrig_events,
        "total_water_liters_est": round(float(water_sum), 1),
    }


@router.get("/analytics/sensors/chart")
async def sensor_chart(farm_id: str = "default", days: int = 7, metric: str = "moisture", db: Session = Depends(get_session)):
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.query(SensorReading)
        .filter(SensorReading.farm_id == farm_id, SensorReading.timestamp >= cutoff)
        .order_by(SensorReading.timestamp.asc())
        .limit(300)
        .all()
    )
    allowed = {"moisture", "temperature", "humidity", "rainfall"}
    if metric not in allowed:
        metric = "moisture"

    return {
        "metric": metric,
        "period_days": days,
        "data": [
            {
                "time": r.timestamp.strftime("%Y-%m-%d %H:%M") if r.timestamp else "",
                "value": getattr(r, metric),
                "moisture": r.moisture,
                "temperature": r.temperature,
                "humidity": r.humidity,
                "rainfall": r.rainfall,
                "source": r.source,
            }
            for r in rows
        ],
        "count": len(rows),
    }


@router.get("/analytics/predictions/chart")
async def prediction_chart(farm_id: str = "default", db: Session = Depends(get_session)):
    rows = (
        db.query(CropPrediction.top_crop, func.count(CropPrediction.id))
        .filter(CropPrediction.farm_id == farm_id)
        .group_by(CropPrediction.top_crop)
        .order_by(func.count(CropPrediction.id).desc())
        .all()
    )
    return {"data": [{"top_crop": r[0], "count": int(r[1])} for r in rows]}


@router.get("/analytics/irrigation/history")
async def irrigation_history(farm_id: str = "default", days: int = 30, limit: int = 50, db: Session = Depends(get_session)):
    cutoff = datetime.utcnow() - timedelta(days=days)
    rows = (
        db.query(IrrigationHistory)
        .filter(IrrigationHistory.farm_id == farm_id, IrrigationHistory.timestamp >= cutoff)
        .order_by(IrrigationHistory.timestamp.desc())
        .limit(limit)
        .all()
    )
    return {
        "history": [
            {
                "id": r.id,
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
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
    }


def _fetch_export_rows(db: Session, farm_id: str, days: int):
    cutoff = datetime.utcnow() - timedelta(days=days)
    sensors = (
        db.query(SensorReading)
        .filter(SensorReading.farm_id == farm_id, SensorReading.timestamp >= cutoff)
        .order_by(SensorReading.timestamp.desc())
        .limit(1000)
        .all()
    )
    irrig = (
        db.query(IrrigationHistory)
        .filter(IrrigationHistory.farm_id == farm_id, IrrigationHistory.timestamp >= cutoff)
        .order_by(IrrigationHistory.timestamp.desc())
        .limit(500)
        .all()
    )
    preds = (
        db.query(CropPrediction)
        .filter(CropPrediction.farm_id == farm_id, CropPrediction.timestamp >= cutoff)
        .order_by(CropPrediction.timestamp.desc())
        .limit(500)
        .all()
    )
    return sensors, irrig, preds


@router.get("/analytics/export/csv")
async def export_csv(farm_id: str = "default", days: int = 30, db: Session = Depends(get_session)):
    sensors, _, _ = _fetch_export_rows(db, farm_id, days)
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Timestamp", "Farm ID", "Source", "Moisture (%)", "Temp (C)", "Humidity (%)", "Rainfall (mm)", "Rain Detected", "Location", "Irrigation State"])
    for r in sensors:
        writer.writerow([
            r.timestamp.isoformat() if r.timestamp else "",
            r.farm_id,
            r.source,
            r.moisture,
            r.temperature,
            r.humidity,
            r.rainfall,
            "Yes" if r.rain_detected else "No",
            r.location_name,
            r.irrigation_state or "",
        ])
    buf.seek(0)
    filename = f"hillfarm-report-{farm_id}-{days}d.csv"
    return StreamingResponse(
        iter(["\ufeff" + buf.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/analytics/export/excel")
async def export_excel(farm_id: str = "default", days: int = 30, db: Session = Depends(get_session)):
    import openpyxl

    sensors, irrig, preds = _fetch_export_rows(db, farm_id, days)
    wb = openpyxl.Workbook()

    ws1 = wb.active
    ws1.title = "Sensor Readings"
    ws1.append(["Timestamp", "Source", "Moisture (%)", "Temperature (C)", "Humidity (%)", "Rainfall (mm)", "Rain Detected", "Location"])
    for r in sensors:
        ws1.append([
            r.timestamp.strftime("%Y-%m-%d %H:%M:%S") if r.timestamp else "",
            r.source,
            r.moisture,
            r.temperature,
            r.humidity,
            r.rainfall,
            "Yes" if r.rain_detected else "No",
            r.location_name,
        ])

    ws2 = wb.create_sheet("Irrigation History")
    ws2.append(["Timestamp", "Action", "Mode", "Moisture (%)", "Rain (mm)", "Duration (min)", "Est Water (L)", "Reason"])
    for r in irrig:
        ws2.append([
            r.timestamp.strftime("%Y-%m-%d %H:%M:%S") if r.timestamp else "",
            r.action,
            r.mode,
            r.moisture_at_action,
            r.rain_at_action,
            r.duration_minutes,
            r.water_liters_est,
            r.reason,
        ])

    ws3 = wb.create_sheet("Crop Predictions")
    ws3.append(["Timestamp", "Top Crop", "Model", "N", "P", "K", "Temp (C)", "Humidity (%)", "pH", "Rainfall (mm)", "Slope (deg)", "Soil Type"])
    for r in preds:
        ws3.append([
            r.timestamp.strftime("%Y-%m-%d %H:%M:%S") if r.timestamp else "",
            r.top_crop,
            r.model_name,
            r.n, r.p, r.k, r.temperature, r.humidity, r.ph, r.rainfall, r.slope_angle, r.soil_type,
        ])

    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    filename = f"hillfarm-report-{farm_id}-{days}d.xlsx"
    return StreamingResponse(
        out,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/analytics/export/pdf")
async def export_pdf(farm_id: str = "default", days: int = 30, db: Session = Depends(get_session)):
    from fpdf import FPDF

    sensors, irrig, preds = _fetch_export_rows(db, farm_id, days)

    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, f"HillFarm Smart - Farm Report ({farm_id})", ln=True)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(0, 7, f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')} | Window: Last {days} days", ln=True)
    pdf.ln(4)

    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, f"1. Sensor Telemetry Summary ({len(sensors)} records)", ln=True)
    pdf.set_font("Helvetica", "", 9)
    if sensors:
        avg_m = sum(r.moisture for r in sensors) / len(sensors)
        avg_t = sum(r.temperature for r in sensors) / len(sensors)
        avg_h = sum(r.humidity for r in sensors) / len(sensors)
        pdf.cell(0, 6, f"Avg Moisture: {avg_m:.1f}% | Avg Temp: {avg_t:.1f} C | Avg Humidity: {avg_h:.1f}%", ln=True)
        for r in sensors[:15]:
            ts = r.timestamp.strftime("%m-%d %H:%M") if r.timestamp else ""
            pdf.cell(0, 5, f"  {ts} | [{r.source}] Moist={r.moisture}% Temp={r.temperature}C Hum={r.humidity}% Rain={r.rainfall}mm", ln=True)
    else:
        pdf.cell(0, 6, "No sensor readings recorded in this period.", ln=True)

    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, f"2. Irrigation Events ({len(irrig)} records)", ln=True)
    pdf.set_font("Helvetica", "", 9)
    if irrig:
        total_w = sum(r.water_liters_est or 0 for r in irrig)
        pdf.cell(0, 6, f"Total Estimated Water Used: {total_w:.1f} L", ln=True)
        for r in irrig[:10]:
            ts = r.timestamp.strftime("%m-%d %H:%M") if r.timestamp else ""
            pdf.cell(0, 5, f"  {ts} | {r.action} ({r.mode}) | Moist={r.moisture_at_action}% | {r.duration_minutes}m ({r.water_liters_est}L)", ln=True)
    else:
        pdf.cell(0, 6, "No irrigation actions logged in this period.", ln=True)

    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(0, 8, f"3. ML Crop Recommendations ({len(preds)} records)", ln=True)
    pdf.set_font("Helvetica", "", 9)
    if preds:
        for r in preds[:10]:
            ts = r.timestamp.strftime("%m-%d %H:%M") if r.timestamp else ""
            pdf.cell(0, 5, f"  {ts} | Top Crop: {r.top_crop} | Soil: {r.soil_type} | pH={r.ph} | Slope={r.slope_angle} deg", ln=True)
    else:
        pdf.cell(0, 6, "No crop predictions recorded in this period.", ln=True)

    raw_pdf = pdf.output()
    pdf_bytes = bytes(raw_pdf) if isinstance(raw_pdf, (bytes, bytearray)) else str(raw_pdf).encode("latin-1")
    filename = f"hillfarm-report-{farm_id}-{days}d.pdf"
    return StreamingResponse(
        io.BytesIO(pdf_bytes),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
