"""FastAPI application factory.

Serves:
  - the JSON API under /api/v1 (desktop clients + admin panel)
  - the built admin panel SPA (job-hunter-admin repo) at the site root
    (static files with an index.html fallback for client-side routes,
    e.g. /admin/users). The public marketing site is a separate repo
    (job-hunter-site) that Caddy serves on its own domain.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.api.v1.router import api_router
from app.core.config import settings, validate_for_production
from app.core.rate_limit import limiter

STATIC_ADMIN_DIR = Path(__file__).resolve().parent / "static" / "admin"
RELEASES_DIR = Path(settings.releases_dir).resolve()


def _rate_limit_handler(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=429, content={"detail": {"error": "rate_limited"}})


@asynccontextmanager
async def _lifespan(app: FastAPI):
    if settings.auto_create_tables:
        from app.db.base import Base
        from app.db.session import engine
        import app.db.models  # noqa: F401  (registers models on Base.metadata)

        Base.metadata.create_all(engine)
    yield


def create_app() -> FastAPI:
    validate_for_production(settings)
    # Interactive docs are a free map of every endpoint - dev only.
    docs = {} if not settings.is_production else {"docs_url": None, "redoc_url": None, "openapi_url": None}
    app = FastAPI(title="Job Hunter Server", version="1.0.0", lifespan=_lifespan, **docs)

    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)
    if settings.rate_limit_enabled:
        app.add_middleware(SlowAPIMiddleware)

    app.include_router(api_router, prefix="/api/v1")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    if RELEASES_DIR.exists():
        # Client installers (Windows/macOS/Linux), served under stable,
        # version-less filenames so publishing a new release never
        # requires a frontend change - see DEPLOYMENT.md. Registered
        # before the SPA catch-all below so it isn't shadowed by it.
        app.mount("/downloads", StaticFiles(directory=RELEASES_DIR), name="downloads")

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
