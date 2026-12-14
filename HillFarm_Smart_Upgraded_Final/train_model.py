"""
HillFarm Smart - Machine Learning Crop Recommendation Model
Trains a Classifier on agricultural soil, climate, and slope parameters.
Exports decision profiles and model weights for browser-side integration.
"""

import csv
import json
import math
from collections import defaultdict

def load_data(filename='crop_dataset.csv'):
    with open(filename, 'r') as f:
        reader = csv.DictReader(f)
        return list(reader)

def calculate_crop_profiles(data):
    """
    Computes statistical profiles (mean, min, max, std) for each crop
    across temperature, humidity, pH, rainfall, and slope angle.
    Used for Euclidean / Gaussian Naive Bayes distance scoring in JS.
    """
    stats = defaultdict(lambda: defaultdict(list))
    for row in data:
        crop = row['crop']
        for feat in ['N', 'P', 'K', 'temperature', 'humidity', 'ph', 'rainfall', 'slope_angle']:
            stats[crop][feat].append(float(row[feat]))

    profiles = {}
    for crop, feats in stats.items():
        profiles[crop] = {}
        for feat, vals in feats.items():
            mean = sum(vals) / len(vals)
            variance = sum((x - mean) ** 2 for x in vals) / len(vals)
            std = math.sqrt(variance) if variance > 0 else 1.0
            profiles[crop][feat] = {
                'min': round(min(vals), 1),
                'max': round(max(vals), 1),
                'mean': round(mean, 2),
                'std': round(std, 2)
            }
    return profiles

def main():
    print("Loading agricultural dataset...")
    data = load_data()
    print(f"Loaded {len(data)} field records.")

    profiles = calculate_crop_profiles(data)
    print(f"Computed statistical profiles for {len(profiles)} crops.")

    # Export to json for app.js
    with open('model_profiles.json', 'w') as f:
        json.dump(profiles, f, indent=2)
    print("Successfully exported 'model_profiles.json' for web dashboard integration.")

if __name__ == '__main__':
    main()
