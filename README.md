# Job Hunter Server

FastAPI backend + React admin panel for the Job Hunter desktop client.
Owns everything a SaaS needs to own centrally: **users, authentication,
subscriptions/licensing, usage quotas, AI proxying (provider API keys
never leave this server), the per-user answer memory, and audit logs.**

## Quick start (dev)

`build.py` wraps the venv-create + pip-install steps below (add
`--with-admin` to also build the admin panel, `--dev` for test deps,
`--docker` to build the image, `--migrate` to run migrations):

```powershell
cd server
python build.py --dev
```

Manual equivalent:

```powershell
cd server
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt pytest httpx tzdata

copy .env.example .env      # then edit: JWT_SECRET at minimum

# Create the first admin (also creates the default plan + tables):
python -m app.seed --email admin@example.com --password <password>

# Optionally create a normal user:
python -m app.seed --email user@example.com --password <password> --role user

# Run (reads HOST/PORT from .env, default 127.0.0.1:8000):
python -m app.main
# ...or with explicit flags / auto-reload, which override .env:
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API docs: http://127.0.0.1:8000/docs (disabled when `ENVIRONMENT=production`)
- Admin panel: http://127.0.0.1:8000/admin (build it first, see below; sign in at `/admin/login`)
- Health check: http://127.0.0.1:8000/health

## Related repos

| Repo | Production URL |
|---|---|
| `job-hunter-site`: public marketing site (static) | https://job-hunter.jesterclub.in |
| `job-hunter-admin`: admin panel | https://job-hunter-admin.jesterclub.in/admin |
| `job-hunter-server` (this): API, installers, compose/Caddy stack | https://job-hunter-admin.jesterclub.in/api/v1 |

## Admin panel

The admin panel is a **separate repo** (`../job-hunter-admin`). It is
served by this backend (same-origin, no CORS) at `/admin`, and `/`
redirects there. Its build writes into this project's `app/static/admin`,
and this server serves those files. It is not a separate running process.

```powershell
cd ..\job-hunter-admin
npm install
npm run build      # -> ..\job-hunter-server\app\static\admin
```

If those static files are absent the API still works; only `/admin` 404s.
See `../job-hunter-admin/README.md` for details and the `ADMIN_BUILD_OUT`
override.

## Public site

The public site (`job-hunter-site`) is not served by this app. In
production, Caddy serves its static build on `SITE_DOMAIN` and forwards
only `/api/v1/inquiries` and `/downloads/*` to this app (see `Caddyfile`).
For local development, run its Vite dev server, which proxies those paths
here.

## Configuration (.env)

| Variable | Meaning |
|---|---|
| `HOST` / `PORT` | IP/port this server listens on - only used by `python -m app.main` (default `127.0.0.1:8000`); `uvicorn ... --host --port` flags and the Dockerfile's CMD override these instead |
| `DATABASE_URL` | `sqlite:///./jobhunter.db` (dev) or `postgresql+psycopg://...` (prod) |
| `ENVIRONMENT` | `development` (default) or `production` - production refuses to start with a placeholder/short `JWT_SECRET` and disables `/docs`; `docker-compose.yml` sets it |
| `JWT_SECRET` | HS256 signing key - 32+ random chars (enforced in production) |
| `ACCESS_TOKEN_TTL_MINUTES` / `REFRESH_TOKEN_TTL_DAYS` | token lifetimes (30 / 30 default) |
| `QUOTA_TZ` | timezone daily quotas reset in (default `Asia/Kolkata`) |
| `AI_PROVIDER` | `none` \| `openai` \| `claude` \| `ollama` |
| `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `OLLAMA_BASE_URL` | provider credentials/endpoints |
| `AUTO_CREATE_TABLES` | `true` for dev; `false` in prod (use alembic) |
| `RATE_LIMIT_ENABLED` | in-memory per-IP rate limiting |

## Architecture

```
app/
  core/       settings, JWT/argon2 security, deps, rate limiting
  db/         SQLAlchemy models (users, plans, subscriptions,
              device_sessions, usage_counters, user_answers,
              ai_request_logs, application_logs, runs, auth/audit logs,
              client_config)
  services/   auth (refresh rotation + reuse revocation), license
              (plan + per-user overrides), quota (atomic counters),
              answers (per-user memory), ai (cache -> provider -> meter)
  ai/         prompt builder + providers - moved verbatim from the
              desktop client when AI went server-side
  api/v1/     user-facing + admin routers
```

Key invariants:

- **Quotas are enforced here, atomically.** `POST /applications` does a
  conditional `UPDATE ... SET n = n + 1 WHERE n < limit RETURNING n` -
  correct under concurrency on both SQLite and PostgreSQL. A modified
  client cannot exceed its caps.
- **AI cache hits are free.** `POST /ai/answer` checks the per-user
  answer memory before metering or calling a provider.
- **`normalize()` is a wire contract.** The question-key normalization
  in `app/services/answer_service.py` must stay byte-identical to the
  client's `automation/question_handler.py` copy (parity tests exist in
  both suites).
- **Refresh tokens rotate.** Presenting an already-rotated token
  revokes the whole session chain (theft detection).

## Tests

```powershell
python -m pytest tests/
```

Covers auth/rotation/reuse-detection, license overrides and expiry,
quota enforcement (including a concurrency test at the cap boundary),
the AI pipeline with a fake provider, answer sync, and admin CRUD +
audit logging.

## Migrations

```powershell
alembic upgrade head                              # apply
alembic revision --autogenerate -m "change"       # after model edits
```

## Production checklist

- PostgreSQL via `DATABASE_URL`, `AUTO_CREATE_TABLES=false`, `alembic upgrade head`.
- `ENVIRONMENT=production` and a long random `JWT_SECRET` (the server won't boot otherwise); real provider API keys; `AI_PROVIDER` set.
- Back up the `pgdata` and `resumes_data` volumes (e.g. nightly `pg_dump` + a copy of the resumes volume) - neither is backed up by this stack.
- TLS terminated in front of uvicorn (the desktop client refuses plain
  http:// to remote hosts).
- `python -m app.seed` for the first admin, `python -m app.set_password --email <email>` to change any user's password; everything else via the admin panel (`/admin`, once signed in). Production steps: `DEPLOYMENT.md`.
