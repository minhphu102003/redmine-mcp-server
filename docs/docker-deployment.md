# Docker & VPS Deployment

Run the server locally with Docker, publish your own image, or deploy it hardened
on a VPS behind Caddy (HTTPS). For the 5-minute version, see the
[README](../README.md#quick-start--5-minutes).

- Public image: `tobitobi123/redmine-mcp` — tags on
  [Docker Hub](https://hub.docker.com/repository/docker/tobitobi123/redmine-mcp/tags)
- The image contains the server **and** the `skills/` folder (`/app/skills`), so
  [skills over MCP](./mcp-skills.md) works without extra mounts.
- Transport: one stateless Streamable HTTP endpoint on `/mcp` (protocol
  2026-07-28). There is no SSE and no stdio mode, so no extra ports or proxy
  rules are needed.

## 1. Run locally

**Prerequisites:** Docker Desktop (or Engine) running.

```bash
cp .env.example .env.docker
```

Edit `.env.docker` — minimum for local use:

```bash
REDMINE_URL=https://redmine.yourcompany.com
REDMINE_API_KEY=your_api_key
```

### Option A — compose (builds from source)

```bash
docker compose up --build -d
curl http://localhost:8000/health
```

### Option B — published image (no build)

```bash
docker pull tobitobi123/redmine-mcp:latest
docker run -d --name redmine-mcp-server -p 8000:8000 \
  --env-file .env.docker \
  -v "$PWD/data:/app/data" -v "$PWD/logs:/app/logs" \
  tobitobi123/redmine-mcp:latest
curl http://localhost:8000/health
```

`docker-compose.yml` publishes `127.0.0.1:8000` by default; the container itself
listens on `0.0.0.0:8000`.

Useful day-to-day commands:

```bash
docker compose logs -f redmine-mcp-server   # follow logs
docker compose ps                           # container + health status
docker compose up --build -d                # rebuild after git pull
docker compose down                         # stop (data in ./data and ./logs is kept)
```

Notes:
- `./data` (memory store) and `./logs` are bind-mounted, so they survive restarts.
- `./credentials` is mounted read-only for Google Sheets service-account keys.
- The image runs as the non-root `appuser` (uid 1000) and needs write access to
  `/app/data` and `/app/logs` when you mount host folders.
- Health check hits `/health`; auth mode and version are reported there.
- Never publish port `8000` directly on a VPS — use the Caddy stack below.

## 2. Build and publish your own image

The Dockerfile is a two-stage build: `uv` installs the project into `/opt/venv`,
then the runtime stage copies only the venv, `src/`, `skills/` and `README.md`.

```bash
# 1. Version comes from pyproject.toml — keep the tag in sync
VERSION=$(grep -m1 '^version' pyproject.toml | cut -d'"' -f2)
echo "$VERSION"
```

PowerShell equivalent:

```powershell
$VERSION = (Select-String -Path pyproject.toml -Pattern '^version = "(.+)"').Matches[0].Groups[1].Value
$VERSION
```

```bash
# 2. Build (linux/amd64 unless you need multi-arch)
docker build -t tobitobi123/redmine-mcp:"$VERSION" -t tobitobi123/redmine-mcp:latest .

# 3. Smoke-test the image before pushing
docker run --rm -d --name redmine-mcp-smoke -p 18000:8000 \
  -e REDMINE_URL=https://redmine.example.com \
  -e REDMINE_API_KEY=dummy \
  tobitobi123/redmine-mcp:"$VERSION"
sleep 8
curl -fsS http://localhost:18000/health
docker logs redmine-mcp-smoke | tail -20
docker rm -f redmine-mcp-smoke

# 4. Push
docker login
docker push tobitobi123/redmine-mcp:"$VERSION"
docker push tobitobi123/redmine-mcp:latest
```

Multi-arch (Apple Silicon + servers):

```bash
docker buildx create --use --name redmine-mcp-builder || docker buildx use redmine-mcp-builder
docker buildx build --platform linux/amd64,linux/arm64 \
  -t tobitobi123/redmine-mcp:"$VERSION" -t tobitobi123/redmine-mcp:latest --push .
```

Tagging convention used by this repo: `latest` (current branch), the semantic
version from `pyproject.toml` (`2.0.0`, `2.1.0`, ...), and optionally a date tag
(`2026.12.11`) for rollbacks. Keep the [CHANGELOG](../CHANGELOG.md) entry for a
version before pushing it.

## 3. Deploy on a VPS (hardened, HTTPS via Caddy)

**Prerequisites:**
- A VPS with Docker + Docker Compose plugin.
- A domain (e.g. `mcp.example.com`) whose DNS `A` record points to the VPS (Caddy gets Let's Encrypt certificates automatically).
- Firewall allowing only `22` (SSH), `80`, `443`. Never expose app port `8000` or the Docker API publicly. SSH keys only, no password login.

### Step 1 — Configure environment

```bash
cp .env.docker.vps.example .env.docker
```

Edit `.env.docker` for public use:

```bash
REDMINE_AUTH_MODE=dynamic          # or oauth — never legacy on public hosts
REDMINE_MCP_READ_ONLY=true         # recommended for boss/manager machines
PUBLIC_BASE_URL=https://mcp.example.com
PUBLIC_HOST=mcp.example.com
REDMINE_PUBLIC_URL=https://redmine.example.com   # public links in issue URLs
```

`REDMINE_PUBLIC_URL` (or a per-request `X-Redmine-Public-URL` header in `dynamic`
mode) is what makes the issue links the agent returns usable by people outside
the VPS network. Without it the API host (e.g. `http://redmine:3000`) leaks into
the links.

### Step 2 — Point Caddy at your domain

Edit `deploy/caddy/Caddyfile`: replace `mcp.example.com` with your domain. It already proxies only `/mcp`, `/health`, `/files/*`, blocks probe paths (`/.env`, `/.git`, `/wp-*`, ...), and writes JSON access logs.

### Step 3 — Launch

```bash
docker compose -f docker-compose.vps.yml up --build -d
```

To run the published image instead of building on the server, set
`image: tobitobi123/redmine-mcp:latest` in `docker-compose.vps.yml` and drop the
`build:` block (or point it at a pinned version tag).

The VPS stack differs from local: the app is **not** port-published (only Caddy binds 80/443), runs read-only with dropped capabilities, memory/CPU/pid limits, and an internal-only backend network.

### Step 4 — Verify

```bash
curl -I https://mcp.example.com/health        # 200 over HTTPS
docker ps --format "table {{.Names}}\t{{.Ports}}"   # :8000 must NOT appear
docker compose -f docker-compose.vps.yml ps   # both containers healthy
```

Then point your agent at `https://mcp.example.com/mcp/` (see [integrations](./integrations.md)).

Optional: verify that skills and tools are served:

```bash
python scripts/verify_skills.py --url https://mcp.example.com/mcp/ \
  --redmine-url https://redmine.example.com --api-key "$REDMINE_API_KEY"
```

### Updating

```bash
git pull
docker compose -f docker-compose.vps.yml up --build -d
# or, with a published image:
docker compose -f docker-compose.vps.yml pull && docker compose -f docker-compose.vps.yml up -d
```

Skills are baked into the image, so a rebuild also updates what agents read over
MCP — no client-side reinstall needed for SEP-2640 clients.

### Troubleshooting

| Symptom | Check |
|---|---|
| `curl /health` fails locally | `docker compose logs redmine-mcp-server`; is `.env.docker` set? |
| Container unhealthy, `/health` 200 but tools fail | `.env.docker` auth mode vs. headers the client sends |
| HTTPS never issues on VPS | DNS `A` record → VPS? ports 80/443 reachable? `docker logs redmine-mcp-caddy` |
| 401 `missing_configuration` | `dynamic` mode requires `X-Redmine-URL` + `X-Redmine-API-Key` headers per request |
| 307 on `POST /mcp` | The mount answers on `/mcp/`; point clients at `/mcp/` (or follow redirects) |
| Only 22 tools visible | Expected default; send `X-MCP-Tools: wiki,personnel,sheets,memory` for all 42 |
| Skills not listed in the client | Client must implement SEP-2640; opencode needs `"experimental": { "mcp_skills": true }` — see [Skills over MCP](./mcp-skills.md) |
| 403 on Redmine calls | `REDMINE_ALLOWED_HOSTS` allowlist, or Redmine blocking the VPS IP |
| High CPU / strange containers | See incident response in the security skill (`.agents/private/skills/security.md`): isolate, inspect, rotate keys, rebuild clean |

Security baseline (SSH hardening, fail2ban, no public Docker API) lives in the security skill — apply it before opening the VPS to the internet.
