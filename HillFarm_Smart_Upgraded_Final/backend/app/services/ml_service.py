"""HillFarm Smart — ML Prediction & Agronomic Compatibility Service"""
import json
import math
from pathlib import Path
import numpy as np

try:
    import joblib
    JOBLIB_OK = True
except ImportError:
    JOBLIB_OK = False

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
MODELS_DIR = ROOT_DIR / "ml" / "saved_models"
MODEL_INFO_PATH = MODELS_DIR / "model_info.json"

_model = None
_scaler = None
_le_soil = None
_le_crop = None
_model_info = None


def _load_artifacts():
    global _model, _scaler, _le_soil, _le_crop, _model_info
    if not JOBLIB_OK:
        return False
    try:
        _model = joblib.load(MODELS_DIR / "crop_model.joblib")
        _scaler = joblib.load(MODELS_DIR / "scaler.joblib")
        _le_soil = joblib.load(MODELS_DIR / "label_encoder_soil.joblib")
        _le_crop = joblib.load(MODELS_DIR / "label_encoder_crop.joblib")
        with open(MODEL_INFO_PATH, encoding="utf-8") as f:
            _model_info = json.load(f)
        return True
    except Exception as e:
        print(f"[ML] Could not load model artifacts: {e}")
        return False


_model_loaded = _load_artifacts()

# Canonical agronomic ranges aligned with crop_dataset.csv & ICAR profiles
CROP_INFO = {
    "apple": {
        "emoji": "🍎",
        "desc": "Temperate fruit for cool highlands. Needs well-drained gentle-to-moderate slopes and winter chill.",
        "water": "medium",
        "season": "Rabi",
        "temp_range": (4, 22),
        "rain_range": (550, 1300),
        "ph_range": (5.5, 7.0),
        "max_slope": 24,
        "soils": ["Sandy Loam", "Loamy"],
    },
    "beans": {
        "emoji": "🫘",
        "desc": "Nitrogen-fixing pulse crop. Protects sloping soil while enriching nutrients.",
        "water": "low",
        "season": "Kharif",
        "temp_range": (12, 26),
        "rain_range": (450, 1100),
        "ph_range": (5.8, 7.5),
        "max_slope": 22,
        "soils": ["Loamy", "Sandy Loam"],
    },
    "cardamom": {
        "emoji": "🌿",
        "desc": "High-value spice from humid highland forests. Needs shade, organic humus, and high moisture.",
        "water": "high",
        "season": "Kharif",
        "temp_range": (14, 24),
        "rain_range": (1800, 3500),
        "ph_range": (4.8, 6.2),
        "max_slope": 32,
        "soils": ["Forest Loam", "Loamy Acidic"],
    },
    "coffee": {
        "emoji": "☕",
        "desc": "Warm humid hill crop. Deep root network stabilizes moderate hillsides under partial shade.",
        "water": "high",
        "season": "Zaid",
        "temp_range": (16, 28),
        "rain_range": (1200, 2600),
        "ph_range": (5.0, 6.5),
        "max_slope": 30,
        "soils": ["Laterite", "Forest Loam", "Loamy"],
    },
    "ginger": {
        "emoji": "🫚",
        "desc": "Valuable rhizome crop. Best on gentle slopes or level terraces to avoid topsoil erosion.",
        "water": "medium",
        "season": "Kharif",
        "temp_range": (18, 32),
        "rain_range": (1100, 2300),
        "ph_range": (5.5, 6.8),
        "max_slope": 15,
        "soils": ["Sandy Loam", "Clay Loam", "Loamy"],
    },
    "millet": {
        "emoji": "🌾",
        "desc": "Drought-tolerant hill cereal with fibrous soil-binding roots. Resilient to low rainfall.",
        "water": "low",
        "season": "Kharif",
        "temp_range": (19, 36),
        "rain_range": (350, 900),
        "ph_range": (5.0, 7.5),
        "max_slope": 25,
        "soils": ["Sandy", "Sandy Loam", "Loamy"],
    },
    "pepper": {
        "emoji": "🌶️",
        "desc": "Climbing spice vine needing warm humid air, tree support, and well-drained organic soil.",
        "water": "high",
        "season": "Zaid",
        "temp_range": (18, 33),
        "rain_range": (1500, 2900),
        "ph_range": (5.0, 6.5),
        "max_slope": 28,
        "soils": ["Laterite", "Forest Loam"],
    },
    "potato": {
        "emoji": "🥔",
        "desc": "Cool-season tuber. Needs reinforced contour terraces on steeper slopes.",
        "water": "medium",
        "season": "Rabi",
        "temp_range": (10, 23),
        "rain_range": (500, 1100),
        "ph_range": (5.0, 6.5),
        "max_slope": 15,
        "soils": ["Sandy Loam", "Loamy"],
    },
    "tea": {
        "emoji": "🍃",
        "desc": "Perennial deep-root shrub for acidic hill soils. High rainfall and good drainage required.",
        "water": "high",
        "season": "Zaid",
        "temp_range": (13, 27),
        "rain_range": (1400, 3200),
        "ph_range": (4.5, 5.6),
        "max_slope": 38,
        "soils": ["Loamy Acidic", "Forest Loam", "Laterite"],
    },
    "turmeric": {
        "emoji": "🟠",
        "desc": "Warm rhizome crop. High erosion risk on steep terrain — best on flat or gentle plots.",
        "water": "medium",
        "season": "Kharif",
        "temp_range": (20, 34),
        "rain_range": (1000, 2200),
        "ph_range": (5.4, 7.2),
        "max_slope": 16,
        "soils": ["Clay Loam", "Loamy", "Sandy Loam"],
    },
}

SOIL_ALIAS_MAP = {
    "loamy": "Loamy",
    "volcanic": "Laterite",
    "red laterite": "Laterite",
    "laterite": "Laterite",
    "clay": "Clay Loam",
    "clay-rich": "Clay Loam",
    "clay loam": "Clay Loam",
    "sandy": "Sandy",
    "sandy loam": "Sandy Loam",
    "forest loam": "Forest Loam",
    "loamy acidic": "Loamy Acidic",
    "volcanic loam": "Forest Loam",
}


def normalize_soil_type(soil_input: str, valid_classes: list) -> str:
    if not soil_input:
        return "Loamy" if "Loamy" in valid_classes else valid_classes[0]
    cleaned = soil_input.strip()
    if cleaned in valid_classes:
        return cleaned
    mapped = SOIL_ALIAS_MAP.get(cleaned.lower())
    if mapped and mapped in valid_classes:
        return mapped
    return "Loamy" if "Loamy" in valid_classes else valid_classes[0]


def _rate_compatibility(crop_name: str, payload: dict, soil_norm: str) -> dict:
    info = CROP_INFO.get(crop_name, {})
    ph = float(payload["ph"])
    temp = float(payload["temperature"])
    rain = float(payload["rainfall"])
    slope = float(payload["slope_angle"])

    ph_min, ph_max = info.get("ph_range", (5.0, 7.5))
    t_min, t_max = info.get("temp_range", (10, 32))
    r_min, r_max = info.get("rain_range", (500, 2500))
    max_slope = info.get("max_slope", 25)
    pref_soils = info.get("soils", [])

    # Soil suitability
    ph_ok = ph_min <= ph <= ph_max
    soil_match = soil_norm in pref_soils
    if soil_match and ph_ok:
        soil_suit = "Optimal"
    elif soil_match or ph_ok:
        soil_suit = "Moderate"
    else:
        soil_suit = "Low (Adjust pH/Soil)"

    # Climate suitability
    if t_min <= temp <= t_max:
        climate_suit = "Optimal"
    elif abs(temp - (t_min + t_max) / 2) <= (t_max - t_min) * 0.75:
        climate_suit = "Moderate"
    else:
        climate_suit = "Unsuitable Temp"

    # Rainfall compatibility
    if r_min <= rain <= r_max:
        rain_compat = "Compatible"
    elif rain < r_min:
        rain_compat = "Deficit (Needs Irrigation)"
    else:
        rain_compat = "Excess (Needs Drainage)"

    # Slope compatibility
    if slope <= max_slope * 0.75:
        slope_compat = "Ideal"
    elif slope <= max_slope:
        slope_compat = "Terracing Advised"
    else:
        slope_compat = f"Exceeds Safe Limit ({max_slope}°)"

    reasons = []
    if soil_match:
        reasons.append(f"thrives in {soil_norm} soil")
    if ph_ok:
        reasons.append(f"pH {ph:.1f} fits {ph_min}–{ph_max}")
    if t_min <= temp <= t_max:
        reasons.append(f"temp {temp:.1f}°C is within {t_min}–{t_max}°C")
    if r_min <= rain <= r_max:
        reasons.append(f"rainfall {rain:.0f}mm matches water demand")
    if slope > max_slope:
        reasons.append(f"WARNING: {slope:.0f}° slope exceeds recommended max {max_slope}°")
    else:
        reasons.append(f"{slope:.0f}° slope is manageable (max {max_slope}°)")

    explanation = "; ".join(reasons).capitalize() + "."
    return {
        "soil_suitability": soil_suit,
        "climate_suitability": climate_suit,
        "rainfall_compatibility": rain_compat,
        "slope_compatibility": slope_compat,
        "max_safe_slope": max_slope,
        "optimal_ph": f"{ph_min}–{ph_max}",
        "explanation": explanation,
    }


def _validate_inputs(payload: dict) -> list:
    warnings = []
    ph = float(payload["ph"])
    slope = float(payload["slope_angle"])
    rain = float(payload["rainfall"])
    temp = float(payload["temperature"])
    n, p, k = float(payload["N"]), float(payload["P"]), float(payload["K"])

    if ph < 4.2:
        warnings.append(f"Severely acidic soil (pH {ph:.1f}). Agricultural lime amendment is strongly advised.")
    elif ph > 7.8:
        warnings.append(f"Alkaline soil (pH {ph:.1f}) is uncommon in hill zones; most hill spices prefer pH 4.5–6.8.")
    if slope > 30:
        warnings.append(f"Very steep slope ({slope:.0f}°). High erosion/landslide risk — prioritize deep-rooted perennials or forest cover with geotechnical review.")
    elif slope > 20:
        warnings.append(f"Steep slope ({slope:.0f}°). Bench terracing or contour bunding is strongly recommended.")
    if rain < 400:
        warnings.append(f"Low annual rainfall ({rain:.0f}mm). Only drought-tolerant crops (millet) or irrigated plots are viable.")
    elif rain > 3500:
        warnings.append(f"Extreme rainfall ({rain:.0f}mm). Construct storm drainage trenches to prevent root rot.")
    if temp < 5 or temp > 38:
        warnings.append(f"Extreme temperature ({temp:.1f}°C) outside typical crop comfort bounds.")
    if n < 15 or p < 10 or k < 15:
        warnings.append("Very low soil macronutrients (NPK) detected; soil enrichment/composting recommended.")
    return warnings


def predict_crops(payload: dict) -> dict:
    """Returns top-5 crop recommendations with probabilities, compatibility, and explanations."""
    warnings = _validate_inputs(payload)

    if not _model_loaded or _model is None:
        return _fallback_predict(payload, warnings)

    try:
        soil_classes = list(_le_soil.classes_)
        soil_norm = normalize_soil_type(payload.get("soil_type", "Sandy Loam"), soil_classes)
        soil_enc = _le_soil.transform([soil_norm])[0]

        X = np.array([[
            float(payload["N"]), float(payload["P"]), float(payload["K"]),
            float(payload["temperature"]), float(payload["humidity"]),
            float(payload["ph"]), float(payload["rainfall"]),
            float(payload["slope_angle"]), float(soil_enc),
        ]])
        X_scaled = _scaler.transform(X)
        proba = _model.predict_proba(X_scaled)[0]
        top5_idx = np.argsort(proba)[::-1][:5]

        top5 = []
        for rank, idx in enumerate(top5_idx):
            crop_name = _le_crop.classes_[idx]
            info = CROP_INFO.get(crop_name, {})
            compat = _rate_compatibility(crop_name, payload, soil_norm)
            top5.append({
                "rank": rank + 1,
                "crop": crop_name,
                "emoji": info.get("emoji", "🌱"),
                "score": round(float(proba[idx]) * 100, 1),
                "description": info.get("desc", ""),
                "water_need": info.get("water", "medium"),
                "best_season": info.get("season", ""),
                **compat,
            })

        best = top5[0] if top5 else {}
        return {
            "success": True,
            "source": "ML_MODEL",
            "model_name": _model_info.get("model_name", "Random Forest"),
            "model_accuracy": _model_info.get("best_model", {}).get("accuracy", 0),
            "normalized_soil_type": soil_norm,
            "top_crop": best.get("crop", "unknown"),
            "best_crop": best,
            "top5": top5,
            "validation_warnings": warnings,
            "input_summary": {**payload, "soil_type": soil_norm},
            "disclaimer": "Scores represent Random Forest class probabilities trained on the 800-record HillFarm ICAR dataset. Verify locally with agricultural officers.",
        }
    except Exception as e:
        return {"success": False, "error": str(e), "source": "ERROR"}


def _fallback_predict(payload: dict, warnings: list) -> dict:
    profiles_path = ROOT_DIR / "model_profiles.json"
    if not profiles_path.exists():
        return {"success": False, "error": "Model not trained yet. Run ml/training/train_model.py first.", "source": "ERROR"}

    with open(profiles_path, encoding="utf-8") as f:
        profiles = json.load(f)

    def gaussian_score(val, mean, std):
        if std == 0:
            return 1.0 if val == mean else 0.0
        return math.exp(-0.5 * ((val - mean) / std) ** 2)

    scores = {}
    for crop, feats in profiles.items():
        s = 0.0
        for feat in ["N", "P", "K", "temperature", "humidity", "ph", "rainfall", "slope_angle"]:
            key = feat if feat in payload else feat.lower()
            if feat in feats and key in payload:
                s += gaussian_score(float(payload[key]), feats[feat]["mean"], feats[feat]["std"])
        scores[crop] = s / max(1, len(feats))

    top5_pairs = sorted(scores.items(), key=lambda x: x[1], reverse=True)[:5]
    total = sum(s for _, s in top5_pairs) or 1.0
    soil_norm = normalize_soil_type(payload.get("soil_type", "Loamy"), list(SOIL_ALIAS_MAP.values()))

    result = []
    for rank, (crop, score) in enumerate(top5_pairs):
        info = CROP_INFO.get(crop, {})
        compat = _rate_compatibility(crop, payload, soil_norm)
        result.append({
            "rank": rank + 1,
            "crop": crop,
            "emoji": info.get("emoji", "🌱"),
            "score": round(score / total * 100, 1),
            "description": info.get("desc", ""),
            "water_need": info.get("water", "medium"),
            "best_season": info.get("season", ""),
            **compat,
        })

    return {
        "success": True,
        "source": "STATISTICAL_FALLBACK",
        "model_name": "Gaussian Scoring (Fallback)",
        "model_accuracy": None,
        "normalized_soil_type": soil_norm,
        "top_crop": result[0]["crop"] if result else "unknown",
        "best_crop": result[0] if result else {},
        "top5": result,
        "validation_warnings": warnings,
        "input_summary": payload,
        "disclaimer": "Statistical fallback active. Run ml/training/train_model.py to enable the trained scikit-learn model.",
    }


def get_model_info() -> dict:
    if _model_info:
        # Also include dataset crop distribution if dataset exists
        dataset_dist = {}
        csv_path = ROOT_DIR / "crop_dataset.csv"
        if csv_path.exists():
            try:
                import pandas as pd
                df = pd.read_csv(csv_path)
                dataset_dist = {str(k): int(v) for k, v in df["crop"].value_counts().items()}
            except Exception:
                pass
        return {**_model_info, "model_loaded": _model_loaded, "dataset_distribution": dataset_dist}
    return {
        "status": "not_trained",
        "message": "Run ml/training/train_model.py to train the ML model.",
        "model_loaded": _model_loaded,
    }
