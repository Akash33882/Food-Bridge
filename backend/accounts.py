import json
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Form
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .auth import Actor, DB, DUMMY_HASH, Name, PRODUCTION, Register, check_password, hash_password, require, token_for
from .db import DATA, Activity, Donor, NGO, User

router = APIRouter()
CATEGORIES = ("Prepared meals", "Produce", "Bakery", "Packaged")
DONOR_TYPES = ("Household", "Restaurant", "Hotel", "Hostel", "Cafeteria", "Event organizer")
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]


def account(user):
    return {key: getattr(user, key) for key in ("id", "name", "email", "role", "active", "demo", "created_at")}


def profile(db, user):
    row = db.get(Donor if user.role == "donor" else NGO, user.id) if user.role != "admin" else None
    keys = ("donor_type", "locality") if user.role == "donor" else ("locality", "lat", "lon", "capacity", "radius", "available", "categories", "verification")
    return account(user) | ({key: getattr(row, key) for key in keys} if row else {})


def add_user(db, *, email, password, name, role, demo=False):
    user = User(email=email, password=hash_password(password), name=name, role=role, demo=demo)
    db.add(user)
    db.flush()
    if role == "donor":
        db.add(Donor(user_id=user.id))
    if role == "ngo":
        db.add(NGO(user_id=user.id))
    db.flush()
    return user


@router.post("/register", status_code=201)
def register(data: Register, db: DB):
    try:
        user = add_user(db, **data.model_dump())
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account already uses that email.") from None
    return {"access_token": token_for(user), "token_type": "bearer", "user": profile(db, user)}


@router.post("/login")
def login(db: DB, username: Annotated[str, Form(max_length=254)], password: Annotated[str, Form(max_length=128)]):
    user = db.scalar(select(User).where(User.email == username.strip().lower()))
    valid = check_password(password, user.password if user else DUMMY_HASH)
    if not user or not valid or not user.active or (PRODUCTION and user.demo):
        raise HTTPException(401, "Check your email and password or contact your administrator.")
    return {"access_token": token_for(user), "token_type": "bearer", "user": profile(db, user)}


@router.get("/demo")
def demo_status():
    if PRODUCTION or not (DATA / "demo-accounts.json").exists():
        return {"roles": []}
    return {"roles": list(json.loads((DATA / "demo-accounts.json").read_text()))}


@router.post("/demo/{role}")
def demo_login(role: Literal["donor", "ngo", "admin"], db: DB):
    if PRODUCTION or not (DATA / "demo-accounts.json").exists():
        raise HTTPException(404, "Demo sign-in is disabled.")
    email = json.loads((DATA / "demo-accounts.json").read_text()).get(role, {}).get("email")
    user = db.scalar(select(User).where(User.email == email, User.demo.is_(True), User.role == role, User.active.is_(True)))
    if not user:
        raise HTTPException(404, "Demo account unavailable.")
    return {"access_token": token_for(user), "token_type": "bearer", "user": profile(db, user)}


class DonorProfile(BaseModel):
    name: Name
    locality: ShortText
    donor_type: Literal["Household", "Restaurant", "Hotel", "Hostel", "Cafeteria", "Event organizer"]


class NGOProfile(BaseModel):
    name: Name
    locality: ShortText
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    capacity: int = Field(ge=1, le=10000)
    radius: float = Field(gt=0, le=500)
    categories: list[Literal["Prepared meals", "Produce", "Bakery", "Packaged"]] = Field(min_length=1, max_length=4)
    available: bool


@router.get("/me")
def me(db: DB, user: Actor):
    return profile(db, user)


@router.put("/me/donor")
def update_donor(data: DonorProfile, db: DB, user: Actor):
    require(user, "donor")
    row = db.get(Donor, user.id)
    user.name = data.name
    row.locality, row.donor_type = data.locality, data.donor_type
    db.commit()
    return profile(db, user)


@router.put("/me/ngo")
def update_ngo(data: NGOProfile, db: DB, user: Actor):
    require(user, "ngo")
    row = db.get(NGO, user.id)
    user.name = data.name
    for key, value in data.model_dump(exclude={"name", "categories"}).items():
        setattr(row, key, value)
    row.categories = ",".join(dict.fromkeys(data.categories))
    db.commit()
    return profile(db, user)


class Verification(BaseModel):
    status: Literal["APPROVED", "REJECTED", "PENDING"]


class UserStatus(BaseModel):
    active: bool


@router.get("/admin/users")
def users(db: DB, user: Actor):
    require(user, "admin")
    records = db.scalars(select(User).where(User.demo == user.demo).order_by(User.id.desc())).all()
    return [profile(db, record) for record in records]


@router.patch("/admin/ngos/{user_id}")
def verify(user_id: int, data: Verification, db: DB, user: Actor):
    require(user, "admin")
    target = db.get(User, user_id)
    if not target or target.demo != user.demo or target.role != "ngo":
        raise HTTPException(404, "NGO not found.")
    row = db.get(NGO, target.id)
    row.verification = data.status
    db.add(Activity(actor_id=user.id, action="NGO_VERIFICATION", detail=f"Account {target.id}: {data.status}"))
    db.commit()
    return profile(db, target)


@router.patch("/admin/users/{user_id}")
def change_user(user_id: int, data: UserStatus, db: DB, user: Actor):
    require(user, "admin")
    target = db.get(User, user_id)
    if not target or target.demo != user.demo:
        raise HTTPException(404, "Account not found.")
    if target.role == "admin":
        raise HTTPException(403, "Administrator accounts are managed through the deployment console.")
    target.active = data.active
    db.add(Activity(actor_id=user.id, action="ACCOUNT_STATUS", detail=f"Account {target.id}: {'active' if data.active else 'suspended'}"))
    db.commit()
    return account(target)
