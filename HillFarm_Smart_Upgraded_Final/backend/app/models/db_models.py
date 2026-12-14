"""HillFarm Smart — SQLAlchemy ORM Models (SQLite & PostgreSQL compatible)"""
from datetime import datetime
from sqlalchemy import Column, Integer, Float, String, Text, Boolean, DateTime
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(80), unique=True, nullable=False, index=True)
    email = Column(String(160), unique=True, nullable=False, index=True)
    full_name = Column(String(120), default="")
    password_hash = Column(String(256), nullable=False)
    role = Column(String(32), default="farmer")
    created_at = Column(DateTime, default=datetime.utcnow)


class Farm(Base):
    __tablename__ = "farms"

    id = Column(String(64), primary_key=True)
    name = Column(String(160), nullable=False)
    location = Column(String(160), default="")
    lat = Column(Float, nullable=True)
    lon = Column(Float, nullable=True)
    area_ha = Column(Float, nullable=True)
    soil_type = Column(String(64), default="Loamy")
    slope_angle = Column(Float, default=15.0)
    altitude = Column(Float, default=1100.0)
    primary_crop = Column(String(160), default="Arabica Coffee")
    created_at = Column(DateTime, default=datetime.utcnow)
    notes = Column(Text, default="")


class SensorReading(Base):
    __tablename__ = "sensor_readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    moisture = Column(Float, nullable=False)
    temperature = Column(Float, nullable=False)
    humidity = Column(Float, nullable=False)
    rainfall = Column(Float, default=0.0)
    rain_detected = Column(Integer, default=0)
    ph = Column(Float, nullable=True)
    nitrogen = Column(Float, nullable=True)
    phosphorus = Column(Float, nullable=True)
    potassium = Column(Float, nullable=True)
    source = Column(String(32), default="SIMULATED")
    farm_id = Column(String(64), default="default", index=True)
    location_name = Column(String(160), default="Unknown")
    lat = Column(Float, nullable=True)
    lon = Column(Float, nullable=True)
    irrigation_state = Column(String(64), nullable=True)


class CropPrediction(Base):
    __tablename__ = "crop_predictions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    farm_id = Column(String(64), default="default", index=True)
    n = Column(Float)
    p = Column(Float)
    k = Column(Float)
    temperature = Column(Float)
    humidity = Column(Float)
    ph = Column(Float)
    rainfall = Column(Float)
    slope_angle = Column(Float)
    soil_type = Column(String(64))
    top_crop = Column(String(64))
    top5_json = Column(Text)
    model_name = Column(String(64))
    model_accuracy = Column(Float, nullable=True)


class DiseaseDetection(Base):
    __tablename__ = "disease_detections"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    farm_id = Column(String(64), default="default", index=True)
    predicted_disease = Column(String(120))
    confidence = Column(Float)
    status = Column(String(32))
    image_filename = Column(String(255))
    advice = Column(Text)


class IrrigationHistory(Base):
    __tablename__ = "irrigation_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    farm_id = Column(String(64), default="default", index=True)
    action = Column(String(64))
    mode = Column(String(32), default="MANUAL")
    moisture_at_action = Column(Float)
    rain_at_action = Column(Float, default=0.0)
    reason = Column(Text, default="")
    duration_minutes = Column(Integer, default=0)
    water_liters_est = Column(Float, default=0.0)


class WeatherHistory(Base):
    __tablename__ = "weather_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    farm_id = Column(String(64), default="default", index=True)
    location_name = Column(String(160))
    lat = Column(Float, nullable=True)
    lon = Column(Float, nullable=True)
    temperature = Column(Float)
    humidity = Column(Float)
    rainfall = Column(Float)
    weather_code = Column(Integer, default=0)
    wind_speed = Column(Float, default=0.0)


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    type = Column(String(64), nullable=False)
    severity = Column(String(24), default="info")
    title = Column(String(200))
    message = Column(Text)
    is_read = Column(Integer, default=0)
    farm_id = Column(String(64), default="default", index=True)


class AIConversation(Base):
    __tablename__ = "ai_conversations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    farm_id = Column(String(64), default="default", index=True)
    session_id = Column(String(64), default="default", index=True)
    role = Column(String(24), nullable=False)  # 'user' or 'assistant'
    message = Column(Text, nullable=False)
    source = Column(String(64), default="KNOWLEDGE_BASE")
