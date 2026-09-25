// Run with: npm test  (Node's built-in test runner + type stripping; no extra dependencies)
import assert from "node:assert/strict";
import { test } from "node:test";
import { searchOutcome } from "../lib/nps-context.ts";

const job = { id: "1", title: "Assistant Superintendent", company: "Acme", location: "DC", url: "" };
const withContacts = { company: "Acme", jobPosting: job, contacts: [{ name: "A B", title: "VP" }] };
const noContacts = { company: "Beta", jobPosting: { ...job, id: "2" }, contacts: [] };

test("results with at least one contact", () => {
  const ctx = searchOutcome(
    { results: [withContacts, noContacts, noContacts, noContacts], error: null },
    "  MEP firms in NoVA  "
  );
  assert.equal(ctx.intent, "search_with_contacts");
  assert.deepEqual(ctx.meta, {
    results: 4,
    with_contacts: 1,
    contact_coverage: 0.25,
    query: "MEP firms in NoVA",
  });
});

test("results but no contacts", () => {
  const ctx = searchOutcome({ results: [noContacts, noContacts], error: null }, "q");
  assert.equal(ctx.intent, "search_no_contacts");
  assert.equal(ctx.meta.with_contacts, 0);
  assert.equal(ctx.meta.contact_coverage, 0);
});

test("successful search with zero results", () => {
  const ctx = searchOutcome({ results: [], error: null }, "q");
  assert.equal(ctx.intent, "search_no_results");
  assert.equal(ctx.meta.results, 0);
  assert.equal(ctx.meta.contact_coverage, 0);
});

test("failed searches produce no survey context", () => {
  assert.equal(searchOutcome({ results: [], error: "Job search failed." }, "q"), null);
  assert.equal(searchOutcome(null, "q"), null);
});

test("coverage is rounded to two decimals", () => {
  const ctx = searchOutcome({ results: [withContacts, noContacts, noContacts], error: null }, "q");
  assert.equal(ctx.meta.contact_coverage, 0.33);
});

test("query is trimmed to 200 characters", () => {
  const ctx = searchOutcome({ results: [], error: null }, "x".repeat(500));
  assert.equal(ctx.meta.query.length, 200);
});

test("parsed industry and location are included when present", () => {
  const ctx = searchOutcome(
    { results: [], error: null, filters: { industry: " construction ", location: "Washington, DC" } },
    "q"
  );
  assert.equal(ctx.meta.industry, "construction");
  assert.equal(ctx.meta.location, "Washington, DC");
  const bare = searchOutcome({ results: [], error: null, filters: { industry: "", location: "" } }, "q");
  assert.equal("industry" in bare.meta, false);
});
