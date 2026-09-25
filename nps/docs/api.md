# Beacon NPS: widget and API contract

This document is enough to re-implement the widget or the service, for example on Replit, without reading the code.

## Loader script: `GET /widget.js`

These attributes go on the `<script>` tag:

| Attribute | Required | Meaning |
|---|---|---|
| `data-survey` | yes | Survey slug. |
| `data-intent` | no (`general`) | Default intent. Must match `[a-z0-9_-]{1,64}`. |
| `data-user-id` | no | The host's own user id, stored as `external_user_id`. |
| `data-auto` | no (`true`) | Set to `false` to show the widget only when `BeaconNPS.show()` is called. |

It exposes this JavaScript API:

- `window.BeaconNPS.show({ intent?, meta?, userId?, force? })`
  - `meta` is a small object (at most 2 KB as JSON) stored with the response.
  - `force` ignores the frequency cap.
- `window.BeaconNPS.hide()`
- `window.BeaconNPS.setContext({ intent?, meta? })` records what the user just experienced. Later `show()` calls use it unless they pass their own `intent` or `meta`. It can be queued like `show`. Beacon calls it after every successful search with an outcome intent (`search_with_contacts`, `search_no_contacts` or `search_no_results`) and metadata `{results, with_contacts, contact_coverage, query, industry?, location?}`.
- Calls made before the script loads can be queued with `window.BeaconNPS = { q: [["show", {...}]] }`.

The loader stores these `localStorage` keys on the host origin:

- `bnps:rid`: anonymous respondent id.
- `bnps:done:<survey>` and `bnps:dismiss:<survey>`: timestamps used for the 30-day and 7-day caps.

The loader injects an iframe pointing at:

```
/embed?survey=<slug>&intent=<intent>&rid=<respondent id>&uid=<user id>&page=<location.href>&ref=<document.referrer>[&meta=<json>]
```

## Iframe page: `GET /embed`

- Returns `404` if the survey is unknown or inactive.
- Sends `Content-Security-Policy: frame-ancestors 'self' <survey allowed origins>`. Browsers check every ancestor, so `'self'` (the NPS origin) is always allowed. That lets `/admin/demo` frame a host site which frames the widget. Unknown or inactive surveys get `'none'`.

The iframe talks to the loader with `postMessage`. The loader accepts only messages whose origin is the NPS origin and whose source is its own iframe.

| Message | When |
|---|---|
| `{type: "nps:resize", height}` | Content height changed. |
| `{type: "nps:submitted"}` | Response saved (the loader hides the widget after 2.5 s). |
| `{type: "nps:dismissed"}` | User closed the widget. |

The host page can also receive one message from its parent:

| Message | Effect |
|---|---|
| `{type: "nps:show", intent}` | Opens the widget with `force: true`. A blank `intent` uses the host's latest `setContext`. Accepted only when `event.origin` is the NPS origin and `event.source` is `window.parent`. The admin demo console uses this. |

## Standalone survey page: `GET /s/<slug>`

This is a full-page survey for phones, for example opened from a QR code. It needs no host site. Query `i` sets the intent (default `live_audience`), and responses carry `meta: {"source": "qr"}`. The phone generates and remembers its own anonymous respondent ID. The page itself can't be framed.

## Collector: `POST /api/responses`

This endpoint is same-origin from the iframe, so it needs no CORS. Send JSON:

```json
{
  "survey": "beacon-main",
  "intent": "prospect_search",
  "score": 9,
  "comment": "Found two good leads",
  "respondentId": "r_4f9c0a1b2c3d4e5f60718293",
  "externalUserId": null,
  "pageUrl": "https://beacon.example/results?q=hvac",
  "referrer": null,
  "metadata": {"plan": "free"}
}
```

These rules are enforced on the server:

- `score` must be an integer from 0 to 10. Strings and floats are rejected.
- `comment` is trimmed and at most 1000 characters.
- `respondentId` matches `[A-Za-z0-9_-]{8,64}`.
- Query strings and fragments are stripped from `pageUrl` and `referrer`.
- The customer is derived from the survey. Any `customerId` in the body is ignored.

| Status | Body | Meaning |
|---|---|---|
| 201 | `{"id": "<uuid>"}` | Stored. |
| 404 | `{"error": ...}` | Unknown or inactive survey. |
| 409 | `{"error": ...}` | Same respondent, survey and intent within 24 h. The widget treats this as success. |
| 422 | `{"error": ...}` | Validation failed. |
| 429 | `{"error": ...}` | Rate limit: `RATE_LIMIT_PER_HOUR` per client IP (using the last `X-Forwarded-For` hop), or `AUDIENCE_RATE_LIMIT_PER_HOUR` while the survey's audience mode is open. |

## NPS math

- Scores 0–6 are detractors, 7–8 are passives, and 9–10 are promoters.
- NPS = %promoters − %detractors, rounded half away from zero, so it ranges from −100 to +100.
- Percentages and the average are rounded to one decimal.
- With no responses, every metric is empty (shown as "–").
