# Beacon

Describe your ideal client in plain English. Beacon finds the companies that are **hiring right now** and **who to call** there.

Live: https://beacon-production-b85e.up.railway.app

## How it works

1. **Parse.** Claude (Haiku) turns the sentence into search filters (`lib/claude.ts`): keywords, location, company size, industry and target titles.
2. **Hiring signal.** Adzuna job postings, deduplicated by company, with recruiting firms filtered out (`lib/adzuna.ts`).
3. **Contacts.** Leadership contacts per company (`lib/pdl.ts`), trying each source in turn: People Data Labs, then a built-in fallback list, then Hunter.io, then Apollo.io. Results are cached, and one failed lookup never fails the search.
4. **Orchestration.** `app/api/prospect/route.ts` runs the steps and returns results plus the parsed `filters`.
5. **Feedback.** After results appear, Beacon asks one NPS question through the widget from [`../nps`](../nps). Each answer records what the search returned: contacts found, results without contacts, or no results (`lib/nps-context.ts`).

## Environment variables

| Name | Required | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | yes | Query parsing |
| `ADZUNA_APP_ID`, `ADZUNA_APP_KEY` | yes | Job postings |
| `PDL_API_KEY` | no | Contact lookup. Without it, Beacon uses the fallback sources |
| `HUNTER_API_KEY`, `APOLLO_API_KEY` | no | Extra contact fallbacks |
| `NEXT_PUBLIC_NPS_SRC`, `NEXT_PUBLIC_NPS_SURVEY` | no | NPS widget script URL and survey slug (build time). Leave both unset to disable the widget |
| `NPS_ORIGIN` | no | The NPS service origin allowed to frame Beacon (its demo console). All other sites are blocked |

Copy `.env.example` to `.env.local` for local development. Never commit real values.

## Run, test, build

```bash
npm install
npm run dev      # http://localhost:3000
npm test         # unit tests (Node's built-in runner, no extra dependencies)
npm run lint
npm run build
```

## Deploy

Railway service with root directory `beacon/`. It redeploys only when files under `beacon/` change (watch pattern). For a variables-only change, run `railway redeploy -s beacon -y`. Security headers are set in `next.config.ts` (`lib/security-headers.ts`).

## Data warning

`lib/fallback-contacts.ts` (and its git history) contains third-party contact data sourced from ZoomInfo. **Keep this repository private**, and strip that data from the history before ever publishing it.
