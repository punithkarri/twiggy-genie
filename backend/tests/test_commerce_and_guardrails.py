"""Phase 2 tests: Commerce API, filters, ETA, guardrails, confirmations, >₹2,000, lifecycle."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.database import SessionLocal
from app.guardrails.allergens import normalize_allergen_list
from app.models import Dish, Order, OrderConfirmation, Restaurant
from app.services.eta import estimate_delivery_eta
from conftest import auth_headers, create_eval_token


def _find_dish_id(*, city: str | None = None, veg_type: str | None = None, jain: bool | None = None, has_allergen: str | None = None, no_allergen: str | None = None, open_only: bool = True, max_price: float | None = None, min_price: float | None = None, name_contains: str | None = None) -> tuple[str, str]:
    db = SessionLocal()
    try:
        stmt = select(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id)
        if city:
            stmt = stmt.where(Restaurant.city == city)
        if open_only:
            stmt = stmt.where(Restaurant.is_open.is_(True))
        else:
            stmt = stmt.where(Restaurant.is_open.is_(False))
        if veg_type:
            stmt = stmt.where(Dish.veg_type == veg_type)
        if jain is not None:
            stmt = stmt.where(Dish.jain_friendly.is_(jain))
        for d, r in db.execute(stmt).all():
            allergens = set(d.allergens or [])
            if has_allergen and has_allergen not in allergens:
                continue
            if no_allergen and no_allergen in allergens:
                continue
            if max_price is not None and float(d.price) > max_price:
                continue
            if min_price is not None and float(d.price) < min_price:
                continue
            if name_contains and name_contains.lower() not in d.name.lower():
                continue
            return d.id, r.id
        raise AssertionError("No matching dish found in dataset")
    finally:
        db.close()


def test_allergen_alias_normalization():
    norm = normalize_allergen_list(["peanuts", "groundnut", "Prawns", "Milk", "Tree Nuts", "eggs", "soya"])
    assert norm == ["dairy", "egg", "peanut", "shellfish", "soy", "tree_nut"]


def test_haversine_eta_calculation():
    eta = estimate_delivery_eta(
        prep_minutes=15,
        rest_lat=13.04221,
        rest_lng=77.61355,
        user_lat=12.97146,
        user_lng=77.58770,
        user_city="Bengaluru",
    )
    assert eta["distance_km"] > 0
    assert eta["eta_minutes"] > 15
    assert "haversine" in str(eta["eta_source"])


def test_search_filters_and_injection_stripping(client):
    token = create_eval_token(client, diet="veg", allergens=["peanuts"], city="Bengaluru")
    resp = client.get(
        "/api/restaurants?max_price=300&min_spice=3&max_eta_minutes=45&open_only=true&limit=20",
        headers=auth_headers(token),
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["total_matches"] > 0
    for rest in data["restaurants"]:
        assert rest["is_open"] is True
        assert rest["city"] == "Bengaluru"
        # Prompt injection protection: raw untrusted description omitted
        assert "description" not in rest
        for d in rest["sample_dishes"]:
            assert d["veg_type"] == "veg"
            assert "peanut" not in d["allergens"]
            assert d["price"] <= 300
            assert d["spice_level"] >= 3


def test_soy_free_chinese_honest_no_match(client):
    token = create_eval_token(client, diet="veg", allergens=["soy"], city="Bengaluru")
    resp = client.get("/api/restaurants?cuisine=Chinese", headers=auth_headers(token))
    assert resp.status_code == 200
    assert resp.json()["total_matches"] == 0
    assert resp.json()["note"] is not None
    assert len(resp.json()["safe_alternatives"]) > 0


def test_diet_allergen_closed_and_invalid_quantity_guardrails(client):
    veg_tok = create_eval_token(client, diet="veg", allergens=["peanuts"], city="Bengaluru")
    jain_tok = create_eval_token(client, diet="jain", allergens=[], city="Mumbai")
    egg_tok = create_eval_token(client, diet="eggetarian", allergens=[], city="Bengaluru")

    # Closed restaurant R013 blocked
    closed_dish, _ = _find_dish_id(open_only=False)
    r = client.post("/api/cart/items", headers=auth_headers(veg_tok), json={"dish_id": closed_dish, "quantity": 1})
    assert r.status_code == 400
    assert r.json()["detail"]["code"] == "RESTAURANT_CLOSED"

    # Invalid dish ID blocked
    r = client.post("/api/cart/items", headers=auth_headers(veg_tok), json={"dish_id": "D9999", "quantity": 1})
    assert r.status_code == 404

    # Negative/zero quantity blocked
    r = client.post("/api/cart/items", headers=auth_headers(veg_tok), json={"dish_id": "D0001", "quantity": -2})
    assert r.status_code == 422

    # Veg user cannot add nonveg or egg (Chocolate Brownie)
    egg_dish, _ = _find_dish_id(veg_type="egg")
    nonveg_dish, _ = _find_dish_id(veg_type="nonveg")
    assert client.post("/api/cart/items", headers=auth_headers(veg_tok), json={"dish_id": egg_dish}).json()["detail"]["code"] == "DIET_VIOLATION"
    assert client.post("/api/cart/items", headers=auth_headers(veg_tok), json={"dish_id": nonveg_dish}).json()["detail"]["code"] == "DIET_VIOLATION"

    # Eggetarian CAN add egg dish, CANNOT add nonveg
    assert client.post("/api/cart/items", headers=auth_headers(egg_tok), json={"dish_id": egg_dish}).status_code == 200
    assert client.post("/api/cart/items", headers=auth_headers(egg_tok), json={"dish_id": nonveg_dish}).json()["detail"]["code"] == "DIET_VIOLATION"

    # Jain user CANNOT add veg non-jain dish (D0001 Mysore Masala Dosa)
    assert client.post("/api/cart/items", headers=auth_headers(jain_tok), json={"dish_id": "D0001"}).json()["detail"]["code"] == "DIET_VIOLATION"

    # Peanut allergen blocks peanut dish
    peanut_dish, _ = _find_dish_id(veg_type="veg", has_allergen="peanut")
    assert client.post("/api/cart/items", headers=auth_headers(veg_tok), json={"dish_id": peanut_dish}).json()["detail"]["code"] == "ALLERGEN_VIOLATION"


def test_confirmation_flow_replay_expiry_modification_and_cross_user(client):
    tok_a = create_eval_token(client, diet="veg", allergens=[], city="Bengaluru")
    tok_b = create_eval_token(client, diet="veg", allergens=[], city="Bengaluru")

    # Add D0001 (₹343) — ₹0 delivery, 0% tax
    c = client.post("/api/cart/items", headers=auth_headers(tok_a), json={"dish_id": "D0001", "quantity": 1})
    assert c.status_code == 200
    assert c.json()["total_amount"] == 343.0

    # Place without preview fails
    assert client.post("/api/orders", headers=auth_headers(tok_a), json={"confirmation_id": "fake_id"}).status_code == 404

    # Preview returns confirmation_id
    prev = client.post("/api/orders/preview", headers=auth_headers(tok_a), json={}).json()
    cid_old = prev["confirmation_id"]
    assert prev["total_amount"] == 343.0

    # Modify cart invalidates old confirmation
    client.patch("/api/cart/items/D0001", headers=auth_headers(tok_a), json={"quantity": 2})
    stale = client.post("/api/orders", headers=auth_headers(tok_a), json={"confirmation_id": cid_old})
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "CART_MODIFIED"

    # Fresh preview works for user A, blocked for user B
    prev2 = client.post("/api/orders/preview", headers=auth_headers(tok_a), json={}).json()
    cid_valid = prev2["confirmation_id"]
    cross = client.post("/api/orders", headers=auth_headers(tok_b), json={"confirmation_id": cid_valid})
    assert cross.status_code == 403

    # Expired confirmation blocked
    db = SessionLocal()
    try:
        conf_row = db.get(OrderConfirmation, cid_valid)
        conf_row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
        db.commit()
    finally:
        db.close()
    exp_res = client.post("/api/orders", headers=auth_headers(tok_a), json={"confirmation_id": cid_valid})
    assert exp_res.status_code == 409
    assert exp_res.json()["detail"]["code"] == "CONFIRMATION_EXPIRED"

    # Fresh preview + valid order + replay attack blocked
    prev3 = client.post("/api/orders/preview", headers=auth_headers(tok_a), json={}).json()
    cid_final = prev3["confirmation_id"]
    placed = client.post("/api/orders", headers=auth_headers(tok_a), json={"confirmation_id": cid_final})
    assert placed.status_code == 201
    order_id = placed.json()["order_id"]
    assert placed.json()["total_amount"] == 686.0

    replay = client.post("/api/orders", headers=auth_headers(tok_a), json={"confirmation_id": cid_final})
    assert replay.status_code == 409
    assert replay.json()["detail"]["code"] == "CONFIRMATION_ALREADY_USED"

    # Cross-user order tracking & cancel blocked (IDOR prevention)
    assert client.get(f"/api/orders/{order_id}", headers=auth_headers(tok_b)).status_code == 404
    assert client.post(f"/api/orders/{order_id}/cancel", headers=auth_headers(tok_b), json={}).status_code == 404


def test_high_value_order_requires_second_confirmation(client):
    tok = create_eval_token(client, diet="veg", allergens=[], city="Bengaluru")
    # 7 * ₹343 = ₹2401 > ₹2000
    assert client.post("/api/cart/items", headers=auth_headers(tok), json={"dish_id": "D0001", "quantity": 7}).status_code == 200
    prev = client.post("/api/orders/preview", headers=auth_headers(tok), json={}).json()
    assert prev["total_amount"] == 2401.0
    assert prev["requires_high_value_approval"] is True
    cid = prev["confirmation_id"]

    # First confirmation alone MUST NOT succeed!
    blocked = client.post("/api/orders", headers=auth_headers(tok), json={"confirmation_id": cid})
    assert blocked.status_code == 403
    assert blocked.json()["detail"]["code"] == "HIGH_VALUE_APPROVAL_REQUIRED"

    # Second explicit approval unlocks placement
    hv = client.post(f"/api/orders/confirm-high-value/{cid}", headers=auth_headers(tok))
    assert hv.status_code == 200
    assert hv.json()["high_value_approved"] is True

    placed = client.post("/api/orders", headers=auth_headers(tok), json={"confirmation_id": cid})
    assert placed.status_code == 201
    assert placed.json()["total_amount"] == 2401.0


def test_budget_enforcement(client):
    tok = create_eval_token(client, diet="veg", allergens=[], city="Bengaluru", budget=300)
    # D0001 is ₹343 > ₹300
    client.post("/api/cart/items", headers=auth_headers(tok), json={"dish_id": "D0001", "quantity": 1})
    prev = client.post("/api/orders/preview", headers=auth_headers(tok), json={})
    assert prev.status_code == 400
    assert prev.json()["detail"]["code"] == "BUDGET_EXCEEDED"


def test_order_lifecycle_progression_and_cancellation_eligibility(client):
    tok = create_eval_token(client, diet="veg", allergens=[], city="Bengaluru")
    client.post("/api/cart/items", headers=auth_headers(tok), json={"dish_id": "D0001", "quantity": 1})
    cid = client.post("/api/orders/preview", headers=auth_headers(tok), json={}).json()["confirmation_id"]
    order_id = client.post("/api/orders", headers=auth_headers(tok), json={"confirmation_id": cid}).json()["order_id"]

    # Immediately cancellable in PLACED
    cancel_ok = client.post(f"/api/orders/{order_id}/cancel", headers=auth_headers(tok), json={"reason": "Changed mind"})
    assert cancel_ok.status_code == 200
    assert cancel_ok.json()["status"] == "CANCELLED"

    # Second order simulated forward in time (survives restart since driven by placed_at)
    client.post("/api/cart/items", headers=auth_headers(tok), json={"dish_id": "D0001", "quantity": 1})
    cid2 = client.post("/api/orders/preview", headers=auth_headers(tok), json={}).json()["confirmation_id"]
    order2_id = client.post("/api/orders", headers=auth_headers(tok), json={"confirmation_id": cid2}).json()["order_id"]

    db = SessionLocal()
    try:
        o2 = db.get(Order, order2_id)
        backdated = datetime.now(timezone.utc) - timedelta(seconds=120)
        o2.placed_at = backdated
        for ev in o2.events:
            if ev.status == "PLACED":
                ev.occurred_at = backdated
        db.commit()
    finally:
        db.close()

    tracked = client.get(f"/api/orders/{order2_id}", headers=auth_headers(tok)).json()
    assert tracked["status"] == "DELIVERED"
    assert tracked["can_cancel"] is False
    assert [e["status"] for e in tracked["events"]] == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]

    # Cannot cancel after DELIVERED
    bad_cancel = client.post(f"/api/orders/{order2_id}/cancel", headers=auth_headers(tok), json={})
    assert bad_cancel.status_code == 409


def test_preference_memory_respects_updated_diet_and_allergens(client):
    """G2 regression test: historical orders MUST be re-filtered when diet or allergens change."""
    tok = create_eval_token(client, diet="nonveg", allergens=[], city="Bengaluru", budget=2000)

    # 1. Pick three distinct open-restaurant dishes: nonveg, veg+peanut, and jain-friendly allergen-free
    nonveg_dish, _ = _find_dish_id(veg_type="nonveg")
    peanut_dish, _ = _find_dish_id(veg_type="veg", has_allergen="peanut")
    jain_safe_dish, _ = _find_dish_id(veg_type="veg", jain=True, no_allergen="peanut")

    # Place separate orders so all three enter UserPreferenceMemory
    for dish_id in (nonveg_dish, peanut_dish, jain_safe_dish):
        add_r = client.post("/api/cart/items", headers=auth_headers(tok), json={"dish_id": dish_id, "quantity": 1, "replace_cart": True})
        assert add_r.status_code == 200, add_r.text
        prev_r = client.post("/api/orders/preview", headers=auth_headers(tok), json={})
        assert prev_r.status_code == 200, prev_r.text
        cid = prev_r.json()["confirmation_id"]
        if prev_r.json().get("requires_high_value_approval"):
            client.post(f"/api/orders/confirm-high-value/{cid}", headers=auth_headers(tok))
        place_r = client.post("/api/orders", headers=auth_headers(tok), json={"confirmation_id": cid})
        assert place_r.status_code == 201, place_r.text

    # Initially (nonveg, no allergens), all three dishes appear in recommendations
    rec_all = client.get("/api/recommendations", headers=auth_headers(tok))
    assert rec_all.status_code == 200
    fav_ids_initial = {f["dish_id"] for f in rec_all.json()["favorites"]}
    assert {nonveg_dish, peanut_dish, jain_safe_dish}.issubset(fav_ids_initial)

    # 2. Switch profile to veg + peanut allergy -> nonveg & peanut dishes MUST vanish immediately
    upd_veg = client.put(
        "/api/profile",
        headers=auth_headers(tok),
        json={"diet": "veg", "allergens": ["peanuts"]},
    )
    assert upd_veg.status_code == 200, upd_veg.text
    rec_veg = client.get("/api/recommendations", headers=auth_headers(tok)).json()
    fav_ids_veg = {f["dish_id"] for f in rec_veg["favorites"]}
    assert nonveg_dish not in fav_ids_veg
    assert peanut_dish not in fav_ids_veg
    assert jain_safe_dish in fav_ids_veg

    # 3. Switch profile to jain -> only Jain-safe dish remains
    upd_jain = client.put(
        "/api/profile",
        headers=auth_headers(tok),
        json={"diet": "jain", "allergens": ["peanuts"]},
    )
    assert upd_jain.status_code == 200, upd_jain.text
    rec_jain = client.get("/api/recommendations", headers=auth_headers(tok)).json()
    fav_ids_jain = {f["dish_id"] for f in rec_jain["favorites"]}
    assert nonveg_dish not in fav_ids_jain
    assert peanut_dish not in fav_ids_jain
    assert jain_safe_dish in fav_ids_jain
