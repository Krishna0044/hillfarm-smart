# HillFarm Smart — Crop Recommendation Dataset Documentation

## 1. Dataset Overview

The **HillFarm Smart Agricultural Dataset** is a curated, ICAR-aligned multi-parameter agro-ecological dataset designed specifically for precision agriculture in hilly and mountainous terrains. It combines chemical soil properties, microclimatic factors, terrain geomorphology (slope angle), and pedological classifications to recommend optimal crops for sustainable hill farming.

- **File Name:** `crop_dataset.csv`
- **Location:** Project Root & `ml/datasets/crop_dataset.csv`
- **Source Reference:** `HillFarm_Smart_Dataset_ICAR.xlsx`
- **Total Records:** 800 observations
- **Target Classes:** 10 hill agriculture crops
- **Class Balance:** Perfectly balanced (80 samples per crop, 10.0% each)
- **Data Completeness:** 100% complete — zero missing values (`NaN`), zero duplicates

---

## 2. Feature Schema & Definitions

The dataset comprises **9 input features** (8 numeric, 1 categorical) and **1 categorical target label**:

| Feature Name | Type | Unit | Range in Dataset | Agricultural Significance |
| :--- | :--- | :--- | :--- | :--- |
| **`N`** | Numeric (Float) | kg/ha | 15.2 – 120.0 | **Available Soil Nitrogen**: Promotes vegetative growth, leafy biomass, and chlorophyll synthesis. Crucial for tea, leafy vegetables, and high-nitrogen feeders like coffee and potato. |
| **`P`** | Numeric (Float) | kg/ha | 11.6 – 70.0 | **Available Soil Phosphorus**: Stimulates early root development, flowering, and seed formation. Essential for legumes (beans) and tuber crops (potato). |
| **`K`** | Numeric (Float) | kg/ha | 20.7 – 139.6 | **Available Soil Potassium**: Enhances disease resistance, water-use efficiency, starch synthesis, and rhizome/tuber swelling (potato, turmeric, ginger). |
| **`temperature`** | Numeric (Float) | °C | 4.3 – 35.6 | **Ambient Mean Temperature**: Regulates phenological stages and transpiration. Ranges from temperate montane climates (apple: 4–20°C) to tropical/subtropical warm hills (turmeric, millet: 25–35°C). |
| **`humidity`** | Numeric (Float) | % | 30.0 – 97.7 | **Relative Humidity**: Dictates fungal vulnerability, transpiration rate, and atmospheric moisture. High humidity (>80%) is required for cardamom and pepper. |
| **`ph`** | Numeric (Float) | pH scale | 4.5 – 7.49 | **Soil Reaction / Acidity**: Governs nutrient availability and microbial activity. Strongly acidic soils (4.5–5.5) support tea and cardamom; neutral to slightly acidic soils (5.5–7.2) support beans, potato, and millet. |
| **`rainfall`** | Numeric (Float) | mm/year | 402.8 – 3497.8 | **Annual Precipitation / Water Availability**: High rainfall (>2000 mm) sustains rainforest crops (cardamom, pepper, tea), while semi-arid conditions (<800 mm) support millet. |
| **`slope_angle`** | Numeric (Float) | Degrees (°) | 0.0 – 37.7 | **Terrain Gradient / Hill Slope**: Fundamental constraint in hill agriculture. Steep slopes (>20°) require perennial deep-rooted crops (tea, cardamom, coffee) to prevent landslides; gentle slopes (<10°) accommodate root crops (potato, turmeric, ginger) to minimize erosion. |
| **`soil_type`** | Categorical (String) | N/A | 7 Categories | **Pedological Soil Group**: Defines soil texture, drainage capacity, moisture retention, and mineral structure. |
| **`crop`** *(Target)* | Categorical (String) | N/A | 10 Classes | **Recommended Crop**: Target classification label. |

---

## 3. Soil Type Categories

The `soil_type` categorical variable comprises 7 distinct soil types documented in Indian hill agricultural zones:

1. **Clay Loam**: High moisture retention and nutrient holding capacity; ideal for rhizomes (turmeric).
2. **Forest Loam**: Humus-rich, acidic, well-draining organic soil under forest canopy; native habitat for cardamom.
3. **Laterite**: Iron and aluminum-rich weathered red soils; typical for high-rainfall tropical hillsides (coffee, pepper).
4. **Loamy**: Well-balanced texture with excellent drainage and aeration; ideal for pulses (beans).
5. **Loamy Acidic**: Low pH (<5.5), high organic matter; classic soil for high-altitude tea gardens.
6. **Sandy**: High drainage, low water retention, low fertility; suitable for hardy drought-resistant cereals (millet).
7. **Sandy Loam**: Porous, light-to-medium texture allowing easy tuber/rhizome expansion; ideal for potato, apple, and ginger.

---

## 4. Crop Profiles & Agro-Ecological Requirements

The 10 crops in the dataset represent diverse economic, nutritional, and soil-conservation functions across hill ecologies:

### 1. **Apple (`apple`)**
- **Optimal Conditions:** Low temperatures (mean ~14°C, down to 4°C for winter chilling), moderate rainfall (600–1200 mm), moderate humidity (50–70%).
- **Terrain & Soil:** Gentle to moderate slopes (5–20°), well-drained Sandy Loam soils.
- **Ecological Role:** High-value temperate orchard fruit providing perennial soil stabilization.

### 2. **Beans (`beans`)**
- **Optimal Conditions:** Moderate temperatures (15–25°C), low-to-medium rainfall (500–1000 mm), low-to-moderate nitrogen feeder.
- **Terrain & Soil:** Terraced slopes (1–20°), Loamy soils with neutral pH (6.0–7.2).
- **Ecological Role:** Nitrogen-fixing leguminous pulse; revitalizes degraded hill plots and protects soil cover.

### 3. **Cardamom (`cardamom`)**
- **Optimal Conditions:** Cool-to-mild temperatures (15–22°C), high humidity (>85%), very high rainfall (2000–3500 mm).
- **Terrain & Soil:** Shaded forest hillsides with steep gradients (15–32°), organic Forest Loam (pH 4.8–5.8).
- **Ecological Role:** High-value spice conserving montane evergreen forest microclimates.

### 4. **Coffee (`coffee`)**
- **Optimal Conditions:** Mild tropical highland climate (18–26°C), high rainfall (1300–2500 mm), high N demand (80–120 kg/ha).
- **Terrain & Soil:** Well-drained Laterite or Loam on moderate to steep slopes (10–30°).
- **Ecological Role:** Perennial deep-root plantation system anchoring hillside soils against monsoonal runoff.

### 5. **Ginger (`ginger`)**
- **Optimal Conditions:** Warm, humid conditions (20–30°C), substantial rainfall (1200–2200 mm), high K demand.
- **Terrain & Soil:** Sandy Loam to Clay Loam on gentle slopes (0–15°); avoid steep slopes to prevent topsoil loss during harvesting.
- **Ecological Role:** High-return cash rhizome suitable for terraced intercropping.

### 6. **Millet (`millet`)**
- **Optimal Conditions:** Warm semi-arid temperatures (20–35°C), low rainfall (400–800 mm), low humidity (30–60%).
- **Terrain & Soil:** Sandy to rocky soils, pH 5.0–7.5, adaptable to variable slopes (2–25°).
- **Ecological Role:** Climate-resilient dryland cereal; dense fibrous root system binds loose topsoil under drought stress.

### 7. **Pepper (`pepper`)**
- **Optimal Conditions:** Warm and humid tropical/subtropical climate (18–32°C), high rainfall (1600–2800 mm).
- **Terrain & Soil:** Rich Laterite soils, moderate to high organic matter, planted with live tree supports on slopes (5–25°).
- **Ecological Role:** Agroforestry vine maximizing vertical space on plantation tree trunks.

### 8. **Potato (`potato`)**
- **Optimal Conditions:** Cool growing season (10–22°C), moderate rainfall (500–1000 mm), high P and K requirement.
- **Terrain & Soil:** Porous Sandy Loam (pH 5.0–6.5) on gentle to moderate slopes (0–15°).
- **Ecological Role:** Essential food security staple in montane agricultural calendars.

### 9. **Tea (`tea`)**
- **Optimal Conditions:** Mild temperatures (14–26°C), persistent humidity (70–95%), heavy rainfall (1500–3000 mm).
- **Terrain & Soil:** Highly acidic Loamy Acidic soils (pH 4.5–5.5), steep hill slopes (15–38°).
- **Ecological Role:** Perennial dense shrub canopy preventing sheet erosion on extreme hill gradients.

### 10. **Turmeric (`turmeric`)**
- **Optimal Conditions:** Warm tropical temperatures (22–34°C), moderate to high rainfall (1000–2000 mm), high K demand.
- **Terrain & Soil:** Friable Clay Loam (pH 5.5–7.0) on flat to gentle slopes (0–15°).
- **Ecological Role:** Soil-enriching medicinal rhizome offering high economic resilience.

---

## 5. Machine Learning Preprocessing & Modeling Standards

1. **No Data Leakage:**
   - Feature scaling via `StandardScaler` must be fitted **strictly on `X_train`** and applied downstream to `X_test`.
   - Cross-validation must employ `sklearn.pipeline.Pipeline` combining `StandardScaler` with the estimator to re-fit scaling independently inside each CV fold.
2. **Stratified Sampling:**
   - 80/20 train/test split must use `stratify=y` to preserve exact 10% class representation per crop in both splits.
3. **Artifact Serialization:**
   - Serialized estimators and transformers must be dumped via `joblib` into `ml/saved_models/`:
     - `crop_model.joblib`: Trained classification model.
     - `scaler.joblib`: Preprocessing standard scaler.
     - `label_encoder_soil.joblib`: Soil type encoder.
     - `label_encoder_crop.joblib`: Target crop encoder.
     - `model_info.json`: Comprehensive model metadata, hyperparameter configuration, and performance benchmarks.
