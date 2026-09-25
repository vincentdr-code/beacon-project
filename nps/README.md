# Beacon NPS

An embeddable Net Promoter Score widget with a collector API and a private analytics dashboard. It is built in Python (FastAPI) and works on any website. Its first host is **Beacon** (`../beacon`).

- **Widget:** one `<script>` tag injects an isolated iframe. It asks for a 0–10 score and an optional comment.
- **Collector:** `POST /api/responses` validates, deduplicates, rate-limits and stores responses.
- **Admin:** manage customers and surveys, and each survey's allowed sites.
- **Analytics:** NPS, averages, promoter/passive/detractor split and the 0–10 distribution. You can filter by customer, survey, intent, date, score and category, group by intent, sort by score or date, and export CSV.

Design spec: `docs/superpowers/specs/2026-09-20-nps-widget-design.md`. API contract: `docs/api.md`.

## Run locally

Requires Python 3.12+.

```bash
cd nps
python -m venv .venv
source .venv/Scripts/activate      # Windows Git Bash; use .venv/bin/activate on macOS/Linux
pip install -e ".[dev]"
cp .env.example .env.local         # then set ADMIN_PASSWORD and SESSION_SECRET
alembic upgrade head               # creates tables (SQLite ./nps.db by default)
python -m app.seed                 # optional: fictional sample data
uvicorn app.main:create_app --factory --reload
```

Once it's running, these pages are available:

| Page | URL |
|---|---|
| Widget demo host page (dev only) | <http://localhost:8000/demo> |
| Analytics (log in with `ADMIN_PASSWORD`) | <http://localhost:8000/analytics> |
| Surveys, with embed code | <http://localhost:8000/admin/surveys> |

## Environment variables

| Name | Required | Purpose |
|---|---|---|
| `DATABASE_URL` | yes in prod | SQLite locally, Postgres in production. `postgres://` URLs work as given. |
| `ADMIN_PASSWORD` | yes | Admin login. If unset, admin pages return 503. |
| `SESSION_SECRET` | yes | Signs the admin session cookie. Use a long random string. |
| `IP_HASH_SALT` | yes in prod | Salt for hashed client IPs, which are used only for rate limiting. Raw IPs are never stored. |
| `COOKIE_SECURE` | prod: `true` | Only send the admin cookie over HTTPS. |
| `RATE_LIMIT_PER_HOUR` | no (20) | Max responses per client IP per hour. |
| `APP_ENV` | prod: `production` | Disables `/demo` and the seed command. |
| `AUDIENCE_RATE_LIMIT_PER_HOUR` | no (300) | Per-IP limit while a survey's audience mode is open (a whole room shares one campus IP). |
| `ANTHROPIC_API_KEY` | no | Turns on **Summarize comments with AI** in the demo console. |
| `DEMO_BEACON_URL` | no | Site shown in the `/admin/demo` console, e.g. Beacon's URL. |
| `PORT` | set by host | Port the container listens on. |

## Demo console (`/admin/demo`)

Present everything from one browser tab. Log in, then open **Demo** in the admin nav.

- **Tab 1 · Beacon demo** shows the site from `DEMO_BEACON_URL`. Run a search there. **Show survey now** opens the survey immediately, ignoring the frequency cap.
- **Tab 2 · Score & analytics** opens with a **key insight**: how many NPS points getting contacts is worth, NPS by search outcome, and the weekly trend. Below that are live NPS, the distribution, the intent breakdown and the latest responses, refreshing every 5 seconds. New rows flash.
- **Start demo**, then **Reset demo**, deletes the real responses received since you pressed Start. That lets you rerun the demo. Sample data is kept, and the reset only covers the last 12 hours.
- **Load sample data** and **Remove sample data** add or remove 160 fictional responses tagged `sample` (`responses.is_demo`). They're generated from a fixed seed, so the demo is predictable: NPS climbs from about −48 to +33 over eight weeks, and users with contacts score about 90 points higher. Load them right before presenting, because the weeks are counted back from the moment you click. Real responses are never touched. Use **Include sample data** to show real responses only.
- **Tab 3 · Audience** shows a big QR code linking to `/s/<survey-slug>`, a phone-friendly survey page that needs no host site. It also shows the audience's NPS, vote count and newest comments live. **Open voting (2 h)** turns on audience mode: the per-IP limit rises to `AUDIENCE_RATE_LIMIT_PER_HOUR`, so a whole room on one campus IP can vote, and it closes by itself. Duplicate answers from the same phone are still rejected. Audience answers are real responses with intent `live_audience`.
- **Summarize comments with AI** (tab 2) makes one Claude call (`claude-opus-5`, with server-side refusal fallbacks) that groups comments into up to 3 themes per search outcome. Only comment text, score and outcome are sent: no IDs, metadata or survey details. Every quote is checked against the real comments, and any that don't match are dropped. Results are cached for 10 minutes. Errors show a message and never break the page.
- New responses pop up as toasts, and promoters trigger confetti (skipped when reduced motion is on). **Full screen** (or **F**) is for presenting.
- Keys **1**, **2** and **3** switch tabs. After you click inside the framed site, click the console header first, or use the tab buttons.

## Embed the widget

1. In `/admin/customers`, create the customer.
2. In `/admin/surveys`, create a survey. Under **Allowed sites**, list every origin that may show the widget, for example `https://beacon-production.up.railway.app`. Any other site is blocked by `Content-Security-Policy: frame-ancestors`.
3. Paste the survey's snippet into the site:

```html
<script src="https://NPS-HOST/widget.js" data-survey="beacon-main" data-intent="general" async></script>
```

To ask at a specific moment instead of on page load:

```html
<script src="https://NPS-HOST/widget.js" data-survey="beacon-main" data-auto="false" async></script>
<script>
  // Later, e.g. after the user sees results.
  window.BeaconNPS && window.BeaconNPS.show({ intent: "prospect_search" });
</script>
```

The **intent** records what the user was doing when they were asked. Analytics groups and filters by it. Intents are free-form: lowercase letters, digits, `-` and `_`. The widget will not ask the same browser again for 30 days after it submits, or for 7 days after it dismisses. Pass `show({ force: true })` to bypass this while testing.

## Tests

```bash
pytest                                        # unit and API tests (SQLite in memory)
python -m playwright install chromium         # once
pytest -m e2e                                 # real browser: cross-origin embed and submit
ruff check . && ruff format --check . && mypy app
```

CI (`.github/workflows/ci.yml` at the repo root) runs all of these and a Docker build.

## Deploy (Railway)

The service is a plain Docker image, so nothing in it is Railway-specific.

1. Create a new Railway project from the GitHub repo and add a service with **Root Directory** `nps`. Railway detects the `Dockerfile`.
2. Add a **Postgres** database and set the service's `DATABASE_URL` to reference it (`${{Postgres.DATABASE_URL}}`).
3. Set `ADMIN_PASSWORD`, `SESSION_SECRET`, `IP_HASH_SALT`, `COOKIE_SECURE=true` and `APP_ENV=production`.
4. Under **Networking**, generate a domain. Migrations run automatically when the container starts.
5. Check `https://YOUR-DOMAIN/healthz` returns `{"ok":true}`.

## Moving to another host

Any host that runs a Docker container and has Postgres will work. Build `nps/Dockerfile`, set the same environment variables, and point `DATABASE_URL` at the new database. To bring existing data along, `pg_dump` the old database and `pg_restore` it into the new one. No code changes are needed.

## Data model

- **customers:** who the survey belongs to.
- **surveys:** belong to a customer. Each has a globally unique `slug` (the `data-survey` value), the question text, allowed origins and an active flag.
- **responses:** belong to a survey. The customer is copied from the survey on the server and is never trusted from the browser. Each stores intent, score (0–10), optional comment, an anonymous respondent id, an optional host user id, the page URL and referrer (query strings removed), metadata and a salted IP hash.
