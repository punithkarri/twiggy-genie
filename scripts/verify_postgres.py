"""Verify migrations, idempotent seeding, and 5-thread concurrent place_order against PostgreSQL.

Usage:
  backend\\.venv\\Scripts\\python.exe scripts\\verify_postgres.py

Reads DATABASE_URL from .env or process environment (must be postgresql+psycopg://...).
NEVER prints DATABASE_URL or credentials.
"""

from __future__ import annotations

import os
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT / "backend"
SCRIPTS_DIR = ROOT / "scripts"
load_dotenv(ROOT / ".env", override=True)

for p in (str(BACKEND_DIR), str(SCRIPTS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from sqlalchemy import func, select  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database import SessionLocal, engine  # noqa: E402
from app.guardrails.errors import DomainError  # noqa: E402
from app.models import Dish, Order, Restaurant  # noqa: E402
from app.services import auth_service, cart_service, order_service  # noqa: E402
from seed_database import seed_database  # noqa: E402


def main() -> int:
    url = os.getenv("DATABASE_URL", "")
    if not url.startswith("postgresql"):
        print("ERROR: DATABASE_URL is not a PostgreSQL URL. Configure Neon DATABASE_URL in .env first.")
        return 1

    print("Dialect:", engine.dialect.name)
    s1 = seed_database(create_demo_user=True)
    print("Seed run 1:", s1)
    s2 = seed_database(create_demo_user=True)
    print("Seed run 2 (idempotent):", s2)
    assert s2["restaurants_total"] == 120 and s2["dishes_total"] == 3000

    db = SessionLocal()
    try:
        user, profile, _tok = auth_service.create_eval_user_and_token(
            db, diet="veg", allergens=["peanuts"], city="Bengaluru", budget=Decimal("500")
        )
        user_id = user.id
        cart_service.add_to_cart(db, user, profile, dish_id="D0001", quantity=1)
        prev = order_service.preview_order(db, user, profile)
        cid = prev["confirmation_id"]
    finally:
        db.close()

    def _try_place(_i: int) -> str:
        s = SessionLocal()
        try:
            u = s.get(auth_service.User, user_id)
            p = auth_service.get_profile(s, u)
            order_service.place_order(s, u, p, confirmation_id=cid)
            return "PLACED"
        except DomainError as exc:
            return exc.code
        finally:
            s.close()

    with ThreadPoolExecutor(max_workers=5) as pool:
        outcomes = list(pool.map(_try_place, range(5)))

    db = SessionLocal()
    try:
        order_count = db.scalar(select(func.count(Order.id)).where(Order.user_id == user_id))
    finally:
        db.close()

    print("5-thread concurrent place_order outcomes:", outcomes)
    print("Total orders created in PostgreSQL:", order_count)
    assert outcomes.count("PLACED") == 1 and order_count == 1
    print("PASS: PostgreSQL concurrency & idempotency verified!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
