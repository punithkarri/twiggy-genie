"""Idempotent fast-batch seed script for Twiggy Genie (120 restaurants, 3,000 dishes, demo user).

Loads existing primary keys in 2 queries so remote PostgreSQL (Neon) seeding finishes in seconds
instead of 6,000 sequential WAN round-trips.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import func, select  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database import Base, SessionLocal, engine  # noqa: E402
from app.models import Dish, Restaurant, User  # noqa: E402
from app.services.auth_service import register_user  # noqa: E402

DEMO_EMAIL = "demo@twiggygenie.app"
DEMO_PASSWORD = "DemoUser@2026!"


def seed_database(*, create_demo_user: bool = True) -> dict[str, int]:
    settings = get_settings()
    data_dir = settings.dataset_dir
    rest_path = data_dir / "restaurants.json"
    dish_path = data_dir / "dishes.json"

    if not rest_path.exists() or not dish_path.exists():
        raise FileNotFoundError(f"Official dataset files not found in {data_dir}")

    # Ensure schema exists for fresh local SQLite DB (Alembic is used for prod migrations)
    Base.metadata.create_all(bind=engine)

    restaurants_raw = json.loads(rest_path.read_text(encoding="utf-8"))
    dishes_raw = json.loads(dish_path.read_text(encoding="utf-8"))

    db = SessionLocal()
    try:
        existing_rests = {
            r.id: r for r in db.scalars(select(Restaurant)).all()
        }
        r_inserted = 0
        new_rests: list[Restaurant] = []
        for row in restaurants_raw:
            existing = existing_rests.get(row["id"])
            if existing is None:
                new_rests.append(
                    Restaurant(
                        id=row["id"],
                        name=row["name"],
                        city=row["city"],
                        cuisine=row["cuisine"],
                        description=row.get("description", ""),
                        lat=float(row["lat"]),
                        lng=float(row["lng"]),
                        rating=float(row["rating"]),
                        open_hours=row["open_hours"],
                        is_open=bool(row["is_open"]),
                        price_band=int(row["price_band"]),
                    )
                )
                r_inserted += 1
            else:
                existing.name = row["name"]
                existing.city = row["city"]
                existing.cuisine = row["cuisine"]
                existing.description = row.get("description", "")
                existing.lat = float(row["lat"])
                existing.lng = float(row["lng"])
                existing.rating = float(row["rating"])
                existing.open_hours = row["open_hours"]
                existing.is_open = bool(row["is_open"])
                existing.price_band = int(row["price_band"])
        if new_rests:
            db.add_all(new_rests)
        db.flush()

        existing_dish_ids = set(db.scalars(select(Dish.id)).all())
        d_inserted = 0
        new_dishes: list[Dish] = []
        for row in dishes_raw:
            if row["id"] not in existing_dish_ids:
                new_dishes.append(
                    Dish(
                        id=row["id"],
                        restaurant_id=row["restaurant_id"],
                        name=row["name"],
                        veg_type=row["veg_type"],
                        jain_friendly=bool(row["jain_friendly"]),
                        spice_level=int(row["spice_level"]),
                        allergens=list(row.get("allergens") or []),
                        price=Decimal(str(row["price"])).quantize(Decimal("0.01")),
                        prep_minutes=int(row["prep_minutes"]),
                        rating=float(row["rating"]),
                        is_available=True,
                    )
                )
                d_inserted += 1
        if new_dishes:
            db.add_all(new_dishes)
        db.commit()

        if create_demo_user:
            demo_exists = db.scalar(select(User).where(User.email == DEMO_EMAIL))
            if not demo_exists:
                register_user(
                    db,
                    email=DEMO_EMAIL,
                    password=DEMO_PASSWORD,
                    full_name="Ananya Sharma (Demo)",
                    address="Indiranagar 100 Feet Road, Bengaluru",
                    city="Bengaluru",
                    diet="veg",
                    allergens=["peanut"],
                    default_budget=Decimal("500.00"),
                )

        total_r = db.scalar(select(func.count(Restaurant.id))) or 0
        total_d = db.scalar(select(func.count(Dish.id))) or 0
        return {
            "restaurants_inserted": r_inserted,
            "restaurants_total": int(total_r),
            "dishes_inserted": d_inserted,
            "dishes_total": int(total_d),
        }
    finally:
        db.close()


if __name__ == "__main__":
    summary = seed_database()
    print(json.dumps(summary, indent=2))
