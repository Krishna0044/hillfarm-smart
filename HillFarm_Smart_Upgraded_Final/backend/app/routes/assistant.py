"""HillFarm AI — Context-Aware Farming Assistant Route (Gemini API + Knowledge Base)"""
import json
import os
from datetime import datetime
from typing import Optional

import httpx
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database.db import get_session
from app.models.db_models import (
    AIConversation,
    CropPrediction,
    Farm,
    IrrigationHistory,
    SensorReading,
)

router = APIRouter()


class AssistantQuery(BaseModel):
    question: str = Field(..., min_length=1, max_length=2000)
    context: Optional[dict] = None
    farm_id: str = "default"
    session_id: str = "default"
    language: str = "en"


KNOWLEDGE_BASE = {
    "irrigation": "For hillside farming, irrigate early morning (05:30–08:30) using contour drip lines to minimize runoff and evaporation. Always suspend irrigation when rain is detected or >=10mm rainfall is forecast.",
    "soil": "Test soil pH every season. Heavy-rain hill soils are often acidic (pH 4.5–5.8). Apply agricultural dolomite lime along contours to raise pH and add organic compost to retain moisture.",
    "erosion": "Prevent hillside soil erosion using contour stone bunds, vetiver grass hedgerows, and straw/legume mulch. Never cultivate or run irrigation furrows straight down the slope.",
    "terrac": "Terracing reduces effective slope length. Bench terraces on 15°–30° slopes should have a 1–2% inward slope with grassed drainage spillways. Steep slopes (>30°) require geotechnical review.",
    "contour": "Contour farming aligns planting rows and trenches along equal-elevation lines perpendicular to the slope, slowing surface runoff velocity by 50–70%.",
    "cardamom": "Cardamom needs 1800–3500mm rainfall, 60–75% forest shade, 14–24°C temperature, and organic Forest Loam (pH 4.8–6.2). Keep root basins well-drained to prevent Azhukal capsule rot.",
    "tea": "Tea thrives in acidic Loamy Acidic soils (pH 4.5–5.6), 1400–3200mm rainfall, and 13–27°C. Maintain contour plucking tables and watch for Blister Blight during misty monsoon weather.",
    "coffee": "Arabica coffee grows well on 10°–30° Laterite slopes with 1200–2600mm rainfall and partial shade. Spray 0.5% Bordeaux mixture pre- and post-monsoon to prevent Coffee Leaf Rust.",
    "potato": "Potato prefers cool climates (10–23°C), Sandy Loam soil (pH 5.0–6.5), and gentle slopes (<15°) or reinforced contour terraces. Harvest before peak monsoon to avoid tuber rot.",
    "ginger": "Ginger needs warm humid weather (18–32°C), high potassium, and friable Sandy Loam soil on gentle slopes (<15°) to prevent topsoil washout.",
    "maize": "In hill zones, maize grows best on gentle-to-moderate well-drained Loamy slopes (0°–15°) with pH 5.8–7.0, 500–1000mm rainfall, and balanced Nitrogen (80–120 kg/ha).",
    "apple": "Apple requires temperate highland winter chilling (<7°C), Sandy Loam soil (pH 5.5–7.0), and gentle-to-moderate slopes (5°–24°).",
    "millet": "Finger millet (Ragi) is drought-tolerant (350–900mm rainfall), thrives in Sandy or Loamy soils (pH 5.0–7.5), and binds loose topsoil with fibrous roots.",
    "disease": "Common hillside crop diseases include Potato Late Blight, Coffee Leaf Rust, Tea Blister Blight, and Cardamom Azhukal rot. Ensure air circulation via shade pruning and avoid waterlogging.",
    "fertilizer": "Base fertilizer doses on soil NPK tests. Nitrogen supports leafy canopy (tea), Phosphorus aids roots/tubers (potato, beans), and Potassium improves drought/disease resilience.",
    "npk": "Balanced NPK is critical on leached slopes: apply organic compost plus split nitrogen doses along contour drip zones so heavy rain does not wash nutrients downhill.",
    "slope": "Slope guide: 0–10° gentle (most crops); 10–25° moderate (contour bunds & perennials like coffee/cardamom/tea); >25° steep (engineered bench terraces or agroforestry).",
    "moisture": "If soil moisture drops below crop-specific minimums (e.g., <25% millet, <50% potato, <60% tea) and no rain is forecast, apply controlled drip irrigation and mulch the root zone.",
    "water": "Manage hillside water via rain-harvesting check-pits, contour trenches, mulching, and pressure-compensating drip emitters that equalize flow across elevation changes.",
}


def _build_db_context(db: Session, farm_id: str, client_ctx: Optional[dict]) -> dict:
    ctx = dict(client_ctx or {})
    farm = db.query(Farm).filter(Farm.id == farm_id).first()
    if farm:
        ctx.setdefault("farm_name", farm.name)
        ctx.setdefault("location", farm.location)
        ctx.setdefault("soil_type", farm.soil_type)
        ctx.setdefault("slope_angle", farm.slope_angle)
        ctx.setdefault("primary_crop", farm.primary_crop)

    latest_sensor = (
        db.query(SensorReading)
        .filter(SensorReading.farm_id == farm_id)
        .order_by(SensorReading.timestamp.desc())
        .first()
    )
    if latest_sensor:
        ctx.setdefault("moisture", latest_sensor.moisture)
        ctx.setdefault("temperature", latest_sensor.temperature)
        ctx.setdefault("humidity", latest_sensor.humidity)
        ctx.setdefault("rainfall", latest_sensor.rainfall)
        ctx.setdefault("sensor_source", latest_sensor.source)

    latest_pred = (
        db.query(CropPrediction)
        .filter(CropPrediction.farm_id == farm_id)
        .order_by(CropPrediction.timestamp.desc())
        .first()
    )
    if latest_pred:
        ctx["last_recommended_crop"] = latest_pred.top_crop
        ctx["last_soil_ph"] = latest_pred.ph

    latest_irrig = (
        db.query(IrrigationHistory)
        .filter(IrrigationHistory.farm_id == farm_id)
        .order_by(IrrigationHistory.timestamp.desc())
        .first()
    )
    if latest_irrig:
        ctx["last_irrigation"] = f"{latest_irrig.action} at {latest_irrig.moisture_at_action}% moisture"

    return ctx


def _fallback_response(question: str, ctx: dict) -> str:
    q = question.lower()
    parts = []

    moisture = ctx.get("moisture")
    temp = ctx.get("temperature")
    rain = ctx.get("rainfall")
    slope = ctx.get("slope_angle")
    top_crop = ctx.get("last_recommended_crop")

    if moisture is not None:
        try:
            m = float(moisture)
            if m < 25:
                parts.append(f"⚠ Current soil moisture is low ({m}%). Check root zone and irrigate if no rain is forecast.")
            elif m > 75:
                parts.append(f"💧 Soil moisture is already high ({m}%). Hold irrigation and inspect terrace drains.")
        except (TypeError, ValueError):
            pass

    if rain is not None:
        try:
            if float(rain) >= 15:
                parts.append(f"🌧 Significant rainfall ({rain}mm) recorded/forecast — prioritize drainage checks over irrigation.")
        except (TypeError, ValueError):
            pass

    if temp is not None:
        try:
            if float(temp) > 36:
                parts.append(f"🌡 High temperature ({temp}°C) increases evapotranspiration — mulch around root zones.")
        except (TypeError, ValueError):
            pass

    if ("which crop" in q or "grow" in q or "suitable" in q) and top_crop:
        parts.append(f"Based on your latest ML analysis, **{top_crop}** was your top-ranked crop match for a {slope or 15}° slope.")

    matched = []
    for key, answer in KNOWLEDGE_BASE.items():
        if key in q:
            matched.append(answer)
    if matched:
        parts.extend(matched[:2])
    elif not parts:
        parts.append(
            f"For {ctx.get('location', 'your highland farm')} (slope {slope or 15}°, soil {ctx.get('soil_type', 'Loamy')}), "
            "prioritize contour cultivation, mulching, and rain-aware drip irrigation. Ask specifically about crops, soil pH, fertilizers, irrigation, terraces, or plant diseases."
        )

    return "\n\n".join(parts)


@router.get("/assistant/status")
async def assistant_status():
    key = os.getenv("GEMINI_API_KEY", "").strip()
    configured = len(key) > 10 and not key.startswith("your-")
    return {
        "gemini_configured": configured,
        "model": "gemini-2.5-flash" if configured else None,
        "fallback_mode": "KNOWLEDGE_BASE",
        "status": "CONNECTED" if configured else "AWAITING_API_KEY",
    }


@router.post("/assistant/chat")
async def chat(query: AssistantQuery, db: Session = Depends(get_session)):
    """HillFarm AI — Gemini 2.5 Flash with live DB context + persisted follow-up history."""
    ctx = _build_db_context(db, query.farm_id, query.context)

    # Fetch recent conversation turns for follow-up awareness
    history_rows = (
        db.query(AIConversation)
        .filter(AIConversation.farm_id == query.farm_id, AIConversation.session_id == query.session_id)
        .order_by(AIConversation.timestamp.desc())
        .limit(8)
        .all()
    )
    history_rows.reverse()

    # Save user turn
    db.add(AIConversation(
        farm_id=query.farm_id,
        session_id=query.session_id,
        role="user",
        message=query.question,
        source="USER",
    ))
    db.commit()

    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    gemini_configured = len(gemini_key) > 10 and not gemini_key.startswith("your-")

    lang_map = {"hi": "Hindi", "kn": "Kannada", "ta": "Tamil", "te": "Telugu", "en": "English"}
    target_lang = lang_map.get(query.language, "English")

    if gemini_configured:
        try:
            system_prompt = (
                "You are HillFarm AI — Your Intelligent Farming Companion, an expert agronomist for hilly and mountainous agriculture.\n"
                "Give practical, accurate, concise advice covering crop selection, soil nutrients, fertilizers, irrigation, weather, plant diseases, "
                "terrace farming, contour farming, erosion control, and water management.\n"
                f"Respond in {target_lang}.\n"
                f"Current Farm Context (real app state): {json.dumps(ctx, default=str)}\n"
                "Reference the real numbers from the farm context when relevant, and explicitly distinguish weather forecasts from hardware sensor readings."
            )

            contents = []
            for h in history_rows:
                contents.append({
                    "role": "model" if h.role == "assistant" else "user",
                    "parts": [{"text": h.message}],
                })
            contents.append({"role": "user", "parts": [{"text": query.question}]})

            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={gemini_key}"
            async with httpx.AsyncClient(timeout=20.0) as client:
                resp = await client.post(
                    url,
                    json={
                        "system_instruction": {"parts": [{"text": system_prompt}]},
                        "contents": contents,
                    },
                )
                if resp.status_code == 200:
                    data = resp.json()
                    answer = data["candidates"][0]["content"]["parts"][0]["text"]
                    db.add(AIConversation(
                        farm_id=query.farm_id,
                        session_id=query.session_id,
                        role="assistant",
                        message=answer,
                        source="GEMINI_AI",
                    ))
                    db.commit()
                    return {
                        "success": True,
                        "source": "GEMINI_AI",
                        "gemini_configured": True,
                        "answer": answer,
                        "context_used": ctx,
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                else:
                    print(f"[AI] Gemini API HTTP {resp.status_code}: {resp.text[:200]}")
        except Exception as e:
            print(f"[AI] Gemini API error: {e}")

    answer = _fallback_response(query.question, ctx)
    source = "KNOWLEDGE_BASE_FALLBACK" if gemini_configured else "KNOWLEDGE_BASE_AWAITING_KEY"
    note = (
        "Gemini API call failed; answered from built-in agronomic knowledge base."
        if gemini_configured
        else "Awaiting GEMINI_API_KEY configuration in backend .env. Answered using built-in context-aware agronomic knowledge base."
    )

    db.add(AIConversation(
        farm_id=query.farm_id,
        session_id=query.session_id,
        role="assistant",
        message=answer,
        source=source,
    ))
    db.commit()

    return {
        "success": True,
        "source": source,
        "gemini_configured": gemini_configured,
        "answer": answer,
        "note": note,
        "context_used": ctx,
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/assistant/history")
async def get_history(farm_id: str = "default", session_id: str = "default", limit: int = 50, db: Session = Depends(get_session)):
    rows = (
        db.query(AIConversation)
        .filter(AIConversation.farm_id == farm_id, AIConversation.session_id == session_id)
        .order_by(AIConversation.timestamp.asc())
        .limit(limit)
        .all()
    )
    return {
        "messages": [
            {
                "id": r.id,
                "role": r.role,
                "message": r.message,
                "source": r.source,
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
            }
            for r in rows
        ]
    }


@router.delete("/assistant/history")
async def clear_history(farm_id: str = "default", session_id: str = "default", db: Session = Depends(get_session)):
    db.query(AIConversation).filter(
        AIConversation.farm_id == farm_id,
        AIConversation.session_id == session_id,
    ).delete()
    db.commit()
    return {"success": True}


@router.get("/assistant/suggestions")
async def get_suggestions(farm_id: str = "default"):
    return {
        "suggestions": [
            "Which crop should I grow on my current farm slope and soil?",
            "Should I irrigate today given current moisture and forecast?",
            "Is my soil suitable for growing maize or millet?",
            "What should I do if soil moisture is low?",
            "What farming practices are suitable for my slope?",
            "Why is my plant unhealthy and how do I prevent leaf blight?",
        ]
    }
