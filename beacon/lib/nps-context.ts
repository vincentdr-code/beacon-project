// Turns a prospect search result into NPS context, so each survey answer records
// what the user actually got. Kept free of runtime imports so Node can test it directly.
import type { ProspectResponse } from "@/types";

export type SearchIntent = "search_with_contacts" | "search_no_contacts" | "search_no_results";

export interface NpsContext {
  intent: SearchIntent;
  meta: Record<string, string | number>;
}

const QUERY_LIMIT = 200;
const LABEL_LIMIT = 80;

export function searchOutcome(response: ProspectResponse | null, query: string): NpsContext | null {
  // Failed searches (network, quota, parse errors) are our problem, not the user's opinion.
  if (!response || response.error) return null;

  const results = response.results ?? [];
  const withContacts = results.filter((r) => (r.contacts?.length ?? 0) > 0).length;
  const intent: SearchIntent =
    results.length === 0
      ? "search_no_results"
      : withContacts > 0
        ? "search_with_contacts"
        : "search_no_contacts";

  const meta: Record<string, string | number> = {
    results: results.length,
    with_contacts: withContacts,
    contact_coverage: results.length ? Math.round((withContacts / results.length) * 100) / 100 : 0,
    query: query.trim().slice(0, QUERY_LIMIT),
  };
  const industry = response.filters?.industry?.trim();
  const location = response.filters?.location?.trim();
  if (industry) meta.industry = industry.slice(0, LABEL_LIMIT);
  if (location) meta.location = location.slice(0, LABEL_LIMIT);

  return { intent, meta };
}
