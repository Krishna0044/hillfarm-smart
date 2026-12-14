"""
HillFarm Smart - Crop Recommendation ML Model Training
======================================================
Trains and evaluates RandomForestClassifier, DecisionTreeClassifier,
and GradientBoostingClassifier on crop_dataset.csv.
Exports best model, encoders, scalers, evaluation metrics, and plots.
"""

import os
import sys
import json
import warnings
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
import joblib

from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_score
from sklearn.preprocessing import StandardScaler, LabelEncoder
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    confusion_matrix, classification_report
)

warnings.filterwarnings('ignore')

# ── Paths Configuration ────────────────────────────────────────────────────────
BASE_DIR = Path(r"c:\Users\HP\Downloads\HillFarm_Smart_Live_Weather_MultiLocation_Final (1) 2\HillFarm_Smart_Live_Weather_MultiLocation_Final (1)").resolve()

# Fallback to relative path if directory structure moved
if not BASE_DIR.exists():
    BASE_DIR = Path(__file__).resolve().parent.parent.parent

DATASET_CANDIDATES = [
    BASE_DIR / "crop_dataset.csv",
    BASE_DIR / "ml" / "datasets" / "crop_dataset.csv",
    Path(__file__).resolve().parent.parent / "datasets" / "crop_dataset.csv",
    Path("../../crop_dataset.csv").resolve()
]

DATASET_PATH = None
for candidate in DATASET_CANDIDATES:
    if candidate.exists():
        DATASET_PATH = candidate
        break

SAVED_MODELS_DIR = BASE_DIR / "ml" / "saved_models"
EVALUATION_DIR = BASE_DIR / "ml" / "evaluation"
SAVED_MODELS_DIR.mkdir(parents=True, exist_ok=True)
EVALUATION_DIR.mkdir(parents=True, exist_ok=True)

FEATURE_COLS_RAW = ['N', 'P', 'K', 'temperature', 'humidity', 'ph', 'rainfall', 'slope_angle']
CATEGORICAL_COL = 'soil_type'
TARGET_COL = 'crop'
RANDOM_STATE = 42


def load_and_clean_data(dataset_path):
    print("=" * 70)
    print("STEP 1: LOADING & CLEANING DATA")
    print("=" * 70)
    print(f"Loading dataset from: {dataset_path}")
    df = pd.read_csv(dataset_path)
    
    print(f"Initial shape: {df.shape[0]} rows, {df.shape[1]} columns")
    print(f"Columns: {list(df.columns)}")
    
    # Check missing values
    missing = df.isnull().sum()
    print("\nMissing values per column:")
    print(missing)
    if missing.sum() > 0:
        print(f"Dropping {missing.sum()} rows with missing values...")
        df = df.dropna()
    else:
        print("No missing values found.")
        
    # Check duplicates
    duplicates = df.duplicated().sum()
    print(f"\nDuplicate rows found: {duplicates}")
    if duplicates > 0:
        print(f"Dropping {duplicates} duplicate rows...")
        df = df.drop_duplicates()
    else:
        print("No duplicate rows found.")
        
    print(f"Cleaned dataset shape: {df.shape}")
    print("\nClass distribution (crop):")
    print(df[TARGET_COL].value_counts())
    print("\nSoil type distribution:")
    print(df[CATEGORICAL_COL].value_counts())
    
    return df


def preprocess_data(df):
    print("\n" + "=" * 70)
    print("STEP 2: ENCODING & FEATURE PREPARATION")
    print("=" * 70)
    
    # Encode soil_type
    le_soil = LabelEncoder()
    df['soil_type_encoded'] = le_soil.fit_transform(df[CATEGORICAL_COL].astype(str))
    print(f"Encoded soil types ({len(le_soil.classes_)}): {list(le_soil.classes_)}")
    
    # Encode target crop
    le_crop = LabelEncoder()
    df['crop_encoded'] = le_crop.fit_transform(df[TARGET_COL].astype(str))
    print(f"Encoded crops ({len(le_crop.classes_)}): {list(le_crop.classes_)}")
    
    feature_names = FEATURE_COLS_RAW + ['soil_type_encoded']
    X = df[feature_names].values
    y = df['crop_encoded'].values
    
    # Features for model_info.json (using 'soil_type' label as requested)
    features_info = FEATURE_COLS_RAW + ['soil_type']
    
    print(f"Feature matrix shape: {X.shape}")
    print(f"Target vector shape: {y.shape}")
    
    # 80/20 train/test split with stratification
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.20, random_state=RANDOM_STATE, stratify=y
    )
    print(f"\nTrain set: {X_train.shape[0]} samples")
    print(f"Test set:  {X_test.shape[0]} samples")
    
    # Fit StandardScaler ONLY on X_train, transform X_test (NO leakage)
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    print("StandardScaler fitted on X_train and applied to X_train and X_test without leakage.")
    
    return (X, y, X_train, X_test, y_train, y_test,
            X_train_scaled, X_test_scaled, scaler,
            le_soil, le_crop, feature_names, features_info)


def train_and_compare_models(X, y, X_train_scaled, X_test_scaled, y_train, y_test, le_crop):
    print("\n" + "=" * 70)
    print("STEP 3: MODEL TRAINING & COMPARISON")
    print("=" * 70)
    
    models = {
        "Random Forest": RandomForestClassifier(n_estimators=200, random_state=RANDOM_STATE),
        "Decision Tree": DecisionTreeClassifier(max_depth=10, random_state=RANDOM_STATE),
        "Gradient Boosting": GradientBoostingClassifier(n_estimators=200, random_state=RANDOM_STATE)
    }
    
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    results = {}
    
    for name, model in models.items():
        print(f"\n--- Training: {name} ---")
        # Fit on training data
        model.fit(X_train_scaled, y_train)
        
        # Predictions
        y_train_pred = model.predict(X_train_scaled)
        y_test_pred = model.predict(X_test_scaled)
        
        # Test Metrics
        test_acc = accuracy_score(y_test, y_test_pred)
        train_acc = accuracy_score(y_train, y_train_pred)
        prec = precision_score(y_test, y_test_pred, average='weighted', zero_division=0)
        rec = recall_score(y_test, y_test_pred, average='weighted', zero_division=0)
        f1 = f1_score(y_test, y_test_pred, average='weighted', zero_division=0)
        cm = confusion_matrix(y_test, y_test_pred)
        
        # 5-fold Stratified Cross-Validation using Pipeline (avoid leakage across folds)
        pipeline = Pipeline([
            ('scaler', StandardScaler()),
            ('clf', model.__class__(**model.get_params()))
        ])
        cv_scores = cross_val_score(pipeline, X, y, cv=cv, scoring='accuracy', n_jobs=-1)
        cv_mean = float(cv_scores.mean())
        cv_std = float(cv_scores.std())
        
        overfit_gap = train_acc - test_acc
        
        print(f"  Test Accuracy   : {test_acc:.4f} ({test_acc*100:.2f}%)")
        print(f"  Train Accuracy  : {train_acc:.4f} ({train_acc*100:.2f}%)")
        print(f"  Overfitting Gap : {overfit_gap:.4f}")
        print(f"  Weighted Prec   : {prec:.4f}")
        print(f"  Weighted Recall : {rec:.4f}")
        print(f"  Weighted F1     : {f1:.4f}")
        print(f"  5-Fold CV Acc   : {cv_mean:.4f} ± {cv_std:.4f}")
        
        results[name] = {
            "model": model,
            "test_accuracy": float(test_acc),
            "train_accuracy": float(train_acc),
            "overfit_gap": float(overfit_gap),
            "precision": float(prec),
            "recall": float(rec),
            "f1_score": float(f1),
            "cv_mean": round(cv_mean, 4),
            "cv_std": round(cv_std, 4),
            "confusion_matrix": cm,
            "y_test_pred": y_test_pred,
            "y_test": y_test
        }
        
    # Select best model by test accuracy (tie-break by cv_mean)
    best_name = max(results, key=lambda k: (results[k]["test_accuracy"], results[k]["cv_mean"]))
    print(f"\n=======================================================")
    print(f"SELECTED BEST MODEL: {best_name} (Test Accuracy: {results[best_name]['test_accuracy']:.4f})")
    print(f"=======================================================")
    
    return results, best_name


def save_evaluation_artifacts(results, best_name, le_crop, features_info):
    print("\n" + "=" * 70)
    print("STEP 4: GENERATING & SAVING EVALUATION ARTIFACTS")
    print("=" * 70)
    
    best_res = results[best_name]
    best_model = best_res["model"]
    crop_classes = list(le_crop.classes_)
    
    # 1. Confusion Matrix Heatmap
    cm = best_res["confusion_matrix"]
    plt.figure(figsize=(10, 8))
    sns.heatmap(cm, annot=True, fmt='d', cmap='YlGn',
                xticklabels=crop_classes, yticklabels=crop_classes,
                linewidths=0.5, cbar=True)
    plt.title(f'Confusion Matrix — {best_name}\nAccuracy: {best_res["test_accuracy"]*100:.1f}%', fontsize=14, pad=12)
    plt.xlabel('Predicted Crop', fontsize=12)
    plt.ylabel('Actual Crop', fontsize=12)
    plt.xticks(rotation=45, ha='right', fontsize=10)
    plt.yticks(rotation=0, fontsize=10)
    plt.tight_layout()
    cm_path = EVALUATION_DIR / "confusion_matrix.png"
    plt.savefig(cm_path, dpi=150)
    plt.close()
    print(f"  [+] Saved confusion matrix: {cm_path}")
    
    # 2. Feature Importance Plot
    fi_dict = {}
    if hasattr(best_model, 'feature_importances_'):
        importances = best_model.feature_importances_
        fi_df = pd.DataFrame({
            'Feature': features_info,
            'Importance': importances
        }).sort_values('Importance', ascending=True)
        
        plt.figure(figsize=(9, 5))
        norm_imp = fi_df['Importance'] / fi_df['Importance'].max()
        colors = plt.cm.YlGn(0.3 + 0.7 * norm_imp)
        bars = plt.barh(fi_df['Feature'], fi_df['Importance'], color=colors, edgecolor='darkgreen', linewidth=0.8)
        plt.xlabel('Relative Importance Score', fontsize=11)
        plt.title(f'Feature Importance — {best_name}', fontsize=13, pad=10)
        plt.gca().spines[['top', 'right']].set_visible(False)
        for bar in bars:
            width = bar.get_width()
            plt.text(width + 0.005, bar.get_y() + bar.get_height() / 2,
                     f'{width:.3f}', ha='left', va='center', fontsize=9)
        plt.tight_layout()
        fi_path = EVALUATION_DIR / "feature_importance.png"
        plt.savefig(fi_path, dpi=150)
        plt.close()
        print(f"  [+] Saved feature importance plot: {fi_path}")
        
        for feat, imp in zip(features_info, importances):
            fi_dict[feat] = round(float(imp), 4)
    else:
        # Default equal weighting if no feature_importances_
        for feat in features_info:
            fi_dict[feat] = round(1.0 / len(features_info), 4)
            
    # 3. Model Comparison CSV
    comparison_rows = []
    for name, res in results.items():
        comparison_rows.append({
            "name": name,
            "test_accuracy": round(res["test_accuracy"], 4),
            "train_accuracy": round(res["train_accuracy"], 4),
            "cv_mean": round(res["cv_mean"], 4),
            "cv_std": round(res["cv_std"], 4),
            "precision": round(res["precision"], 4),
            "recall": round(res["recall"], 4),
            "f1_score": round(res["f1_score"], 4),
            "overfit_gap": round(res["overfit_gap"], 4)
        })
    comparison_df = pd.DataFrame(comparison_rows)
    comp_csv_path = EVALUATION_DIR / "model_comparison.csv"
    comparison_df.to_csv(comp_csv_path, index=False)
    print(f"  [+] Saved model comparison CSV: {comp_csv_path}")
    
    # 4. Classification Report Text File
    report_text = classification_report(
        best_res["y_test"], best_res["y_test_pred"],
        target_names=crop_classes, digits=4
    )
    report_path = EVALUATION_DIR / "classification_report.txt"
    with open(report_path, "w") as f:
        f.write(f"HillFarm Smart - Crop Recommendation Model Evaluation\n")
        f.write(f"Model: {best_name}\n")
        f.write(f"Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"Test Accuracy: {best_res['test_accuracy']:.4f}\n")
        f.write(f"Weighted F1 Score: {best_res['f1_score']:.4f}\n")
        f.write(f"5-Fold CV Accuracy: {best_res['cv_mean']:.4f} ± {best_res['cv_std']:.4f}\n\n")
        f.write("Classification Report:\n")
        f.write("=" * 65 + "\n")
        f.write(report_text)
        f.write("\n" + "=" * 65 + "\n")
    print(f"  [+] Saved classification report: {report_path}")
    
    return fi_dict, comparison_rows, report_text


def save_model_artifacts(results, best_name, scaler, le_soil, le_crop, features_info, fi_dict, comparison_rows, total_samples):
    print("\n" + "=" * 70)
    print("STEP 5: SAVING MODEL ARTIFACTS")
    print("=" * 70)
    
    best_res = results[best_name]
    best_model = best_res["model"]
    
    # 1. crop_model.joblib
    model_file = SAVED_MODELS_DIR / "crop_model.joblib"
    joblib.dump(best_model, model_file)
    print(f"  [+] Saved model: {model_file}")
    
    # 2. scaler.joblib
    scaler_file = SAVED_MODELS_DIR / "scaler.joblib"
    joblib.dump(scaler, scaler_file)
    print(f"  [+] Saved scaler: {scaler_file}")
    
    # 3. label_encoder_soil.joblib
    soil_file = SAVED_MODELS_DIR / "label_encoder_soil.joblib"
    joblib.dump(le_soil, soil_file)
    print(f"  [+] Saved soil label encoder: {soil_file}")
    
    # 4. label_encoder_crop.joblib
    crop_file = SAVED_MODELS_DIR / "label_encoder_crop.joblib"
    joblib.dump(le_crop, crop_file)
    print(f"  [+] Saved crop label encoder: {crop_file}")
    
    # 5. model_info.json
    model_comparison_formatted = [
        {
            "name": row["name"],
            "test_accuracy": row["test_accuracy"],
            "train_accuracy": row["train_accuracy"],
            "cv_mean": row["cv_mean"]
        }
        for row in comparison_rows
    ]
    
    model_info = {
        "model_name": best_name,
        "training_date": datetime.now().strftime("%Y-%m-%d"),
        "dataset_size": total_samples,
        "num_classes": len(le_crop.classes_),
        "features": features_info,
        "crops": list(le_crop.classes_),
        "best_model": {
            "name": best_name,
            "accuracy": round(best_res["test_accuracy"], 4),
            "precision": round(best_res["precision"], 4),
            "recall": round(best_res["recall"], 4),
            "f1_score": round(best_res["f1_score"], 4),
            "cv_mean": round(best_res["cv_mean"], 4),
            "cv_std": round(best_res["cv_std"], 4),
            "train_accuracy": round(best_res["train_accuracy"], 4)
        },
        "model_comparison": model_comparison_formatted,
        "feature_importance": fi_dict,
        "soil_classes": list(le_soil.classes_),
        "crop_classes": list(le_crop.classes_)
    }
    
    info_file = SAVED_MODELS_DIR / "model_info.json"
    with open(info_file, "w") as f:
        json.dump(model_info, f, indent=2)
    print(f"  [+] Saved model info JSON: {info_file}")
    
    return model_info


def run_sample_predictions(best_model, scaler, le_soil, le_crop):
    print("\n" + "=" * 70)
    print("STEP 6: RUNNING VERIFICATION SAMPLE PREDICTIONS")
    print("=" * 70)
    
    test_inputs = [
        {
            "desc": "Input 1: Tea conditions (cool, humid, acidic)",
            "data": {"N": 65, "P": 45, "K": 35, "temperature": 18.0, "humidity": 85.0,
                     "ph": 4.8, "rainfall": 2100.0, "slope_angle": 25.0, "soil_type": "Loamy Acidic"}
        },
        {
            "desc": "Input 2: Millet conditions (dry, warm)",
            "data": {"N": 45, "P": 25, "K": 30, "temperature": 30.0, "humidity": 45.0,
                     "ph": 6.8, "rainfall": 550.0, "slope_angle": 12.0, "soil_type": "Sandy"}
        },
        {
            "desc": "Input 3: Cardamom conditions (high rainfall, humid)",
            "data": {"N": 55, "P": 40, "K": 55, "temperature": 18.5, "humidity": 92.0,
                     "ph": 5.2, "rainfall": 2800.0, "slope_angle": 20.0, "soil_type": "Forest Loam"}
        }
    ]
    
    for item in test_inputs:
        d = item["data"]
        soil_enc = le_soil.transform([d["soil_type"]])[0]
        raw_vec = np.array([[d["N"], d["P"], d["K"], d["temperature"], d["humidity"],
                             d["ph"], d["rainfall"], d["slope_angle"], soil_enc]])
        scaled_vec = scaler.transform(raw_vec)
        
        proba = best_model.predict_proba(scaled_vec)[0]
        top5_indices = np.argsort(proba)[::-1][:5]
        
        print(f"\n{item['desc']}")
        print(f"  Conditions: N={d['N']}, P={d['P']}, K={d['K']}, Temp={d['temperature']}°C, "
              f"Hum={d['humidity']}%, pH={d['ph']}, Rain={d['rainfall']}mm, Slope={d['slope_angle']}°, Soil={d['soil_type']}")
        print("  Top-5 Recommended Crops:")
        for rank, idx in enumerate(top5_indices, 1):
            crop = le_crop.classes_[idx]
            conf = proba[idx] * 100.0
            print(f"    {rank}. {crop:<15} ({conf:5.1f}%)")


def main():
    if not DATASET_PATH or not DATASET_PATH.exists():
        print(f"ERROR: Dataset not found in any candidate path!")
        sys.exit(1)
        
    df = load_and_clean_data(DATASET_PATH)
    (X, y, X_train, X_test, y_train, y_test,
     X_train_scaled, X_test_scaled, scaler,
     le_soil, le_crop, feature_names, features_info) = preprocess_data(df)
    
    results, best_name = train_and_compare_models(
        X, y, X_train_scaled, X_test_scaled, y_train, y_test, le_crop
    )
    
    fi_dict, comparison_rows, report_text = save_evaluation_artifacts(
        results, best_name, le_crop, features_info
    )
    
    model_info = save_model_artifacts(
        results, best_name, scaler, le_soil, le_crop, features_info,
        fi_dict, comparison_rows, len(df)
    )
    
    run_sample_predictions(results[best_name]["model"], scaler, le_soil, le_crop)
    
    print("\n" + "=" * 70)
    print("TRAINING PIPELINE COMPLETE SUCCESSFULLY!")
    print("=" * 70)


if __name__ == "__main__":
    main()
