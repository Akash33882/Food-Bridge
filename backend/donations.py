import math
from io import BytesIO
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field, StringConstraints, ValidationError
from sqlalchemy import Integer, cast, extract, func, select, update

from .accounts import ShortText
from .auth import Actor, DB, require
from .db import Activity, Donation, NGO, Notification, Report, Safety, User, now

router = APIRouter()
Category = Literal["Prepared meals", "Produce", "Bakery", "Packaged"]
Action = Literal["accept", "pickup", "complete", "cancel", "reject"]
FoodText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=240)]


class Listing(BaseModel):
    name: ShortText
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=1000)]
    category: Category
    vegetarian: bool
    weight: float = Field(gt=0, le=10000)
    servings: int = Field(ge=1, le=10000)
    locality: ShortText
    address: FoodText
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    deadline: int
    prepared_at: int
    storage: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    allergens: FoodText
    packaged: Literal[True]
    declared: Literal[True]


class Transition(BaseModel):
    action: Action
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] = ""


class Complaint(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]


def urgency(deadline, timestamp):
    minutes = (deadline - timestamp) / 60
    if minutes <= 0:
        return "Expired"
    if minutes <= 60:
        return "Critical"
    return "High priority" if minutes <= 180 else "Normal priority"


def distance_km(lat, lon, other_lat, other_lon):
    dlat, dlon = math.radians(other_lat - lat), math.radians(other_lon - lon)
    h = math.sin(dlat / 2)**2 + math.cos(math.radians(lat)) * math.cos(math.radians(other_lat)) * math.sin(dlon / 2)**2
    return 6371 * 2 * math.asin(math.sqrt(min(1, max(0, h))))


def matching(listing, ngo, timestamp):
    distance = distance_km(listing.lat, listing.lon, ngo.lat, ngo.lon)
    remaining_hours = (listing.deadline - timestamp) / 3600
    if (
        ngo.verification != "APPROVED" or not ngo.available or distance > ngo.radius
        or ngo.capacity < listing.servings or listing.category not in ngo.categories.split(",")
        or listing.status != "AVAILABLE" or remaining_hours <= 0
    ):
        return None
    scores = {
        "distance": round(100 * (1 - distance / ngo.radius), 1),
        "urgency": round(100 * max(0, 1 - distance / (remaining_hours * 20)), 1),
        "capacity": round(100 * listing.servings / ngo.capacity, 1),
        "compatibility": 100,
        "availability": 100,
    }
    weights = {"distance": .35, "urgency": .25, "capacity": .20, "compatibility": .10, "availability": .10}
    return {
        "distance_km": round(distance, 1),
        "score": round(sum(scores[key] * weights[key] for key in scores)),
        "components": scores,
        "reason": f"{distance:.1f} km away · accepts {listing.category.lower()} · capacity for {ngo.capacity} servings",
    }


def active_ngos(db, demo):
    return db.execute(
        select(NGO, User).join(User, User.id == NGO.user_id)
        .where(User.active.is_(True), User.demo == demo, NGO.verification == "APPROVED")
    ).all()


def can_view(db, user, listing):
    donor = db.get(User, listing.donor_id)
    if donor.demo != user.demo:
        return False
    if user.role == "admin" or user.id in (listing.donor_id, listing.ngo_id):
        return True
    return (
        user.role == "ngo" and donor.active and listing.status == "AVAILABLE" and listing.deadline > now()
        and db.get(NGO, user.id).verification == "APPROVED"
    )


def get_listing(db, user, listing_id):
    listing = db.get(Donation, listing_id)
    if not listing or not can_view(db, user, listing):
        raise HTTPException(404, "Donation not found.")
    return listing


def serialize(db, listing, user, timestamp, ngo=None):
    keys = ("id", "name", "description", "category", "vegetarian", "weight", "servings", "locality", "deadline", "created_at", "completed_at")
    result = {key: getattr(listing, key) for key in keys}
    donor = db.get(User, listing.donor_id)
    declaration = db.get(Safety, listing.id)
    result.update(
        donor=donor.name, ngo=db.get(User, listing.ngo_id).name if listing.ngo_id else None,
        status="EXPIRED" if listing.status in {"AVAILABLE", "ACCEPTED"} and listing.deadline <= timestamp else listing.status,
        urgency=urgency(listing.deadline, timestamp),
        has_photo=db.scalar(select(Donation.photo.is_not(None)).where(Donation.id == listing.id)),
        safety={key: getattr(declaration, key) for key in ("prepared_at", "storage", "allergens", "packaged", "declared")},
        distance_km=round(distance_km(listing.lat, listing.lon, ngo.lat, ngo.lon), 1) if ngo else None,
        eligible=bool(ngo and donor.active and matching(listing, ngo, timestamp)),
    )
    private = user.id == listing.donor_id or (
        listing.ngo_id == user.id and listing.status in {"ACCEPTED", "PICKED_UP", "COMPLETED"}
    )
    if private:
        result.update(address=listing.address, lat=listing.lat, lon=listing.lon)
    else:
        result["approx_lat"], result["approx_lon"] = round(listing.lat, 2), round(listing.lon, 2)
    return result


def alert(db, user_id, listing, kind, message):
    db.add(Notification(user_id=user_id, donation_id=listing.id, kind=kind, message=message))


def record_activity(db, listing_id, actor_id, action, detail=""):
    db.add(Activity(donation_id=listing_id, actor_id=actor_id, action=action, detail=detail[:250]))


def reencode_photo(upload):
    if upload is None:
        return None
    data = upload.file.read(5 * 1024**2 + 1)
    if len(data) > 5 * 1024**2:
        raise HTTPException(413, "Choose an image under 5 MB.")
    try:
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > 20_000_000:
                raise HTTPException(413, "Choose an image under 20 megapixels.")
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((1400, 1400))
            output = BytesIO()
            image.save(output, format="JPEG", quality=85)
            return output.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(422, "Choose a valid JPEG, PNG or WebP photo.") from None


@router.post("/donations", status_code=201)
def create_donation(user: Actor, db: DB, listing: Annotated[str, Form(max_length=10000)], image: Annotated[UploadFile | None, File()] = None):
    require(user, "donor")
    try:
        data = Listing.model_validate_json(listing)
    except ValidationError as error:
        raise HTTPException(422, error.errors(include_context=False, include_url=False, include_input=False)) from None
    timestamp = now()
    if not 0 < data.prepared_at <= timestamp < data.deadline <= timestamp + 7 * 86400:
        raise HTTPException(422, "Use a preparation time in the past and a collection deadline within the next seven days.")
    safety_keys = {"prepared_at", "storage", "allergens", "packaged", "declared"}
    item = Donation(donor_id=user.id, photo=reencode_photo(image), **data.model_dump(exclude=safety_keys))
    db.add(item)
    db.flush()
    db.add(Safety(donation_id=item.id, **data.model_dump(include=safety_keys)))
    record_activity(db, item.id, user.id, "AVAILABLE")
    for ngo, organization in active_ngos(db, user.demo):
        if matching(item, ngo, timestamp):
            alert(db, organization.id, item, "NEW", f"New nearby donation: {item.name}.")
    db.commit()
    return serialize(db, item, user, timestamp)


@router.get("/donations")
def list_donations(
    user: Actor, db: DB, view: Literal["mine", "discover", "all"] = "mine",
    category: Category | None = None, max_distance: Annotated[float | None, Field(gt=0, le=500)] = None,
    min_servings: Annotated[int | None, Field(ge=1, le=10000)] = None,
    priority: Literal["Critical", "High priority", "Normal priority"] | None = None,
):
    timestamp = now()
    query = select(Donation).join(User, User.id == Donation.donor_id).where(User.demo == user.demo)
    ngo = db.get(NGO, user.id) if user.role == "ngo" else None
    if view == "discover":
        require(user, "ngo")
        if ngo.verification != "APPROVED":
            return []
        query = query.where(Donation.status == "AVAILABLE", Donation.deadline > timestamp, User.active.is_(True))
        if category:
            query = query.where(Donation.category == category)
        if min_servings:
            query = query.where(Donation.servings >= min_servings)
    elif view == "all":
        require(user, "admin")
    else:
        require(user, "donor", "ngo")
        query = query.where(Donation.donor_id == user.id if user.role == "donor" else Donation.ngo_id == user.id)

    rows = db.scalars(query.order_by(Donation.deadline if view == "discover" else Donation.created_at.desc())).all()
    if view == "discover":
        radius = min(ngo.radius, max_distance or ngo.radius)
        rows = [
            item for item in rows
            if distance_km(item.lat, item.lon, ngo.lat, ngo.lon) <= radius
            and (not priority or urgency(item.deadline, timestamp) == priority)
        ]
    return [serialize(db, item, user, timestamp, ngo) for item in rows]


@router.get("/donations/{listing_id}")
def detail(listing_id: int, user: Actor, db: DB):
    item = get_listing(db, user, listing_id)
    ngo = db.get(NGO, user.id) if user.role == "ngo" else None
    result = serialize(db, item, user, now(), ngo)
    if user.role == "admin" or user.id in (item.donor_id, item.ngo_id):
        entries = db.scalars(select(Activity).where(Activity.donation_id == item.id).order_by(Activity.id)).all()
        result["history"] = [{key: getattr(entry, key) for key in ("action", "detail", "created_at")} for entry in entries]
    return result


@router.get("/donations/{listing_id}/photo")
def photo(listing_id: int, user: Actor, db: DB):
    item = get_listing(db, user, listing_id)
    if not item.photo:
        raise HTTPException(404, "Photo unavailable.")
    return Response(item.photo, media_type="image/jpeg", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.get("/donations/{listing_id}/matches")
def matches(listing_id: int, user: Actor, db: DB):
    require(user, "donor")
    item = get_listing(db, user, listing_id)
    if item.donor_id != user.id:
        raise HTTPException(404, "Donation not found.")
    timestamp = now()
    results = []
    for ngo, organization in active_ngos(db, user.demo):
        rank = matching(item, ngo, timestamp)
        if rank:
            results.append(rank | {"id": organization.id, "name": organization.name, "locality": ngo.locality, "lat": round(ngo.lat, 2), "lon": round(ngo.lon, 2)})
    return sorted(results, key=lambda match: (-match["score"], match["distance_km"], match["id"]))


@router.get("/organizations")
def organizations(user: Actor, db: DB):
    return [
        {"id": organization.id, "name": organization.name, "locality": ngo.locality, "lat": round(ngo.lat, 2), "lon": round(ngo.lon, 2)}
        for ngo, organization in active_ngos(db, user.demo)
    ]


TRANSITIONS = {
    "accept": ("ngo", ("AVAILABLE",), "ACCEPTED"),
    "pickup": ("ngo", ("ACCEPTED",), "PICKED_UP"),
    "complete": ("ngo", ("PICKED_UP",), "COMPLETED"),
    "cancel": ("donor", ("AVAILABLE", "ACCEPTED"), "CANCELLED"),
    "reject": ("ngo", ("ACCEPTED", "PICKED_UP"), "REJECTED"),
}
MESSAGES = {
    "ACCEPTED": "An NGO accepted",
    "PICKED_UP": "Pickup confirmed for",
    "COMPLETED": "Distribution confirmed for",
    "CANCELLED": "The donor cancelled",
    "REJECTED": "The NGO marked as unsuitable",
}


@router.post("/donations/{listing_id}/transition")
def transition(listing_id: int, request: Transition, user: Actor, db: DB):
    role, sources, target = TRANSITIONS[request.action]
    require(user, role)
    item = db.get(Donation, listing_id)
    donor = db.get(User, item.donor_id) if item else None
    if not donor or donor.demo != user.demo:
        raise HTTPException(404, "Donation not found.")
    if request.action == "cancel" and item.donor_id != user.id:
        raise HTTPException(404, "Donation not found.")
    if role == "ngo" and request.action != "accept" and item.ngo_id != user.id:
        raise HTTPException(404, "Donation not found.")
    if item.status not in sources:
        raise HTTPException(409, "This donation changed status. Refresh and try again.")
    timestamp = now()
    database_time = (
        cast(func.strftime("%s", "now"), Integer) if db.get_bind().dialect.name == "sqlite"
        else extract("epoch", func.clock_timestamp())
    )
    values = {"status": target}
    conditions = [Donation.id == item.id, Donation.status.in_(sources), Donation.ngo_id == item.ngo_id]
    if request.action == "accept":
        ngo = db.get(NGO, user.id)
        if ngo.verification != "APPROVED":
            raise HTTPException(403, "Your NGO must be approved before accepting donations.")
        if not donor.active or not matching(item, ngo, timestamp):
            raise HTTPException(409, "This donation has expired or is outside your NGO's collection settings.")
        conditions.extend((
            Donation.deadline > database_time,
            select(NGO.user_id).join(User, User.id == NGO.user_id).where(
                NGO.user_id == user.id, NGO.verification == "APPROVED", NGO.available.is_(True), User.active.is_(True),
                NGO.capacity == ngo.capacity, NGO.radius == ngo.radius, NGO.categories == ngo.categories,
                NGO.lat == ngo.lat, NGO.lon == ngo.lon,
            ).exists(),
            select(User.id).where(User.id == donor.id, User.active.is_(True)).exists(),
        ))
        values["ngo_id"] = user.id
    if request.action in {"pickup", "cancel"}:
        conditions.append(Donation.deadline > database_time)
    if request.action == "complete":
        values["completed_at"] = timestamp
    if request.action == "reject" and len(request.reason) < 5:
        raise HTTPException(422, "Describe the handling or safety concern.")
    result = db.execute(update(Donation).where(*conditions).values(**values))
    if result.rowcount != 1:
        raise HTTPException(409, "This donation changed status. Refresh and try again.")
    record_activity(db, item.id, user.id, target, request.reason)
    if request.action == "reject":
        db.add(Report(donation_id=item.id, reporter_id=user.id, reason=request.reason))
    for recipient in {item.donor_id, item.ngo_id} - {None, user.id}:
        alert(db, recipient, item, target, f"{MESSAGES[target]} {item.name}.")
    db.commit()
    return serialize(db, item, user, timestamp)


@router.post("/donations/{listing_id}/reports", status_code=201)
def report_donation(listing_id: int, request: Complaint, user: Actor, db: DB):
    require(user, "ngo", "donor")
    item = get_listing(db, user, listing_id)
    report = Report(donation_id=item.id, reporter_id=user.id, reason=request.reason)
    db.add(report)
    record_activity(db, item.id, user.id, "REPORTED")
    db.commit()
    return {"id": report.id}
