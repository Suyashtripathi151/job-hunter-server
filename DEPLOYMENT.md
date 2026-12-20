# Deploying to the Ubuntu/OCI VM

Live at:

| URL | Serves | Repo |
|---|---|---|
| https://job-hunter.jesterclub.in | Public marketing site (static) | `job-hunter-site` |
| https://job-hunter-admin.jesterclub.in/admin | Admin panel | `job-hunter-admin` |
| https://job-hunter-admin.jesterclub.in/api/v1 | API used by the desktop client and admin panel | this repo |

Stack: `docker-compose.yml` runs `app` (this repo) + `db` (Postgres) +
`caddy` (reverse proxy / TLS for both hostnames). The admin panel is built
into `app/static/admin` and baked into the `app` image at build time. The
public site is plain static files that Caddy serves from
`~/job-hunter-site/dist`. Neither has its own container.

Server: `ubuntu@130.210.41.127` (OCI instance, ~1GB RAM + 4GB swap, no
GPU). An untracked `docker-compose.override.yml` on the VM disables the
`ollama` service, which needs ~6GB. See [Ollama](#ollama).

`130-210-41-127.sslip.io` is still listed in `ADMIN_DOMAIN` as an alias,
so clients configured with that address keep working.

The previous VM (`ubuntu@155.248.241.71`, `https://155-248-241-71.sslip.io`,
4 vCPU / 16GB, ran Ollama) is a separate deployment with its own database.
Client builds up to and including the one that defaulted to that address
still talk to it.

---

## Updating the public site

From a checkout of `job-hunter-site` on your machine:

```powershell
python deploy.py --key <path-to-ssh-key>
```

This builds locally, uploads the build, and swaps it into
`~/job-hunter-site/dist`. It's live immediately; Caddy needs no restart.

## Updating the admin panel UI

From a checkout of `job-hunter-admin` next to this repo:

```powershell
python deploy.py --key <path-to-ssh-key>
```

This builds into `../job-hunter-server/app/static/admin`, uploads it to the
same path on the VM, and runs `docker compose up -d --build app` there, which
rebuilds the image with the new files baked in. `caddy` and `db` are
untouched. Verify: `curl -s https://job-hunter-admin.jesterclub.in/admin | grep -o 'index-[A-Za-z0-9_-]*\.\(js\|css\)'`
and confirm the asset hash changed.

The VM has no Node and no access to the private site/admin repos. Both are
built on your machine and only the build output is uploaded.

## Updating the server (this repo)

```bash
ssh -i <key> ubuntu@130.210.41.127
cd ~/job-hunter-server
git pull --ff-only        # public repo, no auth needed
docker compose up -d --build app
docker compose up -d caddy        # only if Caddyfile / caddy env changed (recreates caddy)
docker compose run --rm migrate   # only if there are new alembic revisions
```

---

## Publishing a new client installer

The public site's Download page links directly to installer files served by
this server at `/downloads/<file>` (Caddy forwards `/downloads/*` from the
site's domain to `app`) (`app/main.py`'s `StaticFiles` mount,
backed by the `./releases` directory bind-mounted read-only into `app` -
see `docker-compose.yml`). Filenames are **fixed, no version number**, so
publishing a new release is just overwriting the file in place - no
frontend change, no rebuild, no restart.

Build/gather the three installers (PyInstaller can't cross-compile, so
Windows is normally built locally and macOS/Linux come from downloading
the artifacts of a `build-client.yml` run - see that workflow in the
`job-hunter` repo), then upload each with its exact expected filename:

```bash
scp JobHunterSetup-<version>.exe   ubuntu@130.210.41.127:~/job-hunter-server/releases/JobHunterSetup.exe
scp JobHunter-<version>-mac.dmg    ubuntu@130.210.41.127:~/job-hunter-server/releases/JobHunter.dmg
scp JobHunter-<version>-x86_64.AppImage ubuntu@130.210.41.127:~/job-hunter-server/releases/JobHunter.AppImage
```

That's it - Caddy/FastAPI reads the file straight off disk on the next
request, no `docker compose` command needed. Only the current release is
kept (no history); at ~50-150MB per platform this is a small fraction of
the 39GB free disk headroom noted below.

The first time this feature is deployed to a fresh VM, `./releases` won't
exist yet - `docker compose up -d --build app` auto-creates it as an empty
directory (Docker creates bind-mount sources that don't exist). The
`/downloads` mount comes up regardless (see `RELEASES_DIR.exists()` guard
in `app/main.py`); individual platform links just 404 until their file is
scp'd in.

---

## One-time VM setup (already done - reference only)

<details>
<summary>Steps used for the initial deploy, in case the VM is ever rebuilt</summary>

1. Install Docker Engine + Compose plugin (official Docker apt repo), add
   `ubuntu` to the `docker` group.
2. `ufw allow OpenSSH && ufw allow 80/tcp && ufw allow 443/tcp && ufw enable`
   - **not sufficient by itself on OCI**, see below.
3. Clone `job-hunter-server` (public, plain `git clone https://...`) into
   `~ubuntu/job-hunter-server`. No Node and no access to the private
   site/admin repos is needed on the VM.
4. `cp .env.example .env`, fill in `JWT_SECRET` (generate with
   `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`),
   `POSTGRES_PASSWORD`, `SITE_DOMAIN` and `ADMIN_DOMAIN` (see
   [Domains](#domains) below).
5. From your machine, run `python deploy.py` in `job-hunter-admin`, which
   uploads the admin build and builds `app`, and in `job-hunter-site`,
   which uploads the site to `~/job-hunter-site/dist`.
6. `docker compose up -d --build`, then `docker compose run --rm migrate`,
   then `docker compose exec app python -m app.seed --email ... --password ...`
   to create the first admin user.

</details>

### OCI has *two* firewalls, not one

`ufw` alone was not enough to reach the app from the internet. OCI images
ship with a **pre-existing raw iptables ruleset** (separate from `ufw`) whose
`INPUT` chain has policy `DROP` and only explicitly `ACCEPT`s port 22 -
that rule sits *before* `ufw`'s own chains, so `ufw`'s allow rules never even
get evaluated. Fix (already applied on this VM):

```bash
sudo iptables -I INPUT 5 -p tcp --dport 80  -m state --state NEW,ESTABLISHED -j ACCEPT
sudo iptables -I INPUT 6 -p tcp --dport 443 -m state --state NEW,ESTABLISHED -j ACCEPT
sudo netfilter-persistent save   # or: sudo iptables-save > /etc/iptables/rules.v4
```
Check with `sudo iptables -L INPUT -n --line-numbers` - the ACCEPT rules for
80/443 must appear **above** the `REJECT ... reject-with icmp-host-prohibited`
line.

On top of that, OCI has a **cloud-level firewall** (Security List / Network
Security Group) entirely outside the VM, only editable in the OCI Console:
**Networking -> Virtual Cloud Networks -> your VCN -> Security Lists ->
Default Security List -> Add Ingress Rules** - Source CIDR `0.0.0.0/0`
(exactly `/0`, not `/8` or `/24` - those get rejected by OCI as invalid
source blocks), TCP, port 80, and again for port 443. If the VM's VNIC has a
Network Security Group attached, add the same two rules there too.

Both layers have to be open before Let's Encrypt (or anything else) can
reach the box on 80/443.

### Domains

Two DNS **A records** at the `jesterclub.in` registrar, both pointing at
`130.210.41.127`:

| Hostname | `.env` variable |
|---|---|
| `job-hunter.jesterclub.in` | `SITE_DOMAIN` |
| `job-hunter-admin.jesterclub.in` | `ADMIN_DOMAIN` |

The VM's `.env` has
`ADMIN_DOMAIN=job-hunter-admin.jesterclub.in, 130-210-41-127.sslip.io`.
`ADMIN_DOMAIN` can be a comma-separated list, and the sslip.io name keeps
working for clients configured with it. `sslip.io` is free wildcard DNS
(`<ip-with-dashes>.sslip.io` resolves to that IP), which is how the server
got trusted TLS before a domain was bought. The desktop client refuses
plain `http://` to remote hosts.

Caddy fetches a Let's Encrypt cert for each hostname by itself. After
changing either variable, run `docker compose up -d caddy` to recreate it with
the new env. No app rebuild is needed.

**Gotcha hit during setup**: Caddy automatically falls back to the Let's
Encrypt **staging** CA after repeated certificate-issuance failures, to
avoid burning production rate limits. A staging cert is not trusted by real
clients (browsers or the desktop app), even though the TLS handshake
"succeeds". If a fix (e.g. opening the firewall) lands after Caddy has
already fallen back, `docker compose restart caddy` to force a clean retry
against the production CA - check `docker compose logs caddy` and confirm
`"issuer":"acme-v02.api.letsencrypt.org-directory"` (not `-staging-`) in the
`certificate obtained successfully` line.

### Repo auth on the VM

`job-hunter-server` is public - plain HTTPS clone/pull, no credentials.
`job-hunter-admin` and `job-hunter-site` are private and are **not** cloned
on the current VM. Their `deploy.py` scripts build on your machine and
upload only the build output over SSH, so the VM needs no GitHub
credentials or Node. The previous VM (155.248.241.71) used a read-only
deploy key for `job-hunter-admin` and built on the VM itself.

---

## Ollama

> **Not running on the current VM (130.210.41.127).** With ~1GB RAM it is
> too small, and `docker-compose.override.yml` there puts `ollama` behind a
> profile. The notes below describe the previous 16GB VM (155.248.241.71).

**Installed and running** as of 2026-07-20, as its own `ollama` service in
`docker-compose.yml` (official `ollama/ollama:latest` image, CPU-only - no
GPU on this host), on the same `internal` network as `app` so it's reachable
at `http://ollama:11434` and never published to the host/internet. Model in
use: `llama3.1:8b` (Q4_K_M, ~4.9GB), pulled into the `ollama_data` named
volume so it survives container recreation.

### Updating / re-pulling the model

```bash
ssh -i <key> ubuntu@155.248.241.71
cd ~/job-hunter-server
docker compose exec ollama ollama pull llama3.1:8b   # or a different model tag
docker compose exec ollama ollama list                # confirm what's present
```

### Gotchas hit wiring this up

- **`internal` network has no outbound routing** (by design, to isolate
  `db` from the internet). `ollama` needs internet access to reach
  `registry.ollama.ai` for `ollama pull`, so it's attached to both
  `internal` (to talk to `app`) and `web` (for outbound egress) in
  `docker-compose.yml`. It's still never published to the host, so this
  doesn't expose it externally - `web` just isn't marked `internal: true`
  the way the `db`-facing network is.
- **The admin-panel-configured provider (DB row) always wins over `.env`**
  (see `app/services/ai_config_service.py`'s resolution order, documented
  in its own docstring). If someone already saved AI settings from the
  admin panel before `.env`'s `OLLAMA_BASE_URL`/`OLLAMA_MODEL` were set
  correctly, that DB row keeps the old values indefinitely - editing
  `.env` alone silently does nothing. Fix it the same way the admin panel
  would: `PUT /api/v1/admin/ai-config` with the corrected
  `ollama_base_url`/`ollama_model`, or through the admin UI itself. Verify
  with `POST /api/v1/admin/ai-config/test`, which runs one real sample
  question through whichever provider is currently active - this is the
  fastest way to confirm the whole chain (network, model, JSON-answer
  parsing) actually works, rather than testing `ollama` in isolation.
- **First request after a cold start is slow.** Loading a ~5GB model into
  RAM on CPU took well over 45s in testing (under the 180s
  `OLLAMA_TIMEOUT_SECONDS` the app allows, but past what a short client
  timeout would tolerate). `OllamaProvider` sets `keep_alive: 30m` so the
  model stays resident after that first call - only the first request of
  a burst pays the load cost. If cold-start latency on a user's first
  request becomes a problem, look at calling `provider.warmup()` (already
  implemented, just currently unused) e.g. on app startup or a periodic
  ping.

### Feasibility / specs this was sized against

VM specs:

| | |
|---|---|
| CPU | 4 vCPU, AMD EPYC 7551 (Zen 1, KVM-virtualized), AVX2 supported (no AVX-512) |
| RAM | 16GB total, ~14GB free/available (the app+db+caddy compose stack is capped at ~1.6GB combined via `deploy.resources.limits`) |
| GPU | none - only a virtual/paravirtual display device, no CUDA/ROCm path |
| Disk | 45GB volume, 39GB free |

**Verdict: fine for small-to-mid models, CPU-only inference.**

- AVX2 means llama.cpp-based CPU inference (what Ollama uses under the hood)
  runs reasonably, not GPU-fast. Expect roughly single-digit tokens/sec on
  a 7-8B Q4 model with 4 cores - workable for background/batch use
  (e.g. tailoring a resume asynchronously), not snappy for a live chat UI.
- RAM comfortably fits 7-9B models at Q4 quantization (~4-5GB resident) with
  headroom to spare, and 13B at Q4 (~7-8GB) if nothing else heavy is
  running concurrently. Avoid 30B+ - quantized weights alone start
  exceeding disk headroom and RAM gets tight next to the existing stack.
- Disk: 39GB free comfortably holds several small/mid models
  (`ollama pull` for a Q4 7B model is typically 4-5GB).
- No swap configured (`Swap: 0B`) - if a model's memory footprint is
  misjudged, the process gets OOM-killed rather than swapping (slowly) to
  disk. Worth adding a few GB of swap as a safety net before running
  anything at the top of the RAM budget.

`llama3.1:8b` is what's deployed. Other comfortably CPU-viable Q4 options on
this box if a different model is wanted: `mistral:7b`, `phi3:mini`,
`gemma2:9b`. The compose service caps `ollama` at 3 CPUs / 6GB RAM,
reserving the 4th core and remaining RAM headroom for the existing
FastAPI/Postgres/Caddy stack (see `deploy.resources.limits` on the `ollama`
service in `docker-compose.yml`).
