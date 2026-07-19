"""FastAPI application factory.

Serves:
  - the JSON API under /api/v1 (desktop clients + admin panel)
  - the built React SPA (public marketing site + admin panel) at the
    site root (static files with an index.html fallback for
    client-side routes, e.g. /dashboard, /users)
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.rate_limit import limiter

STATIC_ADMIN_DIR = Path(__file__).resolve().parent / "static" / "admin"


def _rate_limit_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": {"error": "rate_limited"}})


@asynccontextmanager
async def _lifespan(app: FastAPI):
    if settings.auto_create_tables:
        from app.db.base import Base
        from app.db.session import engine
        import app.db.models 

        Base.metadata.create_all(engine)
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Job Hunter Server", version="1.0.0", lifespan=_lifespan)

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)
    if settings.rate_limit_enabled:
        app.add_middleware(SlowAPIMiddleware)

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    if STATIC_ADMIN_DIR.exists():

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            # Serve real files (JS/CSS/assets); anything else falls back
            # to index.html so React Router handles the route. Registered
            # last so it never shadows /api/v1 or /health above.
            candidate = (STATIC_ADMIN_DIR / path.lstrip("/")).resolve()
            if candidate.is_file() and candidate.is_relative_to(STATIC_ADMIN_DIR):
                return FileResponse(candidate)
            return FileResponse(STATIC_ADMIN_DIR / "index.html")

    return app


app = create_app()


if __name__ == "__main__":
    # Convenience entry point: `python -m app.main` reads host/port from
    # settings (HOST/PORT in .env). `python -m uvicorn app.main:app
    # --host ... --port ...` still works and its flags win over this.
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port)
