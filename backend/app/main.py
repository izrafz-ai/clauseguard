"""FastAPI application entrypoint with strict security headers and seeded policy playbooks."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, pdf_api, review
from app.config import get_settings
from app.core.playbooks import seed_builtin_playbooks
from app.database import get_session_factory, init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    SessionLocal = get_session_factory()
    with SessionLocal() as db:
        seed_builtin_playbooks(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="ClauseGuard API",
        version="0.1.0",
        description="Confidential-first AI contract reviewer, policy engine, and 100% local PDF toolkit.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
        expose_headers=[
            "Content-Disposition",
            "X-ClauseGuard-SHA256",
            "X-ClauseGuard-Redactions",
            "X-ClauseGuard-Meta-Removed",
            "X-ClauseGuard-Actions-Removed",
            "X-ClauseGuard-Encrypted",
        ],
    )

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    app.include_router(admin.router)
    app.include_router(review.router)
    app.include_router(pdf_api.router)
    return app


app = create_app()
