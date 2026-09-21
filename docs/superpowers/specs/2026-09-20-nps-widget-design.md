# Beacon NPS: Embeddable NPS Widget + Analytics — Build Prompt / Design Spec

Status: **APPROVED**, with one amendment: the backend is built in **Python** (see §3). Nothing has been built yet.
Date: 2026-09-20
Written so it can be pasted as-is into Claude Code *or* Replit.

---

## 1. Goal

Build a standalone **NPS (Net Promoter Score) service** in its own GitHub repository. It has three parts:

1. **Embeddable widget**: one `<script>` tag on any host site collects a 0–10 score and an optional comment.
2. **Collector API**: validates and stores responses.
3. **Analytics page**: shows scores and comments, **groupable by intent** and **sortable by score**.

The first host site is **Beacon** (`beacon-vincentdr-codes-projects.vercel.app`, a mobile-first Next.js prospecting app / iOS PWA). The service must not depend on Beacon's code. Beacon only adds a script tag and calls one function.

Out of scope for this spec (separate spec → plan cycle): exporting Beacon itself to GitHub.

## 2. Architecture

```
Host site (Beacon)                     NPS service (this repo, own Vercel deploy)
┌──────────────────┐   loads          ┌──────────────────────────────────────┐
│ <script src=     │ ───────────────► │ GET  /widget.js        (static, cached)
│  ".../widget.js" │                  │ POST /api/responses    (public, CORS allowlist)
│  data-site-key>  │ ── POST score ─► │ GET  /analytics        (password-protected page)
│ NpsWidget.show() │                  │ GET  /api/analytics/*  (auth required)
└──────────────────┘                  │ Postgres (responses)
                                      └──────────────────────────────────────┘
```

## 3. Stack (defaults; flag if you disagree)

**Amendment (2026-09-20):** the service is built in Python instead of Next.js, as an experiment. The API contract, data model, and widget behavior below are unchanged. The one thing that cannot be Python is the widget: it runs in the host's browser, so it stays plain JavaScript.

- **Service + analytics page:** Python 3.12, FastAPI. The analytics page is server-rendered with Jinja2. Grouping and sorting are query parameters (`?group=intent&sort=score_desc`), so no frontend framework is needed. Styling is a small hand-written CSS file.
- **Database:** Postgres in production (Neon), SQLAlchemy 2.0 and Alembic migrations checked into the repo. Tests run against SQLite via the same models (generic `JSON` column type, not `jsonb`).
- **Widget:** framework-free vanilla JavaScript in a single hand-written `static/widget.js`, no bundler or build step. Target is small (<15 KB gzipped).
- **Validation:** pydantic models (replaces zod).
- **Tests:** pytest with FastAPI's `TestClient`, and one Playwright (Python) end-to-end smoke test that loads the widget on a static host page. Write tests first.
- **Tooling and CI:** `uv` for dependencies, `ruff` for lint and format, `mypy` for types. GitHub Actions runs lint, typecheck, and tests on every PR.
- **Hosting:** to be confirmed at deploy time (step 5). Vercel's Python/FastAPI support is the first choice to keep everything on one platform. If it is awkward, a Docker-based host such as Render or Fly is the fallback. This does not affect the code.

## 4. Widget behavior

**Embed:**

```html
<script src="https://<nps-host>/widget.js" data-site-key="beacon_xxx" async></script>
<script>
  // Host decides when to ask, and tags *why* with an intent
  window.BeaconNPS.show({ intent: "prospect_search" });
</script>
```

- Public API: `show({ intent, meta? })`, `hide()`. Widget script exposes `window.BeaconNPS`.
- **Rendering:** Shadow DOM so host CSS can't break it and vice versa.
- **Layout:** bottom sheet on mobile (Beacon is an iOS PWA), floating card bottom-right on desktop.
- **Flow:**
  1. "How likely are you to recommend Beacon to a colleague?" with an 11-button 0–10 scale and end labels.
  2. After a score is picked, an optional comment box ("What's the main reason for your score?") and Submit.
  3. Thank-you state, then auto-close.
- **Frequency cap:** stored in `localStorage`. Don't show again for 30 days after submit or 7 days after dismiss. `show({ force: true })` bypasses the cap (used for testing).
- **Respondent identity:** random anonymous ID in `localStorage`. **No emails, no names, no cookies.**
- **Theming:** CSS variables, defaulting to Beacon's editorial look (warm off-white, serif display type, dark ink). Host can override with `data-accent` etc.
- **Accessibility:** keyboard operable, focus-trapped, `role="dialog"`, respects `prefers-reduced-motion`. Tap targets ≥44px.
- **Failure mode:** if the API call fails, show an inline retry. The widget must never throw into the host page.

## 5. Data model

Table `responses`:

| column | type | notes |
|---|---|---|
| id | uuid pk | |
| site_key | text | identifies the host site |
| intent | text | free-form tag from the host, `[a-z0-9_-]{1,64}`, default `unspecified` |
| score | smallint | CHECK 0–10 |
| comment | text null | max 1000 chars, trimmed |
| respondent_id | text | anonymous ID from widget |
| page_url | text null | path only, query string stripped |
| meta | JSON null | small host-supplied context (≤2 KB); `jsonb` on Postgres |
| created_at | timestamptz | default now() |

Indexes on `(site_key, intent)` and `(created_at)`.

**NPS classification:** 9–10 promoter, 7–8 passive, 0–6 detractor. NPS = %promoters − %detractors, rounded to an integer.

Sites are configured in an env-driven allowlist (`SITES` JSON: `site_key` → allowed origins). There is no admin UI for sites in v1.

## 6. Collector API

`POST /api/responses`
- Validates with a pydantic model: score integer 0–10, intent pattern, comment length, `site_key` known.
- CORS: only echoes an origin listed for that site key. Otherwise 403.
- Abuse control: reject if the same `respondent_id` already submitted for the same `(site_key, intent)` in the last 24h (409), plus a per-IP-hash rate limit.
- Returns `201 {id}`. Errors are JSON `{error}`.

`docs/api.md` documents the contract so the service or widget can be re-implemented (e.g. on Replit) without reading the code.

## 7. Analytics page (`/analytics`)

- **Auth:** single shared admin password from env (`ANALYTICS_PASSWORD`), httpOnly signed session cookie. If unset, the page refuses to load, so it is never open by accident.
- **Summary tiles:** overall NPS, response count, promoter / passive / detractor split.
- **Filters:** site, date range (7 / 30 / 90 days / all).
- **Group by:** none or intent. Each group row shows count, average score, NPS, and expands to its comments.
- **Sort:** by score ascending or descending (default), and by date. Applies to responses within groups, and to groups by average score.
- **Responses table:** score badge (color by promoter/passive/detractor), intent, comment, date. Comments render as plain text (never as HTML).
- Mobile-friendly, since it will likely be checked on a phone.
- Non-goals for v1: CSV export, charts over time, multiple users, email alerts. Easy to add later.

## 8. Repo & delivery

- New GitHub repo **`beacon-nps`** under `vincentdr-code`. **Visibility: private by default** (see open question 3).
- Created only **after you approve this spec**, using `gh`. Then push `main`, add CI, connect Vercel to GitHub for auto-deploys.
- Secrets live only in Vercel env vars and a git-ignored `.env.local`. `.env.example` lists names only.
- Repo layout: `app/` (FastAPI service, models, templates), `static/` (`widget.js`, CSS), `migrations/` (Alembic), `docs/` (spec, API), `tests/`, `.github/workflows/`, `pyproject.toml`.
- Work happens on feature branches with small commits.

## 9. Beacon integration (after the service is deployed)

A separate, tiny change to Beacon: add the script tag with its site key, and call `BeaconNPS.show({ intent })` at a sensible moment (for example after the user has viewed prospect results). Nothing else in Beacon changes.

## 10. Build order

1. Repo + scaffold + CI (green on empty tests).
2. DB schema + migrations + `POST /api/responses` (tests first).
3. Widget (built, tested against a static test host page).
4. Analytics page (auth, summary, group by intent, sort by score).
5. Deploy to Vercel, smoke-test end-to-end from a test host page.
6. Beacon integration and live check.

## 11. Open questions for you

1. **What does "intent" mean to you?** I assumed a free-form tag the host sets when it asks (e.g. `prospect_search`, `contact_lookup`), so analytics can group by *what the user was doing*. If you meant something else (e.g. the industry or ICP they searched for, or a user-selected reason), tell me and I'll change the model.
2. **Analytics access:** shared password is my default. Do you need per-person logins or Vercel/GitHub SSO?
3. **Repo visibility and name:** `beacon-nps`, private? (Comments can contain sensitive feedback, so private seemed safer.)
4. **Database:** Neon Postgres via Vercel is my default. Any preference or constraint (e.g. must be free tier, or must match what Replit offers)?
5. **Comment prompt:** one generic prompt for everyone, or different follow-up wording for promoters vs detractors?
