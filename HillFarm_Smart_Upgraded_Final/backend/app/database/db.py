"""HillFarm Smart — SQLAlchemy Database Engine (SQLite local dev / PostgreSQL prod)"""
import os
import sqlite3
from pathlib import Path
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.models.db_models import Base, Farm

ROOT_DIR = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_SQLITE_PATH = ROOT_DIR / "hillfarm.db"

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DEFAULT_SQLITE_PATH}")

# Normalize postgres:// to postgresql:// if needed
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    future=False,
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_session():
    """FastAPI dependency / context helper returning an ORM Session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_db():
    """Legacy sqlite3 connection helper kept for compatibility if needed."""
    conn = sqlite3.connect(str(DEFAULT_SQLITE_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def _ensure_sqlite_migrations():
    """Safely add newly introduced columns to pre-existing SQLite tables."""
    if not DATABASE_URL.startswith("sqlite"):
        return
    migrations = {
        "farms": [
            ("altitude", "REAL DEFAULT 1100.0"),
            ("primary_crop", "TEXT DEFAULT 'Arabica Coffee'"),
        ],
        "sensor_readings": [
            ("ph", "REAL"),
            ("nitrogen", "REAL"),
            ("phosphorus", "REAL"),
            ("potassium", "REAL"),
        ],
        "irrigation_history": [
            ("mode", "TEXT DEFAULT 'MANUAL'"),
            ("water_liters_est", "REAL DEFAULT 0.0"),
        ],
        "weather_history": [
            ("farm_id", "TEXT DEFAULT 'default'"),
        ],
    }
    with engine.connect() as conn:
        for table, cols in migrations.items():
            existing = {
                row[1]
                for row in conn.execute(text(f"PRAGMA table_info({table})")).fetchall()
            }
            for col_name, col_def in cols:
                if col_name not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_def}"))


def init_db():
    """Create all SQLAlchemy tables, run lightweight column migrations, and seed default farm."""
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_migrations()

    db = SessionLocal()
    try:
        existing_count = db.query(Farm).count()
        if existing_count == 0:
            default_farms = [
                Farm(
                    id="default",
                    name="Main Estate — Coorg South Block",
                    location="Madikeri, Coorg, Karnataka",
                    lat=12.4244,
                    lon=75.7382,
                    area_ha=5.2,
                    soil_type="Laterite",
                    slope_angle=16.0,
                    altitude=1120.0,
                    primary_crop="Arabica Coffee & Black Pepper",
                    notes="Primary terraced hill plantation block.",
                ),
                Farm(
                    id="nilgiris-b",
                    name="Upper Nilgiri Terraces — Block B",
                    location="Ooty, Tamil Nadu",
                    lat=11.4102,
                    lon=76.6950,
                    area_ha=6.8,
                    soil_type="Loamy Acidic",
                    slope_angle=28.0,
                    altitude=2240.0,
                    primary_crop="Orthodox Tea",
                    notes="Steep contour-terraced tea estate.",
                ),
                Farm(
                    id="shimla-orchard",
                    name="Shimla Valley Apple Orchard",
                    location="Kotgarh, Shimla, HP",
                    lat=31.1048,
                    lon=77.1734,
                    area_ha=2.5,
                    soil_type="Sandy Loam",
                    slope_angle=12.0,
                    altitude=2150.0,
                    primary_crop="Highland Apple",
                    notes="Temperate orchard block.",
                ),
            ]
            db.add_all(default_farms)
            db.commit()
    finally:
        db.close()

    backend_type = "PostgreSQL" if "postgresql" in DATABASE_URL else f"SQLite ({DEFAULT_SQLITE_PATH})"
    print(f"[DB] SQLAlchemy initialized on {backend_type}")
