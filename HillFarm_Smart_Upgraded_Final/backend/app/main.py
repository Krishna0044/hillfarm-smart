"""HillFarm Smart — FastAPI Backend Application"""
import os
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(ROOT_DIR / ".env")

from app.database.db import init_db
from app.routes import (
    analytics,
    assistant,
    auth,
    disease,
    farms,
    irrigation,
    notifications,
    predict,
    sensors,
)

app = FastAPI(
    title="HillFarm Smart API",
    description="AI + IoT Smart Agriculture Backend for Hilly Regions",
    version="2.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

raw_origins = os.getenv("ALLOW_ORIGINS", "*")
allow_origins = [o.strip() for o in raw_origins.split(",") if o.strip()] if raw_origins != "*" else ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup():
    init_db()


# API Routers
app.include_router(auth.router, prefix="/api", tags=["Authentication"])
app.include_router(predict.router, prefix="/api", tags=["Crop Prediction"])
app.include_router(sensors.router, prefix="/api", tags=["Sensor Readings"])
app.include_router(notifications.router, prefix="/api", tags=["Notifications"])
app.include_router(farms.router, prefix="/api", tags=["Farm Management"])
app.include_router(analytics.router, prefix="/api", tags=["Analytics & Exports"])
app.include_router(disease.router, prefix="/api", tags=["Plant Disease Detection"])
app.include_router(assistant.router, prefix="/api", tags=["AI Assistant"])
app.include_router(irrigation.router, prefix="/api", tags=["Smart Irrigation"])


@app.get("/health", tags=["System"])
async def health():
    gemini_configured = len(os.getenv("GEMINI_API_KEY", "").strip()) > 10
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "2.1.0",
        "service": "HillFarm Smart API",
        "gemini_configured": gemini_configured,
    }


# Serve Frontend Static Assets cleanly alongside API
if (ROOT_DIR / "frontend").exists():
    app.mount("/frontend", StaticFiles(directory=str(ROOT_DIR / "frontend")), name="frontend")
if (ROOT_DIR / "icons").exists():
    app.mount("/icons", StaticFiles(directory=str(ROOT_DIR / "icons")), name="icons")
if (ROOT_DIR / "ml" / "evaluation").exists():
    app.mount("/ml-eval", StaticFiles(directory=str(ROOT_DIR / "ml" / "evaluation")), name="ml-eval")


@app.get("/", include_in_schema=False)
async def serve_index():
    return FileResponse(str(ROOT_DIR / "index.html"))


for static_name in ("styles.css", "app.js", "app_new.js", "language.js", "sw.js", "manifest.webmanifest"):
    file_path = ROOT_DIR / static_name

    def _make_handler(p: Path):
        async def _serve():
            return FileResponse(str(p))
        return _serve

    if file_path.exists():
        app.add_api_route(f"/{static_name}", _make_handler(file_path), methods=["GET"], include_in_schema=False)
