import argparse
import getpass
import json
import os
import secrets

from sqlalchemy import select

from .accounts import add_user
from .auth import PRODUCTION, Register
from .db import DATA, Donation, Donor, NGO, Safety, Session, User, init_db, now
from .donations import record_activity


def seed_demo():
    if PRODUCTION:
        raise SystemExit("Demo accounts are disabled in production.")
    init_db()
    credentials = {}
    DATA.mkdir(parents=True, exist_ok=True)
    config = DATA / "demo-accounts.json"
    old_credentials = json.loads(config.read_text()) if config.exists() else {}
    with Session.begin() as db:
        roles = {}
        for role, name in [
            ("donor", "Green Table Café"), ("ngo", "Mysuru Food Collective"),
            ("admin", "Food Bridge Admin"), ("ngo", "Community Kitchen Mysuru"),
            ("ngo", "Chamundi Community Care")
        ]:
            extra = name in {"Community Kitchen Mysuru", "Chamundi Community Care"}
            email = f"{name.lower().replace(' ', '.')}@demo.foodbridge.example" if extra else f"{role}@demo.foodbridge.example"
            existing = db.scalar(select(User).where(User.email == email))
            if existing and not existing.demo:
                raise SystemExit(f"A real account already uses the reserved demo email {email}.")
            password = (old_credentials.get(role, {}).get("password") if not extra else None) or secrets.token_urlsafe(15)
            if existing and not extra and role not in old_credentials:
                from .auth import hash_password
                existing.password = hash_password(password)
            user = existing or add_user(db, email=email, password=password, name=name, role=role, demo=True)
            if not extra:
                roles[role] = user
                credentials[role] = {"email": email, "password": password}
            if existing:
                continue
            if role == "ngo":
                ngo = db.get(NGO, user.id)
                if name != "Chamundi Community Care":
                    ngo.verification = "APPROVED"
                ngo.locality = "Kuvempunagar" if not extra else "Saraswathipuram"
                ngo.lat, ngo.lon, ngo.capacity = (12.2884, 76.6259, 140) if not extra else (12.3054, 76.6269, 80)
            elif role == "donor":
                donor = db.get(Donor, user.id)
                donor.locality, donor.donor_type = "Gokulam", "Restaurant"

        if not db.scalar(select(Donation.id).where(Donation.donor_id == roles["donor"].id).limit(1)):
            timestamp = now()
            samples = [
                ("Vegetable pulao and raita", "Prepared meals", 36, 11.8, "Gokulam", 12.330, 76.632, 3200, False),
                ("Fresh market vegetables", "Produce", 24, 8.5, "Devaraja Mohalla", 12.311, 76.650, 9000, False),
                ("Whole wheat bread rolls", "Bakery", 42, 5.0, "Jayalakshmipuram", 12.322, 76.625, 15600, False),
                ("Rice, dal and vegetables", "Prepared meals", 55, 16.5, "Gokulam", 12.330, 76.632, 3600, True),
                ("Assorted fruit boxes", "Produce", 32, 9.2, "Vani Vilas Mohalla", 12.332, 76.637, 3600, True),
            ]
            for i, (name, category, servings, weight, area, lat, lon, deadline, completed) in enumerate(samples):
                created = timestamp - (i - 1) * 86400 if completed else timestamp
                donation = Donation(donor_id=roles["donor"].id, ngo_id=roles["ngo"].id if completed else None, name=name,
                                    description="Sample donation for the Food Bridge demonstration.", category=category, vegetarian=True,
                                    servings=servings, weight=weight, locality=area, address="Demo pickup point, Mysuru",
                                    lat=lat, lon=lon, created_at=created, deadline=created + deadline,
                                    status="COMPLETED" if completed else "AVAILABLE", completed_at=created + 3000 if completed else None)
                db.add(donation)
                db.flush()
                db.add(Safety(donation_id=donation.id, prepared_at=created - 1800, storage="Donor-declared covered storage",
                              allergens="Milk" if i == 0 else ("Wheat" if i == 2 else "None declared"), packaged=True, declared=True))
                record_activity(db, donation.id, roles["donor"].id, "AVAILABLE")
    with open(config, "w", opener=lambda path, flags: os.open(path, flags, 0o600)) as file:
        json.dump(credentials, file, indent=2)
    print("Demo accounts ready. Open the sign-in page and use the Donor, NGO or Admin demo buttons.")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--admin-email")
    args = parser.parse_args()
    if args.admin_email:
        password = getpass.getpass("Choose a password for the new administrator: ")
        identity = Register(email=args.admin_email, name="Food Bridge Admin", password=password, role="donor")
        init_db()
        with Session.begin() as db:
            if db.scalar(select(User.id).where(User.email == identity.email)):
                raise SystemExit("That email is already registered.")
            add_user(db, email=identity.email, password=identity.password, name=identity.name, role="admin")
        print("Administrator created.")
    else:
        seed_demo()


if __name__ == "__main__":
    main()
