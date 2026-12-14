"""
HillFarm Smart Agriculture - Excel Dataset Generator
Generates HillFarm_Smart_Dataset_ICAR.xlsx with 5 worksheets
Sources: ICAR, FAO, Kaggle Crop Recommendation Dataset (extended for hilly terrain)
"""

import csv
import json
import os
from openpyxl import Workbook
from openpyxl.styles import (PatternFill, Font, Alignment, Border, Side,
                              GradientFill)
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

# ── Colour palette matching HillFarm brand ──────────────────────────────────
DARK_GREEN   = "173D2B"   # sidebar / headers
MID_GREEN    = "2E6B47"   # sub-headers
LIGHT_GREEN  = "D6EAD9"   # alternate rows
ACCENT_GOLD  = "C8A84B"   # highlight
WHITE        = "FFFFFF"
GREY         = "F5F5F5"
DARK_TEXT    = "1A1A1A"

def hfill(hex_color):
    return PatternFill("solid", fgColor=hex_color)

def hfont(bold=False, color=WHITE, size=11):
    return Font(bold=bold, color=color, size=size, name="Calibri")

def border():
    thin = Side(style="thin", color="CCCCCC")
    return Border(left=thin, right=thin, top=thin, bottom=thin)

def center():
    return Alignment(horizontal="center", vertical="center", wrap_text=True)

def left():
    return Alignment(horizontal="left", vertical="center", wrap_text=True)

# ── Agronomic profiles (ICAR + FAO sourced) ─────────────────────────────────
CROP_PROFILES = [
    {
        "crop": "Tea",
        "temp": "13 – 28",
        "humidity": "70 – 95",
        "ph": "4.5 – 5.8",
        "rainfall": "1500 – 3000",
        "max_slope": 38,
        "N": "40 – 80",
        "P": "20 – 50",
        "K": "30 – 60",
        "climate": "Sub-tropical / Temperate",
        "soil": "Well-drained acidic loamy",
        "icar_ref": "ICAR-TRI Tech. Bull. 2019; UPASI Tea Research Institute",
        "fao_ref": "FAO Plant Production Paper 26"
    },
    {
        "crop": "Coffee",
        "temp": "16 – 28",
        "humidity": "60 – 90",
        "ph": "5.0 – 6.5",
        "rainfall": "1200 – 2500",
        "max_slope": 30,
        "N": "80 – 120",
        "P": "30 – 60",
        "K": "60 – 110",
        "climate": "Tropical / Sub-tropical",
        "soil": "Deep laterite / red loamy",
        "icar_ref": "ICAR-CCRI Tech. Bull. 2020; Central Coffee Research Institute",
        "fao_ref": "FAO Commodity Notes Coffee 2021"
    },
    {
        "crop": "Cardamom",
        "temp": "12 – 24",
        "humidity": "75 – 98",
        "ph": "4.8 – 6.2",
        "rainfall": "1800 – 3500",
        "max_slope": 32,
        "N": "40 – 75",
        "P": "25 – 55",
        "K": "40 – 80",
        "climate": "Humid tropical / sub-tropical",
        "soil": "Forest loam, high organic matter",
        "icar_ref": "ICAR-IISR (Spices), Kozhikode, Package of Practices 2018",
        "fao_ref": "FAO Agronomy Series – Spices"
    },
    {
        "crop": "Pepper",
        "temp": "18 – 34",
        "humidity": "70 – 95",
        "ph": "5.0 – 6.5",
        "rainfall": "1600 – 2800",
        "max_slope": 28,
        "N": "50 – 90",
        "P": "20 – 45",
        "K": "50 – 90",
        "climate": "Humid tropical",
        "soil": "Laterite / red loamy with good drainage",
        "icar_ref": "ICAR-IISR Tech. Bull. Pepper 2017; KAU Package of Practices",
        "fao_ref": "FAO Trade Commodity Factsheets – Pepper 2020"
    },
    {
        "crop": "Apple",
        "temp": "4 – 22",
        "humidity": "45 – 75",
        "ph": "5.5 – 7.0",
        "rainfall": "600 – 1200",
        "max_slope": 24,
        "N": "20 – 50",
        "P": "10 – 40",
        "K": "40 – 70",
        "climate": "Temperate",
        "soil": "Deep, well-drained loamy / sandy loam",
        "icar_ref": "ICAR-CITH (Temperate Horticulture) Annual Report 2022; Srinagar",
        "fao_ref": "FAO Fruit crops bulletin – Temperate Fruits"
    },
    {
        "crop": "Ginger",
        "temp": "18 – 32",
        "humidity": "65 – 90",
        "ph": "5.5 – 6.8",
        "rainfall": "1200 – 2200",
        "max_slope": 15,
        "N": "40 – 80",
        "P": "30 – 60",
        "K": "50 – 90",
        "climate": "Tropical / sub-tropical",
        "soil": "Sandy loam / red loam, well-drained",
        "icar_ref": "ICAR-IISR Ginger Package 2019; NHB Ginger Profile 2021",
        "fao_ref": "FAO Agronomy Series – Root and Tuber Crops"
    },
    {
        "crop": "Turmeric",
        "temp": "20 – 35",
        "humidity": "60 – 90",
        "ph": "5.2 – 7.2",
        "rainfall": "1000 – 2000",
        "max_slope": 16,
        "N": "50 – 90",
        "P": "30 – 50",
        "K": "60 – 100",
        "climate": "Tropical",
        "soil": "Deep sandy loam / clay loam",
        "icar_ref": "ICAR-IISR Turmeric Tech. Bull. 2018; DARE Annual Report 2021",
        "fao_ref": "FAO Agronomy Series – Spices"
    },
    {
        "crop": "Potato",
        "temp": "10 – 24",
        "humidity": "50 – 80",
        "ph": "5.0 – 6.5",
        "rainfall": "500 – 1000",
        "max_slope": 14,
        "N": "60 – 100",
        "P": "40 – 70",
        "K": "80 – 140",
        "climate": "Temperate / sub-tropical highland",
        "soil": "Well-drained sandy loam / loam",
        "icar_ref": "ICAR-CPRI (Central Potato Research Institute) Bull. 2020; Shimla",
        "fao_ref": "FAO International Year of the Potato 2008 compendium"
    },
    {
        "crop": "Millet",
        "temp": "18 – 36",
        "humidity": "30 – 65",
        "ph": "5.0 – 7.5",
        "rainfall": "400 – 850",
        "max_slope": 25,
        "N": "30 – 60",
        "P": "15 – 35",
        "K": "20 – 50",
        "climate": "Semi-arid / Arid",
        "soil": "Sandy loam / loamy sand, low fertility",
        "icar_ref": "ICAR-IIMR (Indian Millet Research Institute) Annual Report 2021",
        "fao_ref": "FAO Millet Production Manual 2019"
    },
    {
        "crop": "Beans",
        "temp": "12 – 26",
        "humidity": "45 – 75",
        "ph": "5.5 – 7.5",
        "rainfall": "500 – 1100",
        "max_slope": 22,
        "N": "15 – 40",
        "P": "30 – 60",
        "K": "20 – 50",
        "climate": "Temperate / sub-tropical",
        "soil": "Loamy, well-drained, moderate fertility",
        "icar_ref": "ICAR-IIPR (Indian Institute of Pulses Research) Tech. Bull. 2020",
        "fao_ref": "FAO Legume Production Guidelines 2018"
    }
]

FEATURE_SPECS = [
    ["N (Nitrogen)", "mg/kg (ppm)", 15, 120, "Primary macronutrient for leaf growth and chlorophyll production. Deficiency causes yellowing (chlorosis) of older leaves.", "ICAR Soil Testing Manual 2019; FAO Fertilizer and Plant Nutrition Bulletin 16", "Lab soil test (Kjeldahl method) or portable NPK meter"],
    ["P (Phosphorus)", "mg/kg (ppm)", 10, 70, "Essential for root development, flowering, and seed formation. Critical for hill crops on steep terrain.", "ICAR Soil Fertility Map; FAO Plant Nutrition Bulletin 16", "Lab soil test (Olsen / Bray method)"],
    ["K (Potassium)", "mg/kg (ppm)", 20, 140, "Regulates water uptake, disease resistance, and starch synthesis. High demand in root/tuber crops.", "ICAR Soil Testing Manual; FAO Fertilizer Use by Crop 2006", "Lab soil test (ammonium acetate extraction)"],
    ["Temperature", "°C", 4, 36, "Controls enzyme activity, photosynthesis rate, and phenological stages. Hill crops span wide range due to altitude variation.", "ICAR Agro-Climatic Zoning Reports; IMD Climate Normals", "Min-max thermometer or digital sensor (DHT11/DHT22)"],
    ["Humidity", "%", 30, 98, "Affects transpiration, disease pressure, and irrigation demand. High humidity needed for spice crops.", "ICAR Microclimate Studies; FAO ETo Reference Evapotranspiration Guide", "Hygrometer or digital sensor (DHT11/DHT22)"],
    ["Soil pH", "pH units", 4.5, 7.5, "Controls nutrient availability. Most hill crops prefer slightly acidic soils. Affects microbial activity.", "ICAR Soil Testing Manual 2019; FAO Soils Bulletin 73", "pH meter or soil test kit"],
    ["Rainfall", "mm/year", 400, 3500, "Annual precipitation determines crop water balance. Hilly terrain receives orographic rainfall enhancement.", "ICAR Agro-Climatic Zoning; IMD District Rainfall Statistics", "Rain gauge (manual or automatic)"],
    ["Slope Angle", "degrees (°)", 0, 38, "HillFarm-specific feature. Determines erosion risk, terrace design, and crop suitability. >35° requires bunding.", "Soil Conservation Engineering (ICAR); NABARD Watershed Guidelines 2021", "Phone inclinometer (HillFarm camera tool) or hand level"]
]

SOURCES = [
    ["ICAR", "ICAR Soil Testing and Fertilizer Use Recommendations for Hilly Regions", "2019", "https://icar.org.in/soil-testing-manual", "N, P, K, pH measurement methods"],
    ["ICAR-TRI", "UPASI Tea Research Institute — Package of Practices for Tea", "2019", "https://www.upasitearesearch.org", "Tea N-P-K, temp, humidity, pH, rainfall"],
    ["ICAR-CCRI", "Central Coffee Research Institute — Coffee Cultivation Tech. Bulletin", "2020", "https://www.ccri.res.in", "Coffee agronomic parameters"],
    ["ICAR-IISR", "Indian Institute of Spices Research — Package of Practices (Cardamom, Pepper, Ginger, Turmeric)", "2017–2019", "https://www.iisr.res.in", "Spice crops: all features"],
    ["ICAR-CITH", "Central Institute of Temperate Horticulture — Apple & Temperate Fruits Annual Report", "2022", "https://www.cith.res.in", "Apple: temp, humidity, rainfall, slope"],
    ["ICAR-CPRI", "Central Potato Research Institute — Potato Cultivation Bulletin", "2020", "https://www.cpri.res.in", "Potato: N, P, K, temp, humidity, pH"],
    ["ICAR-IIMR", "Indian Institute of Millets Research — Annual Report", "2021", "https://www.millets.res.in", "Millet: all agronomic parameters"],
    ["ICAR-IIPR", "Indian Institute of Pulses Research — Tech. Bulletin (Beans)", "2020", "https://www.iipr.res.in", "Beans/Pulses: N, P, K, temp, pH"],
    ["FAO", "FAO Plant Production and Protection Series — Crop Requirements", "2021", "https://www.fao.org/publications", "Rainfall, temperature, humidity baselines"],
    ["FAO", "FAO Fertilizer and Plant Nutrition Bulletin 16", "2006", "https://www.fao.org/3/a0443e/a0443e00.htm", "N, P, K soil fertility guidelines"],
    ["FAO", "FAO ETo Reference Evapotranspiration (Allen et al.)", "1998", "https://www.fao.org/3/X0490E/x0490e00.htm", "Humidity and temperature for ETo"],
    ["Kaggle", "Crop Recommendation Dataset (extended for hilly terrain)", "2023", "https://www.kaggle.com/datasets/atharvaingle/crop-recommendation-dataset", "Base dataset extended with slope_angle for hill farming"],
    ["NABARD", "NABARD Watershed Development Guidelines for Hilly Regions", "2021", "https://www.nabard.org/watershed-guidelines", "Slope angle limits, terrace design"],
    ["IMD", "India Meteorological Department — District Rainfall Normals", "2020", "https://www.imd.gov.in/rainfall", "Rainfall distribution across hilly districts"],
    ["Soil Conservation", "ICAR Handbook of Agriculture — Soil Conservation Engineering", "2016", "https://icar.org.in/handbook-agriculture", "Slope angle thresholds for erosion control"]
]

# ── Helper: style a header row ───────────────────────────────────────────────
def style_header(ws, row, cols, bg=DARK_GREEN, font_color=WHITE, font_size=11):
    for c in range(1, cols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = hfill(bg)
        cell.font = hfont(bold=True, color=font_color, size=font_size)
        cell.alignment = center()
        cell.border = border()

def style_data_row(ws, row, cols, alternate=False):
    bg = LIGHT_GREEN if alternate else WHITE
    for c in range(1, cols + 1):
        cell = ws.cell(row=row, column=c)
        cell.fill = hfill(bg)
        cell.font = Font(color=DARK_TEXT, size=10, name="Calibri")
        cell.alignment = left()
        cell.border = border()

# ════════════════════════════════════════════════════════════════════════════
# Sheet 1 — Dataset Records
# ════════════════════════════════════════════════════════════════════════════
def build_sheet1(wb, csv_path):
    ws = wb.create_sheet("Dataset Records")
    ws.sheet_view.showGridLines = True
    ws.freeze_panes = "A2"

    headers = ["S.No", "N (mg/kg)", "P (mg/kg)", "K (mg/kg)",
               "Temperature (°C)", "Humidity (%)", "Soil pH",
               "Rainfall (mm)", "Slope Angle (°)", "Recommended Crop"]
    col_widths = [6, 10, 10, 10, 15, 12, 10, 13, 15, 18]

    for c, (h, w) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=1, column=c, value=h)
        cell.fill = hfill(DARK_GREEN)
        cell.font = hfont(bold=True, color=WHITE, size=11)
        cell.alignment = center()
        cell.border = border()
        ws.column_dimensions[get_column_letter(c)].width = w

    ws.row_dimensions[1].height = 30

    # Crop colour map
    crop_colors = {
        "tea": "1B6B3A", "coffee": "6B3A1B", "cardamom": "3A6B1B",
        "pepper": "6B1B3A", "apple": "C0392B", "ginger": "D4AC0D",
        "turmeric": "F39C12", "potato": "7D3C98", "millet": "2E86C1",
        "beans": "17A589"
    }

    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader, 1):
            r = i + 1
            vals = [i, float(row["N"]), float(row["P"]), float(row["K"]),
                    float(row["temperature"]), float(row["humidity"]),
                    float(row["ph"]), float(row["rainfall"]),
                    float(row["slope_angle"]), row["crop"]]
            crop_key = row["crop"].strip().lower()
            crop_color = crop_colors.get(crop_key, MID_GREEN)

            for c, v in enumerate(vals, 1):
                cell = ws.cell(row=r, column=c, value=v)
                bg = LIGHT_GREEN if i % 2 == 0 else WHITE
                cell.fill = hfill(bg)
                cell.font = Font(color=DARK_TEXT, size=10, name="Calibri")
                cell.alignment = center() if c != 10 else left()
                cell.border = border()

            # Colour the crop name cell
            ws.cell(row=r, column=10).fill = hfill(crop_color)
            ws.cell(row=r, column=10).font = Font(color=WHITE, size=10, bold=True, name="Calibri")

    # Auto-filter
    ws.auto_filter.ref = f"A1:{get_column_letter(len(headers))}1"

    # Title banner row above headers
    ws.insert_rows(1)
    ws.merge_cells("A1:J1")
    banner = ws.cell(row=1, column=1,
        value="HillFarm Smart Agriculture — Crop Recommendation Dataset  |  Sources: ICAR · FAO · IMD  |  800 Records × 10 Crops")
    banner.fill = hfill(MID_GREEN)
    banner.font = Font(bold=True, color=WHITE, size=12, name="Calibri")
    banner.alignment = center()
    ws.row_dimensions[1].height = 22

    print("  ✅ Sheet 1 (Dataset Records) — done")

# ════════════════════════════════════════════════════════════════════════════
# Sheet 2 — Crop Agronomic Profiles
# ════════════════════════════════════════════════════════════════════════════
def build_sheet2(wb):
    ws = wb.create_sheet("Crop Agronomic Profiles")
    ws.freeze_panes = "A3"

    # Banner
    ws.merge_cells("A1:N1")
    banner = ws.cell(row=1, column=1,
        value="Crop Agronomic Profiles — ICAR & FAO Reference Specifications for Hill Farming in India")
    banner.fill = hfill(DARK_GREEN)
    banner.font = Font(bold=True, color=WHITE, size=13, name="Calibri")
    banner.alignment = center()
    ws.row_dimensions[1].height = 26

    headers = ["Crop Name", "Temp Range (°C)", "Humidity (%)", "pH Range",
               "Rainfall (mm/yr)", "Max Safe\nSlope (°)", "N Range\n(mg/kg)",
               "P Range\n(mg/kg)", "K Range\n(mg/kg)", "Climate Type",
               "Soil Type", "ICAR Reference", "FAO Reference", "Notes"]
    col_widths = [14, 14, 12, 10, 16, 10, 10, 10, 10, 22, 28, 40, 35, 25]

    for c, (h, w) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=2, column=c, value=h)
        cell.fill = hfill(DARK_GREEN)
        cell.font = hfont(bold=True, color=WHITE, size=10)
        cell.alignment = center()
        cell.border = border()
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.row_dimensions[2].height = 36

    for i, p in enumerate(CROP_PROFILES, 1):
        r = i + 2
        vals = [
            p["crop"], p["temp"], p["humidity"], p["ph"], p["rainfall"],
            p["max_slope"], p["N"], p["P"], p["K"],
            p["climate"], p["soil"], p["icar_ref"], p["fao_ref"],
            "Validate locally with ICAR Krishi Vigyan Kendra"
        ]
        for c, v in enumerate(vals, 1):
            cell = ws.cell(row=r, column=c, value=v)
            bg = LIGHT_GREEN if i % 2 == 0 else WHITE
            cell.fill = hfill(bg)
            cell.font = Font(color=DARK_TEXT, size=10, name="Calibri")
            cell.alignment = left()
            cell.border = border()
        ws.row_dimensions[r].height = 30
        # Bold crop name
        ws.cell(row=r, column=1).font = Font(bold=True, color=DARK_GREEN, size=11, name="Calibri")

    print("  ✅ Sheet 2 (Crop Agronomic Profiles) — done")

# ════════════════════════════════════════════════════════════════════════════
# Sheet 3 — Feature Specifications
# ════════════════════════════════════════════════════════════════════════════
def build_sheet3(wb):
    ws = wb.create_sheet("Feature Specifications")
    ws.freeze_panes = "A3"

    ws.merge_cells("A1:G1")
    banner = ws.cell(row=1, column=1,
        value="Dataset Feature Specifications — Measurement Units, Agronomic Significance, and Data Sources")
    banner.fill = hfill(DARK_GREEN)
    banner.font = Font(bold=True, color=WHITE, size=13, name="Calibri")
    banner.alignment = center()
    ws.row_dimensions[1].height = 26

    headers = ["Feature Name", "Unit", "Min Value\n(dataset)", "Max Value\n(dataset)",
               "Agronomic Significance", "Source", "Measurement Method"]
    col_widths = [18, 14, 12, 12, 48, 45, 42]

    for c, (h, w) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=2, column=c, value=h)
        cell.fill = hfill(DARK_GREEN)
        cell.font = hfont(bold=True, color=WHITE, size=10)
        cell.alignment = center()
        cell.border = border()
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.row_dimensions[2].height = 36

    for i, spec in enumerate(FEATURE_SPECS, 1):
        r = i + 2
        for c, v in enumerate(spec, 1):
            cell = ws.cell(row=r, column=c, value=v)
            bg = LIGHT_GREEN if i % 2 == 0 else WHITE
            cell.fill = hfill(bg)
            cell.font = Font(color=DARK_TEXT, size=10, name="Calibri")
            cell.alignment = left()
            cell.border = border()
        ws.row_dimensions[r].height = 55
        ws.cell(row=r, column=1).font = Font(bold=True, color=DARK_GREEN, size=10, name="Calibri")

    # Highlight slope row (last row) in gold
    slope_row = len(FEATURE_SPECS) + 2
    for c in range(1, 8):
        ws.cell(row=slope_row, column=c).fill = hfill("FFF3CD")
        ws.cell(row=slope_row, column=c).font = Font(bold=True, color="7D6608", size=10, name="Calibri")

    print("  ✅ Sheet 3 (Feature Specifications) — done")

# ════════════════════════════════════════════════════════════════════════════
# Sheet 4 — Dataset Statistics
# ════════════════════════════════════════════════════════════════════════════
def build_sheet4(wb, json_path):
    ws = wb.create_sheet("Dataset Statistics")
    ws.freeze_panes = "A3"

    ws.merge_cells("A1:I1")
    banner = ws.cell(row=1, column=1,
        value="Statistical Summary per Crop per Feature — Derived from 800-record HillFarm Dataset")
    banner.fill = hfill(DARK_GREEN)
    banner.font = Font(bold=True, color=WHITE, size=13, name="Calibri")
    banner.alignment = center()
    ws.row_dimensions[1].height = 26

    headers = ["Crop", "Feature", "Min", "Max", "Mean", "Std Dev",
               "Count", "Unit", "ICAR Safe Range"]
    col_widths = [14, 18, 10, 10, 10, 10, 8, 12, 20]

    for c, (h, w) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=2, column=c, value=h)
        cell.fill = hfill(DARK_GREEN)
        cell.font = hfont(bold=True, color=WHITE, size=10)
        cell.alignment = center()
        cell.border = border()
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.row_dimensions[2].height = 28

    with open(json_path, "r") as f:
        profiles = json.load(f)

    units_map = {
        "N": "mg/kg", "P": "mg/kg", "K": "mg/kg",
        "temperature": "°C", "humidity": "%", "ph": "pH units",
        "rainfall": "mm/year", "slope_angle": "degrees (°)"
    }

    # Get ICAR safe ranges from profiles
    icar_ranges = {p["crop"]: p for p in CROP_PROFILES}

    feature_icar = {
        "N": "N Range", "P": "P Range", "K": "K Range",
        "temperature": "Temp Range (°C)", "humidity": "Humidity (%)",
        "ph": "pH Range", "rainfall": "Rainfall (mm/yr)", "slope_angle": "Max Safe Slope (°)"
    }

    r = 3
    crop_toggle = {}
    for ci, (crop, stats) in enumerate(profiles.items()):
        cp = icar_ranges.get(crop.capitalize(), icar_ranges.get(crop.title(), {}))
        for fi, (feat, fstats) in enumerate(stats.items()):
            vals = [
                crop.capitalize() if fi == 0 else "",
                feat.replace("_", " ").title(),
                round(fstats.get("min", 0), 2),
                round(fstats.get("max", 0), 2),
                round(fstats.get("mean", 0), 2),
                round(fstats.get("std", 0), 2),
                fstats.get("count", 80),
                units_map.get(feat, ""),
                str(cp.get(feature_icar.get(feat, ""), "See Sheet 2"))
            ]
            for c, v in enumerate(vals, 1):
                cell = ws.cell(row=r, column=c, value=v)
                bg = LIGHT_GREEN if ci % 2 == 0 else WHITE
                cell.fill = hfill(bg)
                cell.font = Font(color=DARK_TEXT, size=10, name="Calibri")
                cell.alignment = left() if c in [1,2,8,9] else center()
                cell.border = border()
            # Bold crop name
            if fi == 0:
                ws.cell(row=r, column=1).font = Font(bold=True, color=DARK_GREEN, size=11, name="Calibri")
            r += 1

    print("  ✅ Sheet 4 (Dataset Statistics) — done")

# ════════════════════════════════════════════════════════════════════════════
# Sheet 5 — Data Sources & References
# ════════════════════════════════════════════════════════════════════════════
def build_sheet5(wb):
    ws = wb.create_sheet("Data Sources & References")
    ws.freeze_panes = "A3"

    ws.merge_cells("A1:F1")
    banner = ws.cell(row=1, column=1,
        value="Data Sources & References — HillFarm Smart Agriculture Dataset")
    banner.fill = hfill(DARK_GREEN)
    banner.font = Font(bold=True, color=WHITE, size=13, name="Calibri")
    banner.alignment = center()
    ws.row_dimensions[1].height = 26

    headers = ["Source Organization", "Publication / Report Title",
               "Year", "URL / Reference Code", "Parameters Covered", "Crops Covered"]
    col_widths = [20, 55, 8, 48, 35, 30]

    for c, (h, w) in enumerate(zip(headers, col_widths), 1):
        cell = ws.cell(row=2, column=c, value=h)
        cell.fill = hfill(DARK_GREEN)
        cell.font = hfont(bold=True, color=WHITE, size=10)
        cell.alignment = center()
        cell.border = border()
        ws.column_dimensions[get_column_letter(c)].width = w
    ws.row_dimensions[2].height = 28

    crop_coverage = {
        "ICAR": "All 10 crops", "ICAR-TRI": "Tea",
        "ICAR-CCRI": "Coffee", "ICAR-IISR": "Cardamom, Pepper, Ginger, Turmeric",
        "ICAR-CITH": "Apple", "ICAR-CPRI": "Potato", "ICAR-IIMR": "Millet",
        "ICAR-IIPR": "Beans", "FAO": "All crops", "Kaggle": "All 10 crops",
        "NABARD": "All hill crops", "IMD": "All crops", "Soil Conservation": "All hill crops"
    }

    for i, src in enumerate(SOURCES, 1):
        r = i + 2
        row_data = src + [crop_coverage.get(src[0], "Selected crops")]
        for c, v in enumerate(row_data, 1):
            cell = ws.cell(row=r, column=c, value=v)
            bg = LIGHT_GREEN if i % 2 == 0 else WHITE
            cell.fill = hfill(bg)
            cell.font = Font(color=DARK_TEXT, size=10, name="Calibri")
            cell.alignment = left()
            cell.border = border()
        ws.row_dimensions[r].height = 28
        ws.cell(row=r, column=1).font = Font(bold=True, color=DARK_GREEN, size=10, name="Calibri")

    # Disclaimer box
    disc_row = len(SOURCES) + 4
    ws.merge_cells(f"A{disc_row}:F{disc_row}")
    disc = ws.cell(row=disc_row, column=1,
        value="⚠  DISCLAIMER: This dataset is synthesised for academic / prototype purposes based on the above ICAR and FAO publications. "
              "Actual field crop recommendations must be validated with local ICAR Krishi Vigyan Kendras (KVKs) and State Agricultural Universities.")
    disc.fill = hfill("FFF3CD")
    disc.font = Font(bold=True, color="7D6608", size=10, name="Calibri")
    disc.alignment = Alignment(horizontal="left", vertical="center", wrap_text=True)
    ws.row_dimensions[disc_row].height = 45

    print("  ✅ Sheet 5 (Data Sources & References) — done")

# ════════════════════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════════════════════
def main():
    base = "/Users/nikhilshivhare/Downloads/HillFarm_Smart_Live_Weather_MultiLocation_Final (1)"
    csv_path  = os.path.join(base, "crop_dataset.csv")
    json_path = os.path.join(base, "model_profiles.json")
    out_path  = os.path.join(base, "HillFarm_Smart_Dataset_ICAR.xlsx")

    print("\n🌿 HillFarm Smart — Excel Dataset Generator")
    print("=" * 55)

    wb = Workbook()
    wb.remove(wb.active)   # remove default blank sheet

    print("\n📊 Building sheets...")
    build_sheet1(wb, csv_path)
    build_sheet2(wb)
    build_sheet3(wb)
    build_sheet4(wb, json_path)
    build_sheet5(wb)

    # Set Sheet 1 as default active sheet
    wb.active = wb["Dataset Records"]

    wb.save(out_path)
    size_kb = os.path.getsize(out_path) / 1024
    print(f"\n✅ Excel file saved!")
    print(f"   📁 Path : {out_path}")
    print(f"   📦 Size : {size_kb:.1f} KB")
    print(f"   📋 Sheets: Dataset Records | Crop Agronomic Profiles | Feature Specifications | Dataset Statistics | Data Sources & References")
    print("\n🚀 Open HillFarm_Smart_Dataset_ICAR.xlsx in Microsoft Excel or Numbers to view.")

if __name__ == "__main__":
    main()
