# Job Hunter: Deployment Guide

Everything about running Job Hunter in production: what runs where, how to
update each part, the deploy scripts, passwords, installers, backups and
troubleshooting. **No secrets are kept in this file**; see
[Credentials](#credentials) for where they live.

---

## 1. Overview

| URL | What | Source repo | How it's served |
|---|---|---|---|
| https://job-hunter.jesterclub.in | Public marketing site | `job-hunter-site` (private) | Static files from `~/job-hunter-site/dist`, served by Caddy |
| https://job-hunter-admin.jesterclub.in/admin | Admin panel | `job-hunter-admin` (private) | Built into `app/static/admin`, served by `app` |
| https://job-hunter-admin.jesterclub.in/api/v1 | API (desktop client + admin panel) | `job-hunter-server` (public, this repo) | `app` container |
| `/downloads/*` on either domain | Client installers | n/a | Files in `~/job-hunter-server/releases/`, served by `app` |

The desktop client (`job-hunter` repo, `client/` folder, branch `client`)
talks to `https://job-hunter-admin.jesterclub.in` by default
(`client/config/default_config.json`).

### The VM

| | |
|---|---|
| Host | `ubuntu@130.210.41.127` (Oracle Cloud, Ubuntu 22.04) |
| SSH | `ssh -i <path-to>/ssh-key-2026-10-29.key ubuntu@130.210.41.127` |
| Size | ~1GB RAM + 4GB swap, no GPU |
| Firewall | Ports 22, 80 and 443 open (both OCI layers; see [OCI firewalls](#oci-has-two-firewalls)) |

```
~/job-hunter-server/          git clone of this repo (public)
  .env                        secrets + domains (not in git)
  docker-compose.override.yml VM-only: keeps ollama switched off (not in git)
  app/static/admin/           admin panel build (uploaded by job-hunter-admin/deploy.py)
  releases/                   client installers (uploaded by hand, see section 5)
~/job-hunter-site/dist/       public site build (uploaded by job-hunter-site/deploy.py)
~/admin-credentials.txt       admin login (chmod 600)
```

### Containers (`docker compose ps` in `~/job-hunter-server`)

| Service | Role | Notes |
|---|---|---|
| `caddy` | HTTPS for both domains (Let's Encrypt, auto-renewed) | Only container with published ports (80/443) |
| `app` | FastAPI: API, admin panel, `/downloads` | 512MB memory cap |
| `db` | Postgres 16 | Internal network only, data in `pgdata` volume |
| `ollama` | Local AI model | **Off on this VM.** Too big for 1GB RAM; see [Ollama](#ollama) |

Docker volumes: `pgdata` (database), `resumes_data` (uploaded resumes),
`caddy_data` / `caddy_config` (certificates).

### Local machine layout (for the deploy scripts)

The scripts expect the repos side by side:

```
D:\my projects\Job-hunter\job-hunter-server\   this repo
D:\my projects\Job-hunter\job-hunter-admin\    admin panel
D:\my projects\Job-hunter\job-hunter-site\     public site
D:\my projects\Job-hunter\job-hunter\          desktop client
```

Building the site and admin panel needs Node.js. Running the `deploy.py`
scripts needs Python 3 and `ssh`/`scp` on PATH.

---

## 2. Updating each part

### Public site (`job-hunter-site`)

```powershell
cd "D:\my projects\Job-hunter\job-hunter-site"
python deploy.py --key "$HOME\Downloads\ssh-key-2026-10-29.key"
```

This builds `dist/` locally, uploads it and swaps it in at
`~/job-hunter-site/dist`. It's live immediately; Caddy needs no restart.

### Admin panel (`job-hunter-admin`)

```powershell
cd "D:\my projects\Job-hunter\job-hunter-admin"
python deploy.py --key "$HOME\Downloads\ssh-key-2026-10-29.key"
```

This builds into `..\job-hunter-server\app\static\admin`, uploads it to the
same path on the VM, then runs `docker compose up -d --build app` there to
bake the new files into the image. `db` and `caddy` are untouched.

### Server (`job-hunter-server`)

Commit and push to `main`, then:

```bash
ssh -i <key> ubuntu@130.210.41.127
cd ~/job-hunter-server
git pull --ff-only
docker compose up -d --build app      # rebuild + restart the API
docker compose run --rm migrate       # apply DB migrations (safe to run every time)
docker compose up -d caddy            # only if Caddyfile or SITE_DOMAIN/ADMIN_DOMAIN changed
```

The image is built from `app/`, which includes `app/static/admin`. That
folder is not in git; it holds whatever `job-hunter-admin/deploy.py` last
uploaded, so rebuilding `app` keeps the current admin panel.

### Desktop client (`job-hunter`)

See section 5 to build installers and publish them.

### Deploy script options

Both `deploy.py` scripts accept:

| Flag | Default | Meaning |
|---|---|---|
| `--key PATH` | `DEPLOY_KEY` env var | SSH private key |
| `--host USER@HOST` | `DEPLOY_HOST` env var, else `ubuntu@job-hunter.jesterclub.in` | Target VM |
| `--skip-build` | off | Upload the existing build without rebuilding |

---

## 3. Credentials

| What | Where |
|---|---|
| Admin panel login | `~/admin-credentials.txt` on the VM (email + password) |
| VM SSH key | `ssh-key-2026-10-29.key` (kept off GitHub) |
| `JWT_SECRET`, `POSTGRES_PASSWORD`, `BREVO_API_KEY` | `~/job-hunter-server/.env` on the VM (chmod 600) |
| GitHub | Your account; the VM has no GitHub credentials |

Never commit any of these. `.env` is in `.gitignore`.

### Change a user's password (including the admin)

**If you can log in**, change it from the client or admin panel. Any user can
also call `PUT /api/v1/me/password`.

**If you can't, or for scripting**, run this on the VM. It prompts twice and
echoes nothing:

```bash
cd ~/job-hunter-server
docker compose exec app python -m app.set_password --email <admin-email>
```

Non-interactive form. The password is read from stdin, so it stays out of
shell history and process lists:

```bash
read -rs PW && printf '%s\n' "$PW" | docker compose exec -T app python -m app.set_password --email <admin-email> --password-stdin; unset PW
```

Either way, all of that user's sessions are signed out. Afterwards, update
`~/admin-credentials.txt`.

**Reset another user's password** from the admin panel (Users, open a user,
Reset password). It shows a one-time temporary password.

### Create the first admin (fresh database only)

```bash
docker compose exec app python -m app.seed --email <email> --password '<password>'
```

`seed` refuses to modify an existing user; use `set_password` for that.

### Rotate other secrets

- **`JWT_SECRET`**: edit `.env`, then `docker compose up -d app`. Every user
  is signed out.
- **`POSTGRES_PASSWORD`**: change it in Postgres first
  (`docker compose exec db psql -U jobhunter -c "ALTER USER jobhunter PASSWORD '...'"`),
  then in `.env`, then `docker compose up -d app`.

---

## 4. Configuration (`.env` on the VM)

See `.env.example` for every variable. The deployment-specific ones:

| Variable | Value on this VM |
|---|---|
| `SITE_DOMAIN` | `job-hunter.jesterclub.in` |
| `ADMIN_DOMAIN` | `job-hunter-admin.jesterclub.in` (can be a comma-separated list) |
| `SITE_DIR` | unset, so the default `../job-hunter-site` |
| `ENVIRONMENT` | set to `production` by compose (refuses weak `JWT_SECRET`, hides `/docs`) |

After editing `.env`, recreate whatever reads it: `docker compose up -d app`
and/or `docker compose up -d caddy`.

### Domains / DNS

Two A records at the `jesterclub.in` DNS provider, both pointing at
`130.210.41.127`:

| Name | Used for |
|---|---|
| `job-hunter` | `SITE_DOMAIN` |
| `job-hunter-admin` | `ADMIN_DOMAIN` |

Caddy gets and renews the Let's Encrypt certificates on its own. To add or
move a domain: create the DNS record first, update `.env`, then
`docker compose up -d caddy`.

---

## 5. Client installers

The site's Download page links to fixed, version-less filenames under
`/downloads/`:

| Platform | File on the VM |
|---|---|
| Windows | `~/job-hunter-server/releases/JobHunterSetup.exe` |
| macOS | `~/job-hunter-server/releases/JobHunter.dmg` |
| Linux | `~/job-hunter-server/releases/JobHunter.AppImage` |

Publishing a release means overwriting the file. It goes live immediately
with no rebuild or restart.

**Build** (each OS builds its own installer; see `job-hunter/client/BUILD.md`):

```powershell
cd "D:\my projects\Job-hunter\job-hunter\client"
python build.py                 # Windows: needs Inno Setup 6
# -> packaging\windows\output\JobHunterSetup-<version>.exe
```

Or push a `v*` tag to run the GitHub Actions workflow, which builds all
three. To keep uncommitted work out of a release, build from a clean
checkout (e.g. `git worktree add --detach ..\jh-client-build client`).

**Publish**:

```bash
scp -i <key> JobHunterSetup-<version>.exe       ubuntu@130.210.41.127:~/job-hunter-server/releases/JobHunterSetup.exe
scp -i <key> JobHunter-<version>-mac.dmg        ubuntu@130.210.41.127:~/job-hunter-server/releases/JobHunter.dmg
scp -i <key> JobHunter-<version>-x86_64.AppImage ubuntu@130.210.41.127:~/job-hunter-server/releases/JobHunter.AppImage
```

**Forcing upgrades**: set *Minimum client version* in the admin panel
(Client Config). Older clients are then refused with `client_outdated`. The
client's version comes from `client/utils/version.py`.

---

## 6. Backups

```bash
# Database -> compressed dump in ~
cd ~/job-hunter-server
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > ~/jobhunter-$(date +%F).sql.gz

# Restore into an empty database
gunzip -c ~/jobhunter-YYYY-MM-DD.sql.gz | docker compose exec -T db sh -c 'psql -U "$POSTGRES_USER" "$POSTGRES_DB"'

# Uploaded resumes
docker run --rm -v job-hunter-server_resumes_data:/d -v ~:/out alpine tar czf /out/resumes-$(date +%F).tgz -C /d .
```

Copy dumps off the VM (`scp ubuntu@130.210.41.127:~/jobhunter-*.sql.gz .`),
and copy `.env` somewhere safe as well. Without `JWT_SECRET`, every session
is invalidated.

---

## 7. Health checks and troubleshooting

```bash
curl -s https://job-hunter-admin.jesterclub.in/health          # {"status":"ok"}
curl -sI https://job-hunter.jesterclub.in/ | head -1            # HTTP/2 200
docker compose ps                                              # app/db should be (healthy)
docker compose logs --tail=100 app
docker compose logs --tail=100 caddy
docker stats --no-stream                                       # memory use (1GB VM!)
docker image prune -f                                          # reclaim space from old image builds
```

| Symptom | Fix |
|---|---|
| Browser shows a certificate error on a new domain | Check the DNS A record exists (`nslookup <domain> 8.8.8.8`), then `docker compose restart caddy` |
| Certificate is from `acme-staging` | Caddy fell back to the staging CA after repeated failures. Fix the cause, then `docker compose restart caddy`, and confirm `"issuer":"acme-v02.api.letsencrypt.org-directory"` in `docker compose logs caddy` |
| Site shows old content | Re-run `job-hunter-site/deploy.py`, then hard-refresh. `index.html` references hashed asset names |
| `/admin` 404s | `app/static/admin` was empty when the image was built. Re-run `job-hunter-admin/deploy.py` |
| Download buttons 404 | The installer file is missing from `releases/` (section 5) |
| `app` keeps restarting | `docker compose logs app`. Usually a bad `.env` value (production refuses a weak `JWT_SECRET`) |
| Out of memory | Make sure `ollama` isn't running (`docker compose ps`) |

### OCI has two firewalls

1. **Inside the VM**: OCI images ship an iptables ruleset that rejects
   everything except SSH, ahead of `ufw`. Ports 80/443 were added with:
   ```bash
   sudo iptables -I INPUT 5 -p tcp --dport 80  -m state --state NEW,ESTABLISHED -j ACCEPT
   sudo iptables -I INPUT 6 -p tcp --dport 443 -m state --state NEW,ESTABLISHED -j ACCEPT
   sudo netfilter-persistent save
   ```
   They must appear above the `REJECT` line in `sudo iptables -L INPUT -n --line-numbers`.
2. **In the OCI console**: VCN, Security Lists, Ingress Rules. TCP 80 and
   443 from `0.0.0.0/0`, plus the same rules on any attached Network
   Security Group.

---

## 8. Rebuilding the VM from scratch

1. Install Docker Engine + the compose plugin and add `ubuntu` to the
   `docker` group. Open ports 80/443 (both firewall layers above).
2. `git clone https://github.com/Suyashtripathi151/job-hunter-server.git ~/job-hunter-server`
3. `cp .env.example .env` and fill in `JWT_SECRET`
   (`python3 -c "import secrets; print(secrets.token_urlsafe(48))"`),
   `POSTGRES_PASSWORD`, `SITE_DOMAIN`, `ADMIN_DOMAIN` and the `BREVO_*` keys.
   Then `chmod 600 .env`.
4. On a small VM, keep Ollama off by creating `docker-compose.override.yml`:
   ```yaml
   services:
     ollama:
       profiles: ["ollama"]
   ```
5. Point both DNS A records at the new IP.
6. From your machine: `job-hunter-admin/deploy.py --host ubuntu@<ip>` (this
   uploads the admin build and builds `app`), then
   `job-hunter-site/deploy.py --host ubuntu@<ip>`.
7. On the VM: `docker compose up -d --build`, then
   `docker compose run --rm migrate`, then the `app.seed` command from
   section 3 to create the admin.
8. Upload the installers (section 5) and restore a backup if you have one
   (section 6).

---

## Ollama

The `ollama` service (CPU-only local model, e.g. `llama3.1:8b`, ~5GB) is
defined in `docker-compose.yml` but **switched off on this VM**, which has
too little RAM. The AI provider is chosen in the admin panel (AI Provider),
so OpenAI or Claude work without it.

To use Ollama on a host with roughly 8GB or more of RAM:

```bash
docker compose --profile ollama up -d ollama   # or delete the override file
docker compose exec ollama ollama pull llama3.1:8b
```

Then select Ollama in the admin panel, with base URL `http://ollama:11434`.
Things to know:

- The provider saved in the admin panel (database) always wins over `.env`.
  Change it there, then use the panel's *Test* button
  (`POST /api/v1/admin/ai-config/test`).
- `ollama` is attached to the `web` network so `ollama pull` can reach the
  internet. The `internal` network has no outbound route by design. It is
  never published to the host.
- The first request after a cold start loads the model into RAM and can
  take over 45 seconds. `keep_alive: 30m` keeps it loaded afterwards.
