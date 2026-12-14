# Security

## Threat model (summary)
| Asset | Threat | Controls |
|---|---|---|
| Passwords | DB leak, logging | Argon2id; never logged; 422 errors never echo input; 12+ char policy |
| Sessions | theft, fixation, replay | 256-bit random ID; only SHA-256 stored; HttpOnly + SameSite=Lax (+Secure/`__Host-` in HTTPS); new ID each login, old revoked; idle (24h) + absolute (7d) expiry; logout revokes server-side |
| Accounts | brute force, stuffing, enumeration | Redis limits per IP and per identifier (temporary, not permanent lockout); generic login errors; constant-time dummy hash for unknown users; Nginx auth zone |
| State changes | CSRF | Origin/Referer allowlist + signed double-submit token on every POST |
| Data | SQLi, IDOR | SQLAlchemy parameterised queries; every query scoped to the session's user; others get 404 |
| Uploads | malware, traversal, DoS | allowlist PNG/JPEG/PDF, magic-byte + extension + declared-type match, 2 MB, 10 files/user, random server filenames, volume outside web root, download-only with `nosniff`, owner-only |
| Browser | XSS, clickjacking | React escaping, no inline script/style, strict CSP, frame-ancestors none |
| Network | internal exposure | one published port bound to 127.0.0.1; internal Docker networks; no DB/Redis ports |
| Requests | generic web attacks | ModSecurity + OWASP CRS (detection first, then blocking) |
| Availability | request floods | Nginx rate/conn/body/timeout limits, bounded DB pool, health checks, resource limits, Redis limits |
| Containers | privilege | non-root (app, web, edge), read-only root FS, `cap_drop: ALL`, `no-new-privileges`, log rotation |
| Secrets | leakage | `.env` untracked; app refuses to start with missing/short/placeholder `SECRET_KEY` |

## Known limitations (be honest with yourself)
1. **No DDoS protection.** Application-level limits cannot stop saturating your internet link, and a home PC
   has no upstream scrubbing. A tunnel/CDN can help but is not a guarantee.
2. **Rate limits can be shared** behind Docker Desktop's NAT (all users may look like one IP) and by users
   behind one real NAT. The per-identifier limit can temporarily slow a targeted account (by design: 15 min,
   never permanent).
3. **Duplicate signup reveals** that an email/username is taken (unavoidable without email verification).
4. **No email verification, MFA or password reset/change.** Add them if you later set up a mail provider.
5. **No antivirus scanning** of uploads; PDFs may contain active content, so they are download-only.
6. **WAF image unverified at build time.** The environment that generated this project could not pull Docker
   images. Run `scripts\pin-images.ps1`, and treat WAF behaviour as unproven until `scripts\waf-test.ps1`
   and `scripts\test.ps1` pass on your machine. Starts in detection-only mode.
7. Plain HTTP on localhost; do not send real secrets over an untrusted network without TLS.
8. Dependencies age: rebuild periodically (`docker compose build --pull`) and update pinned versions.

## Operations
- **Logs:** `docker compose logs backend` shows structured events (`login_failed`, `login_ok`, `rate_limited`,
  `signup_duplicate`). Passwords, session IDs and CSRF tokens are never logged; identifiers are hashed.
- **Suspected compromise:** `docker compose down`; rotate all values in `.env` (new `SECRET_KEY` invalidates
  CSRF tokens; to log everyone out run `docker compose exec db psql -U portfolio -c "update user_sessions set revoked_at=now()"`);
  restore a clean backup if data was altered; review logs; `docker compose up --build -d`.
- **Rotate DB password:** change it in Postgres (`ALTER USER`) and `.env` together, then restart.
- **Monthly:** `scripts\backup.ps1`, copy off-machine, `docker compose build --pull`, re-run `scripts\test.ps1`.
- Only test systems you own. Do not run load or scan tools against third parties.

## Reporting
This is a personal project; contact the owner using the details on the Contact section once published.
