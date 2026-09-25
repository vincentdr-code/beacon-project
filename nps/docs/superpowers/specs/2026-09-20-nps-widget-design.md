# Beacon NPS: Embeddable NPS Platform (Python) — Design Spec v2

Status: **APPROVED (v2.1, 2026-09-24).** Decisions: monorepo, Beacon moves to Railway, user supplies Beacon demo data. Supersedes v1, which was narrower (widget + collector + analytics only).
Date: 2026-09-20

**What changed since v1:** the project is now modeled on the class reference transcript (a ChatGPT-written NPS platform spec: customers → surveys → responses, iframe widget, CSV export, published report snapshots, share links, customer email template). Decisions made with the user: **Python** backend, **no Vercel**, **Railway** as host, delivered in **two phases**, and the service is **attached to Beacon** by embedding (Beacon adds one script tag).

---

## 1. Goal and phases

A standalone NPS service, in its own GitHub repo, that any site can embed, starting with **Beacon** (a mobile-first Next.js prospecting app the user will keep developing all semester).

| Phase | Delivers | Demo-able alone? |
|---|---|---|
| **1: Collect and analyze** | Customers and surveys, iframe widget + loader, collector API, private analytics (filter, group by intent, sort by score), CSV export, seed data, Docker, Railway deploy, Beacon integration | Yes |
| **2: Report** | Report builder, immutable published snapshots, customer-facing report page, secure share links, print/PDF layout, copyable customer email | Builds on 1 |

Each phase gets its own implementation plan. **This spec fully specifies Phase 1 and outlines Phase 2** (§10); Phase 2 gets its own detailed spec review before its plan.

Out of scope here (separate spec): exporting Beacon itself to GitHub and moving it off Vercel (§11).

## 2. Architecture

```
Host site (Beacon)                      NPS service (this repo, one container, Railway)
┌────────────────────┐  1. loads       ┌───────────────────────────────────────────┐
│ <script src=       │ ──────────────► │ GET  /widget.js      loader (static)
│  ".../widget.js"   │                 │ GET  /embed          iframe page (Jinja)
│  data-survey=...   │  2. injects     │ POST /api/responses  public collector
│  data-intent=...>  │    iframe ────► │ GET  /analytics      admin (password)
│                    │ ◄─ postMessage  │ GET  /admin/...      customers, surveys
└────────────────────┘   (resize,      │ GET  /healthz
                          submitted)   │ Postgres (DATABASE_URL)
                                       └───────────────────────────────────────────┘
```

The iframe is served from the NPS origin, so the iframe's `POST /api/responses` is **same-origin: no CORS is needed**. Who may embed a survey is controlled by `Content-Security-Policy: frame-ancestors` on `/embed`, built from that survey's allowed origins.

## 3. Stack and hosting

- **Python 3.12+**, FastAPI, Jinja2 (server-rendered admin and iframe page), SQLAlchemy 2, Alembic, pydantic v2, itsdangerous (signed cookie).
- **Database:** `DATABASE_URL`. SQLite for local dev and tests; Postgres in production (Railway plugin). `postgres://` URLs are normalized for SQLAlchemy. JSON columns use the generic `JSON` type.
- **Widget loader and iframe page:** hand-written vanilla JS, no bundler.
- **Tests:** pytest for logic and API; Playwright (Python) for one end-to-end test. Tests first.
- **Tooling:** `pip` + `pyproject.toml` (uv is not installed), ruff, mypy, GitHub Actions CI.
- **Hosting:** **Railway.** The service ships as a `Dockerfile`; Railway builds it from the GitHub repo and provides Postgres. The user creates and logs into the Railway account (Claude cannot create accounts or sign in); Claude prepares everything else and walks through the dashboard steps. No host-specific code: everything is env vars, so moving hosts is configuration only.
- GitHub is the source of truth; GitHub Actions is CI only.

## 4. Data model (Phase 1)

**customers**: `id` uuid, `name`, `slug` (unique), `logo_url` null, `primary_contact_name` null, `primary_contact_email` null, `branding` JSON null, `created_at`, `updated_at`.

**surveys**: `id` uuid, `customer_id` FK, `name`, `slug` (**globally unique**; this is what `data-survey` uses), `description` null, `allowed_origins` JSON list (who may frame the widget), `question` (default "How likely are you to recommend us?"), `active` bool default true, `created_at`, `updated_at`.

**responses**: `id` uuid, `customer_id` FK, `survey_id` FK (the server derives `customer_id` from the survey; the browser never supplies it), `intent` text (default `general`), `score` smallint CHECK 0–10, `comment` text null (max 1000), `respondent_id` (anonymous, from loader; used for dedupe), `external_user_id` null (optional, host-supplied), `page_url` null and `referrer` null (query string and fragment stripped), `metadata` JSON null (≤2 KB), `ip_hash` (salted SHA-256; used only for rate limiting), `created_at`.

Indexes: `responses(survey_id, intent)`, `responses(created_at)`, `responses(customer_id)`.

**Intent** is a first-class string, never an enum. It is the context in which the respondent is asked (e.g. `signup`, `onboarding`, `renewal`, `general`). Constraint: `[a-z0-9_-]{1,64}`.

**NPS math** lives in one pure module used by analytics, CSV, and (Phase 2) reports: `classify(score)` (0–6 detractor, 7–8 passive, 9–10 promoter), `summarize(scores)` → count, promoter/passive/detractor counts and percentages, average, NPS = %promoters − %detractors rounded half-up, and `distribution(scores)` for 0–10. Aggregates are never stored on rows.

## 5. Widget: loader + iframe

**Embed:**
```html
<script src="https://NPS-HOST/widget.js" data-survey="beacon-main" data-intent="signup" async></script>
```
- **Loader (`/widget.js`)** runs on the host page. Reads `data-*` (`survey`, `intent`, optional `user-id`, `auto`), checks the frequency cap, creates a fixed-position container and an iframe pointing at `/embed?survey=…&intent=…&rid=…&page=…&ref=…`. Shows automatically unless `data-auto="false"`. Also exposes `window.BeaconNPS.show({intent, meta, force})` and `hide()`, with a small pre-load queue so calls before the script loads are not lost.
- **Frequency cap** (loader side, `localStorage`): 30 days after submit, 7 days after dismiss; `force: true` bypasses. Anonymous respondent ID is generated and stored by the loader and passed to the iframe. No emails, no cookies.
- **postMessage protocol** (iframe → loader; loader verifies `event.origin` equals the NPS origin): `nps:resize {height}`, `nps:submitted`, `nps:dismissed`.
- **Layout:** bottom sheet on mobile, floating card bottom-right on desktop; loader sets the iframe's size from `nps:resize`.
- **Iframe page (`/embed`)**: question, 0–10 buttons in a 6-column grid (≥44px tap targets), end labels, optional comment ("What is the main reason for your score?"), Submit, thank-you state, inline error and retry. Accessible (keyboard, focus, `prefers-reduced-motion`). Styling comes from a small CSS file with variables and defaults to Beacon's editorial look (warm off-white, serif display type).
- `/embed` returns `frame-ancestors` from the survey's `allowed_origins` (`'none'` if empty or the survey is missing/inactive).
- The widget must never throw into the host page.

## 6. Collector API

`POST /api/responses` (JSON): `{ survey, intent, score, comment, respondentId, externalUserId, pageUrl, referrer, metadata }`.
- pydantic validation; score is a strict integer 0–10; unknown or inactive `survey` → 404.
- Duplicate (same `respondent_id`, survey, intent within 24h) → 409. Per-IP-hash rate limit per hour (configurable) → 429. Success → `201 {id}`. Errors are JSON `{error}`.
- **Honest limits:** anyone who knows a survey slug can POST directly (as with any public NPS endpoint). Rate limiting, dedupe, and validation contain abuse; this endpoint is not a security boundary. Analytics never trust widget input.

## 7. Admin and analytics (Phase 1)

- **Auth:** one admin password from env (`ADMIN_PASSWORD`) and a signed httpOnly session cookie (`SESSION_SECRET`). Isolated in `app/auth.py` so it can be swapped for a real identity provider later. If either env var is unset, admin pages return 503 (never open by accident).
- **`/admin/customers`, `/admin/surveys`:** list, create, edit (name, slug, contact, allowed origins, active). Shows the embed snippet for each survey.
- **`/analytics`** (server-rendered, mobile-friendly), with a shared filter object (`ResponseFilter`: customer, survey, intent, exact score or range, NPS category, date range) used by every widget on the page and by CSV:
  - Summary: total responses, NPS, average score, promoter/passive/detractor %.
  - Score distribution 0–10: bars plus the numeric counts.
  - **Intent breakdown:** per intent, count, NPS, average, P/P/D %; clicking an intent filters the whole page; "All intents" resets.
  - **Responses table:** date, customer, survey, intent, score badge, category, full comment (not truncated). **Sort:** score asc/desc, newest/oldest. **Group by intent** toggle (expandable groups, ordered by average score when sorting by score).
- Comments are always rendered as escaped text.
- **CSV export:** `/analytics/export.csv` with the same query string, honoring the active filters. Columns: response id, customer, survey, intent, score, category, comment, external user id, page url, referrer, metadata, created at. Cells that start with `= + - @` are prefixed with `'` to prevent spreadsheet formula injection.

## 8. Seed data

`python -m app.seed`: 2–3 customers, several surveys, ~50 realistic fake responses (mixed intents, scores, comments, dates over ~90 days). Refuses to run when `APP_ENV=production`. Never runs automatically.

## 9. Repo and delivery

- **Monorepo:** `vincentdr-code/beacon-project` (**private**; switched from public on 2026-09-24 because Beacon's `lib/fallback-contacts.ts` holds third-party ZoomInfo contact data, in history too. Strip that before ever making it public). Beacon lives in `beacon/`, this service in `nps/`, both imported with full git history. Railway runs each folder as its own service.
- Layout inside `nps/`: `app/` (routes, models, nps, queries, auth, seed), `templates/`, `static/`, `migrations/`, `tests/`, `docs/`, `.github/workflows/`, `Dockerfile`, `README.md`, `.env.example`, `pyproject.toml`.
- Secrets only in Railway env vars and a git-ignored `.env.local`; `.env.example` has names only.
- CI: one workflow at the repo root, with a job per folder, filtered by path.
- README documents setup, env vars, migrations, seed, embedding, deployment to Railway, and how to move to another host/Postgres.
- `docs/api.md` documents the loader attributes, postMessage protocol, and collector API so the service can be re-implemented elsewhere.

## 10. Phase 2 outline (detailed spec later)

Modeled on the transcript, sharing Phase 1's `ResponseFilter` and `nps` module (no second calculation path):
- `reports` table (customer, optional survey(s), name, period, filters JSON, `snapshot_data` JSON, status draft/published/archived, executive summary, key observations, **internal notes that never appear in customer-facing output**, `published_at`).
- **Publish** freezes results into `snapshot_data`; published reports never change when new responses arrive. The analytics dashboard stays live.
- Customer-facing report page with print/PDF-friendly layout (header, executive summary, distribution, intent breakdown, optional comments, scaffolding for trends and period comparison).
- Secure share links (`/shared/report/<token>`, `secrets.token_urlsafe`), with revoke and optional expiry; a link exposes only the published snapshot.
- **Prepare Customer Email:** editable, copyable subject and body using the transcript's variables and default template; never sends automatically. Delivery history table and provider integration are designed for but not built.
- No AI, embeddings, or LLM calls required; raw comments, scores, intents, and timestamps are kept so AI analysis can be added later.

## 11. Beacon integration and sequencing

Beacon-side change is small: add the script tag (survey slug, default intent) and optionally call `BeaconNPS.show({intent})` after prospect results load. Because allowed origins are stored per survey in the admin UI, a change to Beacon's URL is a config edit, not a code change.

Order:
1. **NPS Phase 1** (this spec), built and tested locally, CI green.
2. **Railway:** deploy `nps/` with Postgres, and move **Beacon** off Vercel to Railway (a Railway service rooted at `beacon/`, same env var names). Beacon's live URL changes to its Railway URL.
3. **Beacon embed:** script tag in Beacon's layout, survey origin set to Beacon's Railway URL, verified live.
4. Retire the Vercel deployment (the user does this in the Vercel dashboard once Railway is live).
5. **NPS Phase 2** (reports).

## 12. Assumptions and open questions

1. **Demo data:** the user creates Beacon's real customer, survey and intents in the admin UI. The seed command only creates clearly fictional sample customers for trying out analytics.
2. **Repo visibility:** private (see §9).
3. **Admin access:** single shared password; per-person logins are out of scope.
4. **Railway costs:** I have not verified Railway's current pricing or free allowance. Check the plan on your account before deploying.

## 13. Phase 1 acceptance criteria

1. Seed or create a customer and a survey for it.
2. Open the widget in a browser, submit 0–10 with an optional comment, and the response survives an app restart.
3. Embed via the script tag on an external test page with `data-intent`; the intent is stored.
4. A page whose origin is not in the survey's allowed origins cannot frame the widget.
5. Log in at `/analytics`; select customer and survey; see totals, NPS, average, P/P/D %, distribution, and the intent breakdown.
6. Filter by intent, date, exact score or range, and category; sort by score and by date; group by intent; read full comments.
7. Export the filtered responses as CSV.
8. The same code runs against SQLite and Postgres by changing only `DATABASE_URL`.
9. CI is green on GitHub; the service builds from the `Dockerfile` and runs on Railway.
10. Beacon shows the widget and a submitted response appears in `/analytics` (after §11 step 3).
