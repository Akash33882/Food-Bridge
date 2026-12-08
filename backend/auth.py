import hashlib
import hmac
import os
import secrets
from typing import Annotated, Literal

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy.orm import Session as DBSession

from .db import Session, User, now

PRODUCTION = os.getenv("FOODBRIDGE_PRODUCTION") == "1"
SECRET = os.getenv("FOODBRIDGE_SECRET") or ("" if PRODUCTION else secrets.token_urlsafe(48))
if len(SECRET) < 32:
    raise RuntimeError("FOODBRIDGE_SECRET must contain at least 32 characters.")

ALGORITHM = "HS256"
oauth = OAuth2PasswordBearer(tokenUrl="/api/login")
Email = Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=100)]
Password = Annotated[str, Field(min_length=8, max_length=128)]


class Register(BaseModel):
    email: Email
    password: Password
    name: Name
    role: Literal["donor", "ngo"]


def get_db():
    with Session() as db:
        yield db


DB = Annotated[DBSession, Depends(get_db)]


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**15, r=8, p=1, maxmem=64 * 1024**2)
    return f"{salt}:{digest.hex()}"


def check_password(password, stored):
    return hmac.compare_digest(hash_password(password, stored.split(":")[0]), stored)


DUMMY_HASH = hash_password(secrets.token_urlsafe())


def token_for(user):
    return jwt.encode({"sub": str(user.id), "iat": now(), "exp": now() + 8 * 3600, "aud": "food-bridge"}, SECRET, algorithm=ALGORITHM)


def current_user(db: DB, token: Annotated[str, Depends(oauth)]):
    error = HTTPException(401, "Your session has expired or is invalid.", headers={"WWW-Authenticate": "Bearer"})
    try:
        payload = jwt.decode(token, SECRET, algorithms=[ALGORITHM], audience="food-bridge", options={"require": ["exp", "iat", "sub"]})
        user = db.get(User, int(payload["sub"]))
    except (jwt.InvalidTokenError, ValueError):
        raise error from None
    if user is None or not user.active or (PRODUCTION and user.demo):
        raise error
    return user


Actor = Annotated[User, Depends(current_user)]


def require(user, *roles):
    if user.role not in roles:
        raise HTTPException(403, "This action is unavailable for your role.")
