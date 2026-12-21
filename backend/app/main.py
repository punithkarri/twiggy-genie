"""FastAPI application entrypoint hosting Commerce REST API, Genie Agent, and /mcp server."""

from __future__ import annotations

import logging
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.config import get_settings
from app.database import Base, engine
from app.guardrails.rate_limit import SecretRedactingFilter
from app.mcp.server import get_mcp_asgi_app, mcp

# Ensure secret redaction is applied on root logger
logging.getLogger().addFilter(SecretRedactingFilter())
logger = logging.getLogger("twiggy_genie")


def _ensure_tables_and_seed() -> None:
    """Create tables if missing (SQLite dev convenience; Alembic used for prod migrations)."""
    Base.metadata.create_all(bind=engine)
    # Seed automatically if restaurants table is empty (only in non-test environments)
    from sqlalchemy import func, select
    from app.database import SessionLocal
    from app.models import Restaurant

    db = SessionLocal()
    try:
        count = db.scalar(select(func.count(Restaurant.id))) or 0
        if count == 0 and get_settings().app_env != "test":
            scripts_dir = Path(__file__).resolve().parents[2] / "scripts"
            if str(scripts_dir) not in sys.path:
                sys.path.insert(0, str(scripts_dir))
            from seed_database import seed_database

            summary = seed_database()
            logger.info("Auto-seeded dataset: %s", summary)
    except Exception as exc:
        logger.warning("Auto-seed skipped: %s", exc)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _ensure_tables_and_seed()
    async with AsyncExitStack() as stack:
        await stack.enter_async_context(mcp.session_manager.run())
        yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Twiggy Genie API & MCP Server",
        version="1.0.0",
        description="Food ordering commerce API, Genie AI web agent, and remote Streamable HTTP MCP server at /mcp.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Mcp-Session-Id"],
    )

    # Prevent leaking raw stack traces in production
    @app.exception_handler(Exception)
    async def global_exception_handler(_request: Request, exc: Exception):
        logger.exception("Unhandled exception: %s", type(exc).__name__)
        if settings.is_production:
            return JSONResponse(
                status_code=500,
                content={"error": {"code": "INTERNAL_ERROR", "message": "An unexpected server error occurred."}},
            )
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "INTERNAL_ERROR", "message": f"{type(exc).__name__}: {exc}"}},
        )

    app.include_router(router)

    # Mount the official FastMCP Streamable HTTP app EXACTLY at /mcp (NOT /mcp/mcp!)
    mcp_asgi = get_mcp_asgi_app()
    app.mount("/mcp", mcp_asgi)

    # Rewrite exact "/mcp" path internally to "/mcp/" so Starlette never emits a 307 redirect.
    # Requests to "/mcp/mcp" are untouched and return 404.
    @app.middleware("http")
    async def normalize_mcp_exact_path(request: Request, call_next):
        if request.scope.get("path") == "/mcp":
            request.scope["path"] = "/mcp/"
        return await call_next(request)

    return app


app = create_app()
