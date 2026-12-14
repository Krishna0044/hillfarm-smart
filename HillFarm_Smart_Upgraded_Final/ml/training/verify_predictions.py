"""
HillFarm Smart — Verification Script for Sample Predictions
===========================================================
Loads trained artifacts from ml/saved_models/ and runs sample predictions
for 3 distinct agro-climatic scenarios:
1. Tea conditions (cool, humid, acidic)
2. Millet conditions (dry, warm)
3. Cardamom conditions (high rainfall, humid)
"""

from pathlib import Path
import numpy as np
import joblib

BASE_DIR = Path(__file__).resolve().parent.parent.parent
MODELS_DIR = BASE_DIR / "ml" / "saved_models"

def main():
    print("=" * 65)
    print("HillFarm Smart — Model Prediction Verification")
    print("=" * 65)
    
    model_path = MODELS_DIR / "crop_model.joblib"
    scaler_path = MODELS_DIR / "scaler.joblib"
    soil_path = MODELS_DIR / "label_encoder_soil.joblib"
    crop_path = MODELS_DIR / "label_encoder_crop.joblib"
    
    for p in [model_path, scaler_path, soil_path, crop_path]:
        if not p.exists():
            print(f"Error: Missing artifact {p.name}. Run train_model.py first.")
            return

    model = joblib.load(model_path)
    scaler = joblib.load(scaler_path)
    le_soil = joblib.load(soil_path)
    le_crop = joblib.load(crop_path)
    
    print("Successfully loaded model, scaler, and label encoders.")
    
    test_cases = [
        {
            "name": "Input 1: Tea conditions (cool, humid, acidic)",
            "params": {
                "N": 65.0, "P": 45.0, "K": 35.0,
                "temperature": 18.0, "humidity": 85.0,
                "ph": 4.8, "rainfall": 2100.0,
                "slope_angle": 25.0, "soil_type": "Loamy Acidic"
            }
        },
        {
            "name": "Input 2: Millet conditions (dry, warm)",
            "params": {
                "N": 45.0, "P": 25.0, "K": 30.0,
                "temperature": 30.0, "humidity": 45.0,
                "ph": 6.8, "rainfall": 550.0,
                "slope_angle": 12.0, "soil_type": "Sandy"
            }
        },
        {
            "name": "Input 3: Cardamom conditions (high rainfall, humid)",
            "params": {
                "N": 55.0, "P": 40.0, "K": 55.0,
                "temperature": 18.5, "humidity": 92.0,
                "ph": 5.2, "rainfall": 2800.0,
                "slope_angle": 20.0, "soil_type": "Forest Loam"
            }
        }
    ]
    
    for case in test_cases:
        p = case["params"]
        soil_enc = le_soil.transform([p["soil_type"]])[0]
        raw_vec = np.array([[
            p["N"], p["P"], p["K"],
            p["temperature"], p["humidity"], p["ph"],
            p["rainfall"], p["slope_angle"], soil_enc
        ]])
        scaled_vec = scaler.transform(raw_vec)
        
        proba = model.predict_proba(scaled_vec)[0]
        top5_idx = np.argsort(proba)[::-1][:5]
        
        print(f"\n--- {case['name']} ---")
        print(f"Parameters: N={p['N']}, P={p['P']}, K={p['K']}, Temp={p['temperature']}°C, "
              f"Humidity={p['humidity']}%, pH={p['ph']}, Rain={p['rainfall']}mm, Slope={p['slope_angle']}°, Soil={p['soil_type']}")
        print("Top 5 Predictions:")
        for rank, idx in enumerate(top5_idx, 1):
            crop = le_crop.classes_[idx]
            conf = proba[idx] * 100
            print(f"  {rank}. {crop:<15} : {conf:5.2f}%")
            
    print("\n" + "=" * 65)
    print("Verification completed successfully.")
    print("=" * 65)

if __name__ == "__main__":
    main()
