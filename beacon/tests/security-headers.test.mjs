import assert from "node:assert/strict";
import { test } from "node:test";
import { securityHeaders } from "../lib/security-headers.ts";

const get = (headers, key) => headers.find((h) => h.key === key)?.value;

test("allows only self and the NPS origin to frame Beacon", () => {
  const h = securityHeaders("https://nps.example.app/");
  assert.equal(get(h, "Content-Security-Policy"), "frame-ancestors 'self' https://nps.example.app");
});

test("falls back to self when NPS_ORIGIN is missing or malformed", () => {
  for (const bad of [undefined, "", "not a url", "https://x.example; script-src *", "*"]) {
    assert.equal(get(securityHeaders(bad), "Content-Security-Policy"), "frame-ancestors 'self'");
  }
});

test("sends the baseline hardening headers", () => {
  const h = securityHeaders("https://nps.example.app");
  assert.match(get(h, "Strict-Transport-Security"), /max-age=\d+/);
  assert.equal(get(h, "X-Content-Type-Options"), "nosniff");
  assert.equal(get(h, "Referrer-Policy"), "strict-origin-when-cross-origin");
});
