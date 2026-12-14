# Secure Interactive Portfolio

A personal portfolio with real signup/login, built to run locally with Docker on Windows 11 for ₹0.

**Stack:** React + TypeScript (Vite) · FastAPI · PostgreSQL · Redis · Nginx · ModSecurity + OWASP CRS

```
Browser ─► edge (Nginx: rate/conn/size/time limits, headers)   ← only published port (127.0.0.1:80)
            └► waf  (ModSecurity + OWASP Core Rule Set)
                └► web (static React build, proxies /api)
                    └► backend (FastAPI, non-root, read-only fs)
                        ├► db    (PostgreSQL, volume)      ┐ internal network,
                        └► redis (rate-limit counters)     ┘ no host ports
```

## 1. Prerequisites (one time)
1. Windows 11 with **Docker Desktop** (WSL2 backend). Start it and wait for "Engine running".
2. PowerShell. If scripts are blocked, run once: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## 2. First start
Open PowerShell in this folder:
```powershell
.\scripts\setup.ps1                  # creates .env with random secrets
.\scripts\pin-images.ps1             # confirms every image can be pulled (esp. the WAF image)
docker compose config -q             # validates the configuration
docker compose up --build -d         # builds and starts everything (migrations run automatically)
docker compose ps                    # all services should become "healthy"
```
Open **http://localhost**. The portfolio loads without logging in. Use **Member area** to sign up and log in;
after login a welcome dialog shows your display name and the server-recorded login time in your local time zone.

Stop (data is kept): `docker compose down`   ·   **Never** add `-v` unless you want to delete all data.

## 2b. Run WITHOUT Docker (npm development mode)
Quick way to try or edit the project. Needs **Node.js 20+** and **Python 3.11+** only.
It uses SQLite instead of PostgreSQL and in-memory rate limiting instead of Redis (`REDIS_URL=memory://`).
There is **no Nginx and no WAF** in this mode, so use it for development on your own PC only.
```powershell
npm install          # installs the helper (concurrently)
npm run setup        # creates .venv, installs Python + frontend packages
npm run dev          # starts API (port 8000) and website (port 5173)
```
Open **http://localhost:5173**. Stop with `Ctrl+C`. Other commands: `npm test` (backend tests),
`npm run build` (production frontend build). Data is stored in `dev.db` and `dev-uploads\`
(delete them to reset). Rate-limit counters reset whenever the API restarts.

## 3. Edit your content
Everything on the public page lives in `frontend/src/content.ts` (name, about, skills, projects, research,
contact). Starter details are marked for you to verify; **placeholders must be replaced** and
`showDraftBanner` set to `false` before you go public. Then rebuild: `docker compose up --build -d web`.

## 4. Tests
```powershell
.\scripts\test.ps1
```
Runs: compose validation → 27 backend unit/security tests in Docker → integration tests through the real
edge → WAF → backend chain (signup, duplicate, login, cookies, CSRF, cross-user denial, internal ports
unreachable, WAF, rate limit) → shows published ports.

Covered by automated tests: Argon2id hashes in DB, duplicate rejection, generic login errors, cookie flags,
session rotation/revocation/replay, CSRF + Origin checks, login/signup/identifier rate limits, fail-closed
when Redis is down, protected routes, cross-user session/file access (IDOR), upload validation
(type, magic bytes, size, traversal, count).

## 5. WAF: detection first, then blocking
`WAF_MODE=DetectionOnly` (default) logs without blocking. Use the site, run `.\scripts\waf-test.ps1`, read
`docker compose logs waf`, tune false positives (see `waf/README.md`), then set `WAF_MODE=On` in `.env`,
`docker compose up -d waf`, and re-run `.\scripts\test.ps1` to confirm normal flows still work.

## 6. Backup and restore
```powershell
.\scripts\backup.ps1
.\scripts\restore.ps1 -Db backups\db-<stamp>.dump -Uploads backups\uploads-<stamp>.tgz
```
Docker volumes are **not** backups. Copy `backups\` to another drive or cloud you control.

## 7. Everyday commands
| Task | Command |
|---|---|
| Logs | `docker compose logs -f backend` (also `waf`, `edge`) |
| Restart one service | `docker compose restart backend` |
| Change rate limits | edit `nginx/nginx.conf`, then `docker compose restart edge` |
| App limits (login/signup) | env vars `RL_*` (see `backend/app/config.py`) |
| Update after code change | `docker compose up --build -d` |
| Run migrations by hand | `.\scripts\migrate.ps1` |

## 8. What is protected, and what is not
**Protected:** passwords (Argon2id), sessions (random IDs, only hashes stored, HttpOnly cookie), CSRF,
brute-force/signup abuse (Redis + Nginx limits), SQL injection (ORM only), XSS (React escaping + strict CSP),
clickjacking (CSP frame-ancestors), path traversal and unsafe uploads, cross-user data access, internal
services (no host ports, internal networks), common web attacks (WAF).

**Not protected / not included:**
- **DDoS.** Nginx limits and the WAF reduce abusive *requests*; they cannot stop bandwidth floods. A home PC
  can still be knocked offline by traffic volume, power or ISP problems. This is not "DDoS-proof".
- **Availability.** A PC-hosted site is online only while the PC, Docker, internet and router are up.
- **Password reset / email verification:** not included (needs an email provider). Not faked.
- **Antivirus scanning of uploads:** not included. Files are type-checked and served as downloads only.
- **HTTPS:** local mode is plain HTTP on localhost. See the next section before exposing anything.
- Windows/Docker Desktop host security, your router, and physical access are your responsibility.
- On Docker Desktop, all browser requests may appear to come from one internal IP, so rate limits are shared
  by everyone using the site through that PC.

## 9. Optional: public access (do this only after everything works locally)
The stack binds to `127.0.0.1` so **only your PC** can reach it. Do **not** open router ports by default.
Safer options, all with limits:
- **Cloudflare Tunnel (free)**: outbound-only connection, no router changes, TLS handled for you. A quick
  tunnel URL changes each run; a stable name needs a domain you pay for. It helps absorb some attack traffic
  but does not make a home connection invulnerable.
- **Tailscale Funnel / ngrok free tier**: similar, with their own URL and limits.
When you do enable HTTPS, set in `.env`: `COOKIE_SECURE=true` and `ALLOWED_ORIGINS=https://<your-hostname>`,
put the HSTS header in `nginx/snippets/hsts.conf`, keep `BIND_ADDR=127.0.0.1` (the tunnel runs on the same PC),
and set `showDraftBanner` to `false` only after verifying content. Ask me before changing network exposure.

## 10. Troubleshooting
| Symptom | Fix |
|---|---|
| `variable is not set` | run `.\scripts\setup.ps1` |
| Blank page | `docker compose logs web edge`; open browser DevTools Console and Network tab |
| `waf` image error | `.\scripts\pin-images.ps1`; set `WAF_IMAGE` to a tag that pulls |
| 429 while testing | wait a minute, or `docker compose restart redis` (resets counters) |
| Port 80 in use | set `HTTP_PORT=8080` in `.env`, and `ALLOWED_ORIGINS=http://localhost:8080` |
| Login 403 "origin not allowed" | `ALLOWED_ORIGINS` must match the URL in your address bar exactly |
