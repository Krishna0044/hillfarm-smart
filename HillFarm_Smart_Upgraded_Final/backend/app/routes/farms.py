"""Farm Management Routes (SQLAlchemy)"""
import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.db import get_session
from app.models.db_models import Farm

router = APIRouter()


class FarmCreate(BaseModel):
    id: Optional[str] = None
    name: str = Field(..., min_length=1, max_length=160)
    location: str = ""
    lat: Optional[float] = None
    lon: Optional[float] = None
    area_ha: Optional[float] = None
    soil_type: str = "Loamy"
    slope_angle: float = Field(15.0, ge=0, le=75)
    altitude: float = 1100.0
    primary_crop: str = "Mixed Hill Crops"
    notes: str = ""


def _serialize_farm(f: Farm) -> dict:
    return {
        "id": f.id,
        "name": f.name,
        "location": f.location,
        "lat": f.lat,
        "lon": f.lon,
        "area_ha": f.area_ha,
        "soil_type": f.soil_type,
        "slope_angle": f.slope_angle,
        "altitude": f.altitude,
        "primary_crop": f.primary_crop,
        "created_at": f.created_at.isoformat() if f.created_at else None,
        "notes": f.notes,
    }


@router.get("/farms")
async def list_farms(db: Session = Depends(get_session)):
    rows = db.query(Farm).order_by(Farm.created_at.asc()).all()
    return {"farms": [_serialize_farm(r) for r in rows]}


@router.post("/farms")
async def create_farm(farm: FarmCreate, db: Session = Depends(get_session)):
    farm_id = farm.id or f"farm-{str(uuid.uuid4())[:8]}"
    obj = Farm(
        id=farm_id,
        name=farm.name.strip(),
        location=farm.location,
        lat=farm.lat,
        lon=farm.lon,
        area_ha=farm.area_ha,
        soil_type=farm.soil_type,
        slope_angle=farm.slope_angle,
        altitude=farm.altitude,
        primary_crop=farm.primary_crop,
        notes=farm.notes,
    )
    db.add(obj)
    db.commit()
    return {"success": True, "farm_id": farm_id, "farm": _serialize_farm(obj)}


@router.get("/farms/{farm_id}")
async def get_farm(farm_id: str, db: Session = Depends(get_session)):
    row = db.query(Farm).filter(Farm.id == farm_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Farm not found")
    return _serialize_farm(row)


@router.put("/farms/{farm_id}")
async def update_farm(farm_id: str, farm: FarmCreate, db: Session = Depends(get_session)):
    row = db.query(Farm).filter(Farm.id == farm_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Farm not found")
    row.name = farm.name
    row.location = farm.location
    row.lat = farm.lat
    row.lon = farm.lon
    row.area_ha = farm.area_ha
    row.soil_type = farm.soil_type
    row.slope_angle = farm.slope_angle
    row.altitude = farm.altitude
    row.primary_crop = farm.primary_crop
    row.notes = farm.notes
    db.commit()
    return {"success": True, "farm": _serialize_farm(row)}


@router.delete("/farms/{farm_id}")
async def delete_farm(farm_id: str, db: Session = Depends(get_session)):
    if farm_id == "default":
        raise HTTPException(status_code=400, detail="Cannot delete default farm")
    row = db.query(Farm).filter(Farm.id == farm_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="Farm not found")
    db.delete(row)
    db.commit()
    return {"success": True}
