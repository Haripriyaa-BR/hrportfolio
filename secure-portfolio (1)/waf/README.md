# WAF (ModSecurity + OWASP Core Rule Set)

The `waf` service is the OWASP-maintained `owasp/modsecurity-crs` Nginx image. It sits between the
`edge` proxy and the `web` container, so every request to the portfolio and the API passes through it.

## Modes
Set `WAF_MODE` in `.env`, then `docker compose up -d waf`:

| WAF_MODE        | Behaviour                                                |
|-----------------|----------------------------------------------------------|
| `DetectionOnly` | Logs rule matches, **never blocks** (default, safe start)|
| `On`            | Blocks requests that exceed the anomaly threshold (403)  |

Recommended sequence: run in `DetectionOnly`, use the site normally (browse, sign up, log in, upload),
read the logs, add exclusions for real false positives, then switch to `On` and run `scripts\test.ps1`.

## Inspecting events
```powershell
docker compose logs waf --tail 100
.\scripts\waf-test.ps1        # sends a harmless test payload and shows the matching log lines
```
Look for `ModSecurity: Warning` / `Access denied` lines, the rule `id` (for example 941100 = XSS,
942100 = SQL injection) and the `[data "..."]` field that matched.

## Tuning false positives
1. Reproduce the blocked action; find the rule id in the log.
2. Edit `waf/rules/before-crs-exclusions.conf` and add an exclusion limited to that URI and that field.
3. `docker compose restart waf`, repeat the action, then re-run `scripts\test.ps1`.

## Paranoia level
`WAF_PARANOIA` (default 1) controls how strict the CRS is. Higher levels catch more but produce more
false positives. Raise one level at a time, in `DetectionOnly`, and review the logs first.

## Honest limits
A WAF filters HTTP requests that reach your machine. It does **not** stop volumetric or network-level
DDoS attacks, which must be absorbed upstream of your connection. See `SECURITY.md`.

## Verification status
The image name, environment variable names and the rules mount path follow the OWASP CRS container
documentation but could not be pulled in the environment where this project was generated.
Run `scripts\pin-images.ps1` on your PC to confirm the image pulls and to pin it by digest.
