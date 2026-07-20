# Job Hunter backend.
#
# The admin panel is a SEPARATE repo (../job-hunter-admin) that builds its
# static assets into this project's app/static/admin. Build it BEFORE
# building this image so those files are present in the build context:
#
#   cd ..\job-hunter-admin && npm install && npm run build   # -> ../job-hunter-server/app/static/admin
#   cd ..\job-hunter-server && docker build -t jobhunter-server .
#   docker run -p 8000:8000 --env-file .env jobhunter-server
#
# app/static/admin is copied in via `COPY app/ app/`, so it just needs to
# exist locally. If absent, the API runs fine but /admin 404s.
#
# Production notes:
#   - Put TLS in front (reverse proxy / load balancer); the client
#     refuses plain http:// to remote hosts.
#   - Set DATABASE_URL to PostgreSQL and run `alembic upgrade head`
#     (AUTO_CREATE_TABLES=false).

# ---- builder: resolve deps into a venv, with pip cache reused across builds ----
FROM python:3.12-slim AS builder
WORKDIR /srv
RUN python -m venv /venv
ENV PATH="/venv/bin:$PATH"
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install -r requirements.txt "psycopg[binary]>=3.1"

# ---- runtime: slim image, non-root, only what's needed to run ----
FROM python:3.12-slim
WORKDIR /srv
ENV PATH="/venv/bin:$PATH" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

RUN groupadd --system app && useradd --system --gid app --home /srv app
COPY --from=builder /venv /venv
COPY app/ app/
COPY alembic/ alembic/
COPY alembic.ini .
RUN chown -R app:app /srv
# Named volumes mounted here at runtime are empty on first use, so Docker
# populates them from this path - including ownership. The app container
# runs cap_drop: ALL (see docker-compose.yml), so it can't chown a
# root-owned volume itself; this is what makes a fresh resumes_data
# volume come up owned by `app` instead.
RUN mkdir -p /data/resumes && chown app:app /data/resumes
USER app

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)" || exit 1

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips=*"]
