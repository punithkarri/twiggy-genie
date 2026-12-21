"""Phase 1 tests: Authentication, profiles, exact /api/eval/token contract, and seeded dataset."""

from __future__ import annotations

from sqlalchemy import func, select

from app.database import SessionLocal
from app.models import Dish, Restaurant
from conftest import auth_headers, create_eval_token
from seed_database import DEMO_EMAIL, DEMO_PASSWORD, seed_database


def test_seed_is_idempotent_and_preserves_exact_ids():
    summary = seed_database(create_demo_user=True)
    assert summary["restaurants_inserted"] == 0
    assert summary["restaurants_total"] == 120
    assert summary["dishes_inserted"] == 0
    assert summary["dishes_total"] == 3000

    db = SessionLocal()
    try:
        r001 = db.get(Restaurant, "R001")
        assert r001 is not None and r001.is_open is True and r001.city == "Bengaluru"
        d0001 = db.get(Dish, "D0001")
        assert d0001 is not None and d0001.restaurant_id == "R001" and d0001.veg_type == "veg"
        closed_count = db.scalar(select(func.count(Restaurant.id)).where(Restaurant.is_open.is_(False)))
        assert closed_count == 9
    finally:
        db.close()


def test_health_and_ready(client):
    assert client.get("/health").status_code == 200
    assert client.get("/ready").json()["database"] == "connected"


def test_register_login_profile_and_invalid_credentials(client):
    reg = client.post(
        "/api/auth/register",
        json={
            "email": "alice@example.com",
            "password": "StrongPassword123",
            "full_name": "Alice Rao",
            "city": "Mumbai",
            "diet": "jain",
            "allergens": ["peanuts", "milk"],
            "default_budget": 450,
        },
    )
    assert reg.status_code == 201, reg.text
    token = reg.json()["token"]
    user = reg.json()["user"]
    assert user["diet"] == "jain"
    # Allergen aliases normalized
    assert user["allergens"] == ["dairy", "peanut"]

    # Duplicate registration fails cleanly
    dup = client.post(
        "/api/auth/register",
        json={"email": "alice@example.com", "password": "StrongPassword123"},
    )
    assert dup.status_code == 409

    # Wrong password rejected
    bad = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword"},
    )
    assert bad.status_code == 401

    # Valid login works
    ok_login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword123"},
    )
    assert ok_login.status_code == 200

    # Profile update works
    upd = client.put(
        "/api/profile",
        headers=auth_headers(token),
        json={"address": "Bandra West, Mumbai", "default_budget": 600},
    )
    assert upd.status_code == 200
    assert upd.json()["address"] == "Bandra West, Mumbai"
    assert upd.json()["default_budget"] == 600.0


def test_demo_account_login(client):
    resp = client.post("/api/auth/login", json={"email": DEMO_EMAIL, "password": DEMO_PASSWORD})
    assert resp.status_code == 200
    assert resp.json()["user"]["city"] == "Bengaluru"


def test_eval_token_exact_contract_and_isolation(client):
    t1 = create_eval_token(client, diet="veg", allergens=["peanuts"], city="Mumbai", budget=500)
    t2 = create_eval_token(client, diet="veg", allergens=["peanuts"], city="Mumbai", budget=500)
    assert t1 != t2

    p1 = client.get("/api/profile", headers=auth_headers(t1)).json()
    p2 = client.get("/api/profile", headers=auth_headers(t2)).json()
    assert p1["user_id"] != p2["user_id"]
    assert p1["is_eval"] is True
    assert p1["city"] == "Mumbai"
    assert p1["diet"] == "veg"
    assert p1["allergens"] == ["peanut"]
    assert p1["default_budget"] == 500.0

    # Invalid diet rejected
    bad = client.post("/api/eval/token", json={"diet": "keto", "allergens": [], "city": "Mumbai"})
    assert bad.status_code == 422


def test_unauthenticated_and_forged_token_rejected(client):
    assert client.get("/api/profile").status_code == 401
    assert client.get("/api/profile", headers=auth_headers("not.a.real.jwt")).status_code == 401
