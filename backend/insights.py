from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import or_, select, update

from .auth import Actor, DB, require
from .db import Activity, Donation, NGO, Notification, Report, User, now
from .donations import alert, record_activity

router = APIRouter()


def maintain(db, timestamp):
    expired = db.execute(
        update(Donation).where(Donation.status.in_(("AVAILABLE", "ACCEPTED")), Donation.deadline <= timestamp)
        .values(status="EXPIRED").returning(Donation.id, Donation.donor_id, Donation.ngo_id, Donation.name)
    ).all()
    for row in expired:
        record_activity(db, row.id, None, "EXPIRED")
        for recipient in {row.donor_id, row.ngo_id} - {None}:
            alert(db, recipient, row, "EXPIRED", f"Collection deadline passed for {row.name}.")
    db.commit()


def fields(item, keys):
    return {key: getattr(item, key) for key in keys.split()}


@router.get("/notifications")
def notifications(user: Actor, db: DB):
    entries = db.scalars(select(Notification).where(Notification.user_id == user.id).order_by(Notification.id.desc()).limit(100)).all()
    timestamp = now()
    reminders = db.scalars(
        select(Donation).where(
            or_(Donation.donor_id == user.id, Donation.ngo_id == user.id),
            Donation.status.in_(("AVAILABLE", "ACCEPTED")), Donation.deadline > timestamp, Donation.deadline <= timestamp + 3600,
        ).order_by(Donation.deadline)
    ).all()
    return [
        {"id": f"reminder-{item.id}", "donation_id": item.id, "kind": "REMINDER",
         "message": f"{'Pickup' if item.status == 'ACCEPTED' else 'Collection'} deadline within an hour for {item.name}.",
         "read": False, "created_at": timestamp}
        for item in reminders
    ] + [fields(entry, "id donation_id kind message read created_at") for entry in entries]


@router.post("/notifications/read")
def mark_read(user: Actor, db: DB):
    db.execute(update(Notification).where(Notification.user_id == user.id).values(read=True))
    db.commit()
    return {"ok": True}


@router.get("/impact")
def impact(user: Actor, db: DB):
    query = select(Donation).join(User, User.id == Donation.donor_id).where(User.demo == user.demo)
    if user.role == "donor":
        query = query.where(Donation.donor_id == user.id)
    elif user.role == "ngo":
        query = query.where(Donation.ngo_id == user.id)
    rows = db.scalars(query).all()
    completed = [item for item in rows if item.status == "COMPLETED"]
    weight = round(sum(item.weight for item in completed), 1)
    timestamp = now()
    end = datetime.fromtimestamp(timestamp, timezone.utc).date()
    days = [(end - timedelta(days=offset)).isoformat() for offset in range(6, -1, -1)]
    trend = {day: 0 for day in days}
    for item in completed:
        day = datetime.fromtimestamp(item.completed_at, timezone.utc).date().isoformat()
        if day in trend:
            trend[day] += item.servings
    result = {
        "demo": user.demo, "total_listings": len(rows), "completed": len(completed),
        "active_listings": sum(item.status == "PICKED_UP" or (item.status in {"AVAILABLE", "ACCEPTED"} and item.deadline > timestamp) for item in rows),
        "servings": sum(item.servings for item in completed), "weight_kg": weight,
        "completion_rate": round(len(completed) / len(rows) * 100, 1) if rows else 0,
        "example_co2e_kg": round(weight * 1.0, 1), "example_co2e_factor": 1.0,
        "trend": [{"day": day, "servings": count} for day, count in trend.items()],
    }
    if user.role == "admin":
        result["active_donors"] = len(db.scalars(select(User.id).where(User.demo == user.demo, User.active.is_(True), User.role == "donor")).all())
        result["active_ngos"] = len(db.scalars(select(User.id).join(NGO, NGO.user_id == User.id).where(User.demo == user.demo, User.active.is_(True), NGO.verification == "APPROVED")).all())
    return result


@router.get("/admin/activity")
def activity(user: Actor, db: DB):
    require(user, "admin")
    actor_scope = select(User.id).where(User.demo == user.demo)
    listing_scope = select(Donation.id).where(Donation.donor_id.in_(actor_scope))
    rows = db.scalars(select(Activity).where(
        or_(Activity.actor_id.in_(actor_scope), Activity.donation_id.in_(listing_scope))
    ).order_by(Activity.id.desc()).limit(150)).all()
    return [fields(entry, "id donation_id actor_id action detail created_at") for entry in rows]


@router.get("/admin/reports")
def reports(user: Actor, db: DB):
    require(user, "admin")
    rows = db.execute(select(Report, Donation.name).join(Donation, Donation.id == Report.donation_id)
                      .join(User, User.id == Donation.donor_id).where(User.demo == user.demo).order_by(Report.id.desc())).all()
    return [fields(entry, "id donation_id reporter_id reason resolution created_at resolved_at") | {"donation": name} for entry, name in rows]


class Resolution(BaseModel):
    resolution: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]


@router.patch("/admin/reports/{report_id}")
def resolve_report(report_id: int, request: Resolution, user: Actor, db: DB):
    require(user, "admin")
    listing = db.scalar(select(Report.donation_id).join(Donation, Donation.id == Report.donation_id)
                        .join(User, User.id == Donation.donor_id).where(User.demo == user.demo, Report.id == report_id))
    if listing is None:
        raise HTTPException(404, "Report not found.")
    changed = db.execute(update(Report).where(Report.id == report_id, Report.resolved_at.is_(None))
                         .values(resolution=request.resolution, resolved_at=now()))
    if changed.rowcount != 1:
        raise HTTPException(409, "This report is already resolved.")
    record_activity(db, listing, user.id, "REPORT_RESOLVED")
    db.commit()
    return {"ok": True}
