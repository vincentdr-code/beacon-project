# Beacon project

This monorepo holds two apps that deploy separately on Railway.

| Folder | What it is | Stack |
|---|---|---|
| [`beacon/`](beacon) | Beacon: describe an ideal client, then find who's hiring and who to call | Next.js 16, React 19, Tailwind 4 |
| [`nps/`](nps) | Beacon NPS: an embeddable NPS widget with collector API and analytics | Python, FastAPI, SQLAlchemy, Postgres |

Beacon embeds the NPS widget with one script tag. The NPS service runs as its own service, so any other site can use it too.

CI (`.github/workflows/ci.yml`) runs the checks for whichever folder changed.

> **Keep this repo private.** `beacon/lib/fallback-contacts.ts` and its git history contain third-party contact data sourced from ZoomInfo. Remove it from history before making the repo public.
