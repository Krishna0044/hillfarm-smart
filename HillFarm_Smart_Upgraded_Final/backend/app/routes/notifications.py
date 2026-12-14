"""Notifications Routes (SQLAlchemy)"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database.db import get_session
from app.models.db_models import Notification

router = APIRouter()


class NotificationCreate(BaseModel):
    type: str
    severity: str = "info"
    title: str
    message: str
    farm_id: str = "default"


def _serialize_notif(n: Notification) -> dict:
    return {
        "id": n.id,
        "timestamp": n.timestamp.isoformat() if n.timestamp else None,
        "type": n.type,
        "severity": n.severity,
        "title": n.title,
        "message": n.message,
        "is_read": bool(n.is_read),
        "farm_id": n.farm_id,
    }


@router.get("/notifications")
async def get_notifications(
    farm_id: str = "default",
    unread_only: bool = False,
    limit: int = 50,
    db: Session = Depends(get_session),
):
    q = db.query(Notification).filter(Notification.farm_id == farm_id)
    if unread_only:
        q = q.filter(Notification.is_read == 0)
    rows = q.order_by(Notification.timestamp.desc()).limit(limit).all()
    return {"notifications": [_serialize_notif(r) for r in rows], "count": len(rows)}


@router.post("/notifications")
async def create_notification(n: NotificationCreate, db: Session = Depends(get_session)):
    obj = Notification(
        type=n.type,
        severity=n.severity,
        title=n.title,
        message=n.message,
        farm_id=n.farm_id,
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return {"success": True, "id": obj.id, "notification": _serialize_notif(obj)}


@router.patch("/notifications/read-all")
async def mark_all_read(farm_id: str = "default", db: Session = Depends(get_session)):
    db.query(Notification).filter(Notification.farm_id == farm_id).update({"is_read": 1})
    db.commit()
    return {"success": True}


@router.patch("/notifications/{nid}/read")
async def mark_read(nid: int, db: Session = Depends(get_session)):
    db.query(Notification).filter(Notification.id == nid).update({"is_read": 1})
    db.commit()
    return {"success": True}


@router.delete("/notifications/clear")
async def clear_notifications(farm_id: str = "default", db: Session = Depends(get_session)):
    db.query(Notification).filter(Notification.farm_id == farm_id).delete()
    db.commit()
    return {"success": True}


@router.delete("/notifications/{nid}")
async def delete_notification(nid: int, db: Session = Depends(get_session)):
    db.query(Notification).filter(Notification.id == nid).delete()
    db.commit()
    return {"success": True}


@router.get("/notifications/unread-count")
async def unread_count(farm_id: str = "default", db: Session = Depends(get_session)):
    count = (
        db.query(Notification)
        .filter(Notification.farm_id == farm_id, Notification.is_read == 0)
        .count()
    )
    return {"count": count}
