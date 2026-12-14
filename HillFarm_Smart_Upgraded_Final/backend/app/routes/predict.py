"""Crop Prediction Routes (SQLAlchemy persisted)"""
import json
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
from sqlalchemy.orm import Session

from app.database.db import get_session
from app.models.db_models import CropPrediction
from app.services.ml_service import predict_crops, get_model_info

router = APIRouter()


class PredictRequest(BaseModel):
    N: float = Field(..., ge=0, le=250, description="Nitrogen (kg/ha)")
    P: float = Field(..., ge=0, le=250, description="Phosphorus (kg/ha)")
    K: float = Field(..., ge=0, le=350, description="Potassium (kg/ha)")
    temperature: float = Field(..., ge=-10, le=55, description="Temperature (°C)")
    humidity: float = Field(..., ge=0, le=100, description="Humidity (%)")
    ph: float = Field(..., ge=0, le=14, description="Soil pH")
    rainfall: float = Field(..., ge=0, le=6000, description="Annual rainfall (mm)")
    slope_angle: float = Field(..., ge=0, le=75, description="Slope angle (degrees)")
    soil_type: Optional[str] = Field("Sandy Loam", description="Soil type")
    farm_id: Optional[str] = "default"


@router.post("/predict")
async def predict(req: PredictRequest, db: Session = Depends(get_session)):
    payload = req.dict()
    result = predict_crops(payload)

    if not result.get("success"):
        raise HTTPException(status_code=500, detail=result.get("error", "Prediction failed"))

    try:
        rec = CropPrediction(
            farm_id=req.farm_id or "default",
            n=req.N,
            p=req.P,
            k=req.K,
            temperature=req.temperature,
            humidity=req.humidity,
            ph=req.ph,
            rainfall=req.rainfall,
            slope_angle=req.slope_angle,
            soil_type=result.get("normalized_soil_type", req.soil_type),
            top_crop=result.get("top_crop", ""),
            top5_json=json.dumps(result.get("top5", [])),
            model_name=result.get("model_name", ""),
            model_accuracy=result.get("model_accuracy"),
        )
        db.add(rec)
        db.commit()
    except Exception as e:
        db.rollback()
        print(f"[DB] Prediction save error: {e}")

    return result


@router.get("/predict/model-info")
async def model_info():
    """Returns trained model metadata, comparison metrics, feature importance, and dataset distribution."""
    return get_model_info()


@router.get("/predict/history")
async def prediction_history(farm_id: str = "default", limit: int = 20, db: Session = Depends(get_session)):
    rows = (
        db.query(CropPrediction)
        .filter(CropPrediction.farm_id == farm_id)
        .order_by(CropPrediction.timestamp.desc())
        .limit(limit)
        .all()
    )
    result = []
    for r in rows:
        try:
            top5 = json.loads(r.top5_json or "[]")
        except Exception:
            top5 = []
        result.append({
            "id": r.id,
            "timestamp": r.timestamp.isoformat() if r.timestamp else None,
            "farm_id": r.farm_id,
            "n": r.n,
            "p": r.p,
            "k": r.k,
            "temperature": r.temperature,
            "humidity": r.humidity,
            "ph": r.ph,
            "rainfall": r.rainfall,
            "slope_angle": r.slope_angle,
            "soil_type": r.soil_type,
            "top_crop": r.top_crop,
            "top5": top5,
            "model_name": r.model_name,
            "model_accuracy": r.model_accuracy,
        })
    return {"predictions": result, "count": len(result)}
