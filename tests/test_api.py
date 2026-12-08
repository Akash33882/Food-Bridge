import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import sessionmaker

from backend.accounts import add_user
from backend.auth import get_db
from backend.db import Donation, init_db, make_engine, now
from backend.donations import distance_km, matching
from backend.insights import maintain
from backend.main import create_app

PASSWORD = "local-test-password"


@pytest.fixture
def environment(tmp_path):
    engine = make_engine("sqlite:///" + str(tmp_path / "test.sqlite"))
    init_db(engine)
    session = sessionmaker(engine, expire_on_commit=False)
    app = create_app(background=False)

    def use_test_db():
        with session() as db:
            yield db

    app.dependency_overrides[get_db] = use_test_db
    with session.begin() as db:
        add_user(db, name="Test Admin", email="admin@example.test", password=PASSWORD, role="admin")
    with TestClient(app) as client:
        yield client, session
    engine.dispose()


def headers(response):
    assert response.is_success, response.text
    return {"Authorization": "Bearer " + response.json()["access_token"]}


def login(client, email):
    return client.post("/api/login", data={"username": email, "password": PASSWORD})


def register(client, role, name):
    response = client.post("/api/register", json={
        "role": role, "name": name, "email": f"{name.replace(' ', '.').lower()}@example.test", "password": PASSWORD
    })
    return headers(response), response.json()["user"]["id"]


def approve(client, admin, organization):
    response = client.patch(f"/api/admin/ngos/{organization}", headers=admin, json={"status": "APPROVED"})
    assert response.status_code == 200, response.text


def listing(**changes):
    return {
        "name": "Mixed vegetable boxes", "description": "Fresh vegetable boxes", "category": "Produce",
        "vegetarian": True, "weight": 4.2, "servings": 14, "locality": "Mysuru",
        "address": "Private test address", "lat": 12.3053, "lon": 76.6552,
        "deadline": now() + 2700, "prepared_at": now() - 1200, "storage": "Covered",
        "allergens": "None declared", "packaged": True, "declared": True,
    } | changes


def create(client, actor, *, photo=None, **changes):
    files = {"image": photo} if photo else None
    return client.post("/api/donations", data={"listing": json.dumps(listing(**changes))}, files=files, headers=actor)


def transition(client, item, actor, action, reason=""):
    return client.post(f"/api/donations/{item}/transition", headers=actor, json={"action": action, "reason": reason})


@pytest.fixture
def actors(environment):
    client, _ = environment
    admin = headers(login(client, "admin@example.test"))
    donor, _ = register(client, "donor", "Test Donor")
    ngo, ngo_id = register(client, "ngo", "Test NGO")
    return client, admin, donor, ngo, ngo_id


def test_registration_login_and_role_access(environment, actors):
    client, session = environment
    _, admin, donor, ngo, _ = actors
    assert client.get("/api/me").status_code == 401
    assert login(client, "test.donor@example.test").status_code == 200
    assert client.post("/api/login", data={"username": "test.donor@example.test", "password": "incorrect"}).status_code == 401
    assert client.post("/api/register", json={"role":"admin", "name":"Admin Two", "email":"admin2@example.test", "password":PASSWORD}).status_code == 422
    assert client.post("/api/register", json={"role":"donor", "name":"Test Donor", "email":"test.donor@example.test", "password":PASSWORD}).status_code == 409
    assert client.get("/api/admin/users", headers=donor).status_code == 403
    assert client.get("/api/admin/users", headers=admin).status_code == 200
    assert create(client, ngo).status_code == 403


def test_validation_and_image(actors):
    client, _, donor, _, _ = actors
    for fields in [{"servings": 0}, {"packaged": False}, {"lat": 91}, {"deadline": now()-1}, {"allergens": ""}]:
        assert create(client, donor, **fields).status_code == 422
    assert create(client, donor, photo=("fake.png", b"not an image", "image/png")).status_code == 422
    pixels = BytesIO()
    Image.new("RGB", (20, 20), "#228833").save(pixels, "PNG")
    valid = create(client, donor, photo=("food.png", pixels.getvalue(), "image/png"))
    assert valid.status_code == 201, valid.text
    item = valid.json()["id"]
    result = client.get(f"/api/donations/{item}/photo", headers=donor)
    assert result.headers["content-type"] == "image/jpeg"
    assert Image.open(BytesIO(result.content)).size == (20, 20)


def test_full_lifecycle_privacy_impact_and_notifications(actors):
    client, admin, donor, ngo, ngo_id = actors
    unassigned, outsider = register(client, "ngo", "Other NGO")
    approve(client, admin, outsider)
    other_donor, _ = register(client, "donor", "Other Donor")
    pending = create(client, donor)
    assert pending.status_code == 201, pending.text
    item = pending.json()["id"]
    assert client.get("/api/donations?view=discover", headers=ngo).json() == []
    assert transition(client, item, ngo, "accept").status_code == 403
    assert client.get(f"/api/donations/{item}", headers=other_donor).status_code == 404
    approve(client, admin, ngo_id)
    results = client.get("/api/donations?view=discover&category=Produce&max_distance=1&min_servings=10&priority=Critical", headers=ngo).json()
    assert [row["id"] for row in results] == [item]
    assert not {"address", "lat", "lon"} & results[0].keys()
    assert results[0]["approx_lat"] == 12.31
    ranked = client.get(f"/api/donations/{item}/matches", headers=donor).json()
    assert len(ranked) == 2
    assert set(ranked[0]["components"]) == {"distance", "urgency", "capacity", "compatibility", "availability"}
    assert ranked[0]["score"] == 83

    accepted = transition(client, item, ngo, "accept")
    assert accepted.is_success, accepted.text
    assert accepted.json()["address"] == "Private test address"
    assert transition(client, item, unassigned, "accept").status_code == 409
    assert transition(client, item, unassigned, "pickup").status_code == 404
    assert client.get(f"/api/donations/{item}", headers=unassigned).status_code == 404
    assert any(entry["kind"] == "ACCEPTED" for entry in client.get("/api/notifications", headers=donor).json())
    assert transition(client, item, ngo, "complete").status_code == 409
    assert transition(client, item, ngo, "pickup").json()["status"] == "PICKED_UP"
    assert transition(client, item, ngo, "complete").json()["status"] == "COMPLETED"
    assert client.get("/api/impact", headers=donor).json()["servings"] == 14
    assert client.get("/api/impact", headers=ngo).json()["weight_kg"] == 4.2
    assert client.get("/api/impact", headers=admin).json()["completed"] == 1
    timeline = client.get(f"/api/donations/{item}", headers=donor).json()["history"]
    assert [entry["action"] for entry in timeline] == ["AVAILABLE", "ACCEPTED", "PICKED_UP", "COMPLETED"]


def test_expired_and_background_sweep(environment, actors):
    client, session = environment
    _, admin, donor, ngo, ngo_id = actors
    approve(client, admin, ngo_id)
    item = create(client, donor).json()["id"]
    assert transition(client, item, ngo, "accept").is_success
    second = create(client, donor).json()["id"]
    with session.begin() as db:
        db.get(Donation, item).deadline = now() - 5
        db.get(Donation, second).deadline = now() - 5
    assert client.get("/api/donations?view=discover", headers=ngo).json() == []
    assert transition(client, second, ngo, "accept").status_code == 409
    assert transition(client, item, ngo, "pickup").status_code == 409
    with session() as db:
        maintain(db, now())
        maintain(db, now())
        assert db.get(Donation, second).status == "EXPIRED"
        assert db.get(Donation, item).status == "EXPIRED"
    assert client.get(f"/api/donations/{item}", headers=ngo).json().get("address") is None


def test_two_concurrent_claims(actors):
    client, admin, donor, ngo, ngo_id = actors
    alternative, alternative_id = register(client, "ngo", "Other NGO")
    approve(client, admin, ngo_id)
    approve(client, admin, alternative_id)
    item = create(client, donor).json()["id"]
    barrier = Barrier(2, timeout=10)

    def claim(actor):
        barrier.wait()
        return transition(client, item, actor, "accept")

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(claim, [ngo, alternative]))
    assert sorted(result.status_code for result in results) == [200, 409]
    winner = next(result.json()["ngo"] for result in results if result.is_success)
    assert client.get(f"/api/donations/{item}", headers=donor).json()["ngo"] == winner


def test_rejection_reports_and_suspension(actors):
    client, admin, donor, ngo, ngo_id = actors
    approve(client, admin, ngo_id)
    item = create(client, donor).json()["id"]
    assert transition(client, item, ngo, "accept").is_success
    assert transition(client, item, ngo, "reject", "Packaging was damaged.").json()["status"] == "REJECTED"
    reports = client.get("/api/admin/reports", headers=admin).json()
    assert reports[0]["reason"] == "Packaging was damaged."
    assert client.patch(f"/api/admin/reports/{reports[0]['id']}", headers=admin, json={"resolution":"Reviewed with donor."}).is_success
    assert client.patch(f"/api/admin/users/{ngo_id}", headers=admin, json={"active":False}).is_success
    assert client.get("/api/me", headers=ngo).status_code == 401
    second = create(client, donor).json()["id"]
    assert transition(client, second, donor, "cancel").json()["status"] == "CANCELLED"
    assert client.get("/api/impact", headers=donor).json()["servings"] == 0


def test_matching_boundaries():
    from types import SimpleNamespace
    item = SimpleNamespace(lat=0, lon=0, deadline=3600, status="AVAILABLE", category="Produce", servings=20)
    ngo = SimpleNamespace(lat=0, lon=0, capacity=20, radius=10, categories="Produce", verification="APPROVED", available=True)
    assert distance_km(0, 0, 0, 1) == pytest.approx(111.195, abs=0.01)
    assert matching(item, ngo, 0)["score"] == 100
    for change in ({"capacity": 19}, {"verification": "PENDING"}, {"categories": "Bakery"}, {"lon": 1}, {"available": False}):
        altered = SimpleNamespace(**(vars(ngo) | change))
        assert matching(item, altered, 0) is None
    assert matching(item, ngo, 3600) is None
