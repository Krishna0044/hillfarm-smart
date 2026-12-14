"""Plant Disease Detection Route — Architecture Ready (Honest Demo Mode Pending Labeled Dataset)"""
import io
from datetime import datetime
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.database.db import get_session
from app.models.db_models import DiseaseDetection, Notification

router = APIRouter()

DISEASE_INFO = {
    "Healthy": {
        "emoji": "✅",
        "pathogen": "None (Healthy Foliage)",
        "severity": "good",
        "description": "The leaf sample appears predominantly green with no severe brown/yellow lesion dominance.",
        "prevention": "Continue regular monitoring, contour spacing, and air circulation.",
        "treatment": "No treatment needed. Maintain balanced organic nutrition.",
    },
    "Leaf Blight": {
        "emoji": "🍂",
        "pathogen": "Phytophthora / Alternaria spp. (Heuristic Match)",
        "severity": "high",
        "description": "Brown or necrotic tissue coloration detected in image sample — possible fungal/bacterial blight.",
        "prevention": "Avoid overhead irrigation, prune shade canopy, and keep terrace drains clear.",
        "treatment": "Inspect physically; remove infected leaves and consult local KVK officer before applying copper fungicide.",
    },
    "Powdery Mildew": {
        "emoji": "⬜",
        "pathogen": "Erysiphales (Heuristic Match)",
        "severity": "medium",
        "description": "Pale/whitish surface reflectance detected — check undersides for powdery fungal coating.",
        "prevention": "Maintain air circulation and avoid excessive nitrogen.",
        "treatment": "Verify physically; wettable sulfur or neem oil spray may be advised after expert confirmation.",
    },
    "Nutrient Deficiency": {
        "emoji": "💛",
        "pathogen": "Chlorosis / Abiotic Stress (Heuristic Match)",
        "severity": "medium",
        "description": "Yellowing chlorosis tones detected — may indicate nitrogen, iron, or magnesium deficiency.",
        "prevention": "Conduct seasonal soil pH and NPK testing.",
        "treatment": "Check soil pH and apply targeted compost or micronutrient foliar spray after soil test.",
    },
    "Root Rot": {
        "emoji": "🟫",
        "pathogen": "Pythium / Phytophthora spp. (Heuristic Match)",
        "severity": "critical",
        "description": "Dark necrotic foliage discoloration detected — check roots for waterlogging rot.",
        "prevention": "Ensure contour drainage channels prevent standing water around root crowns.",
        "treatment": "Suspend irrigation immediately, improve drainage, and verify root health.",
    },
}


def analyze_image_demo(image_bytes: bytes) -> dict:
    """
    HONEST DEMO HEURISTIC: Basic RGB pixel color summary only.
    NOT a trained CNN / Vision classifier — awaiting labeled PlantVillage dataset.
    """
    from PIL import Image

    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    width, height = img.size
    step = max(1, min(width, height) // 24)
    pixels = [
        img.getpixel((min(x, width - 1), min(y, height - 1)))
        for y in range(0, height, step)
        for x in range(0, width, step)
    ]

    total = max(1, len(pixels))
    avg_r = sum(p[0] for p in pixels) / total
    avg_g = sum(p[1] for p in pixels) / total
    avg_b = sum(p[2] for p in pixels) / total

    if avg_g > avg_r * 1.15 and avg_g > avg_b * 1.15:
        diagnosis, confidence = "Healthy", 72.5
    elif avg_r > 170 and avg_g > 150 and avg_b < 95:
        diagnosis, confidence = "Nutrient Deficiency", 58.7
    elif avg_r > avg_g * 1.25 or (avg_r > 140 and avg_g < 100):
        diagnosis, confidence = "Leaf Blight", 61.3
    elif avg_r > 180 and avg_g > 180 and avg_b > 180:
        diagnosis, confidence = "Powdery Mildew", 55.4
    elif avg_r < 90 and avg_g < 90 and avg_b < 90:
        diagnosis, confidence = "Root Rot", 54.2
    else:
        diagnosis, confidence = "Healthy", 64.0

    return {
        "diagnosis": diagnosis,
        "confidence": confidence,
        "image_size": f"{width}x{height}",
        "analysis_method": "DEMO_RGB_HEURISTIC_AWAITING_TRAINING",
    }


@router.get("/disease/status")
async def disease_status():
    return {
        "model_trained": False,
        "status": "AWAITING_TRAINING_DATA",
        "mode": "DEMO_COLOR_HEURISTIC",
        "note": "CNN image classifier architecture is integrated, but no labeled PlantVillage/crop-disease dataset is included in this repository. Current endpoint performs basic color heuristic analysis only and must not be treated as clinical diagnosis.",
    }


@router.post("/disease/detect")
async def detect_disease(file: UploadFile = File(...), farm_id: str = "default", db: Session = Depends(get_session)):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload a valid image file (JPG, PNG, WEBP)")

    image_bytes = await file.read()
    if len(image_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="Image too large. Maximum 10MB.")

    try:
        analysis = analyze_image_demo(image_bytes)
    except Exception:
        raise HTTPException(status_code=400, detail="Could not decode uploaded image file.")

    disease = analysis["diagnosis"]
    confidence = analysis["confidence"]
    info = DISEASE_INFO.get(disease, DISEASE_INFO["Healthy"])

    rec = DiseaseDetection(
        farm_id=farm_id,
        predicted_disease=disease,
        confidence=confidence,
        status=info["severity"],
        image_filename=file.filename or "uploaded_image.jpg",
        advice=info["treatment"],
    )
    db.add(rec)

    if info["severity"] in ("high", "critical"):
        db.add(Notification(
            type="POSSIBLE_DISEASE",
            severity="warning" if info["severity"] == "high" else "critical",
            title=f"Possible Plant Disease Flagged: {disease}",
            message=f"Demo leaf color scan flagged {disease} ({confidence}% heuristic score). Verify physically in the field.",
            farm_id=farm_id,
        ))

    db.commit()

    return {
        "success": True,
        "mode": "DEMO_AWAITING_TRAINING_DATA",
        "model_trained": False,
        "disclaimer": "MODEL TRAINING PENDING: No trained plant-disease CNN is installed yet (awaiting labeled dataset such as PlantVillage). Result below is an RGB color heuristic demo only — verify physically before chemical treatment.",
        "result": {
            "disease": disease,
            "pathogen": info["pathogen"],
            "emoji": info["emoji"],
            "confidence": confidence,
            "severity": info["severity"],
            "description": info["description"],
            "prevention": info["prevention"],
            "treatment": info["treatment"],
            "image_analyzed": file.filename,
            "image_size": analysis["image_size"],
            "analysis_method": analysis["analysis_method"],
            "timestamp": datetime.utcnow().isoformat(),
        },
    }


@router.get("/disease/history")
async def disease_history(farm_id: str = "default", limit: int = 20, db: Session = Depends(get_session)):
    rows = (
        db.query(DiseaseDetection)
        .filter(DiseaseDetection.farm_id == farm_id)
        .order_by(DiseaseDetection.timestamp.desc())
        .limit(limit)
        .all()
    )
    return {
        "detections": [
            {
                "id": r.id,
                "timestamp": r.timestamp.isoformat() if r.timestamp else None,
                "farm_id": r.farm_id,
                "predicted_disease": r.predicted_disease,
                "confidence": r.confidence,
                "status": r.status,
                "image_filename": r.image_filename,
                "advice": r.advice,
            }
            for r in rows
        ],
        "count": len(rows),
    }


@router.get("/disease/info")
async def disease_info():
    return {
        "diseases": DISEASE_INFO,
        "model_status": "AWAITING_TRAINING_DATA",
        "model_note": "Pipeline ready; CNN training requires a labeled crop leaf disease dataset (e.g., PlantVillage).",
    }
