import type { Contact } from "@/types";
import { titleCase } from "@/lib/format";
import { getFallbackContacts } from "@/lib/fallback-contacts";
import { findContactsHunter } from "@/lib/hunter";
import { findContactsApollo } from "@/lib/apollo";

const PDL_BASE_URL = "https://api.peopledatalabs.com/v5/person/search";

// Fields we read from a PDL person record (the API returns many more).
interface PdlPerson {
  full_name?: string;
  first_name?: string;
  last_name?: string;
  job_title?: string;
  job_company_name?: string;
  work_email?: string;
  emails?: { address?: string }[];
  mobile_phone?: string;
  phone_numbers?: string[];
}

// Default title keywords for industries where Claude didn't extract any.
// Kept generic so it still finds decision-makers in unfamiliar verticals.
const DEFAULT_TITLE_KEYWORDS = [
  "business development",
  "sales",
  "director",
  "vp operations",
];

const CONTACTS_PER_COMPANY = 3;

// PDL bills per record returned and trial quotas are small; cache per warm
// server instance so repeated demo searches don't re-burn credits.
const cache = new Map<string, Contact[]>();

// Fallback chain: static → Hunter.io → Apollo.io
// Caches empty arrays too to prevent hammering external APIs.
async function withFallbackChain(
  companyName: string,
  _titleKeywords?: string[]
): Promise<Contact[]> {
  // Level 1: Static fallback (ZoomInfo-sourced)
  const staticContacts = getFallbackContacts(companyName);
  if (staticContacts && staticContacts.length > 0) return staticContacts;

  // Level 2: Hunter.io domain search
  const hunterContacts = await findContactsHunter(companyName).catch(() => []);
  if (hunterContacts.length > 0) return hunterContacts;

  // Level 3: Apollo.io people search
  const apolloContacts = await findContactsApollo(companyName).catch(
    () => []
  );
  return apolloContacts;
}

export async function findLeadership(
  companyName: string,
  titleKeywords?: string[]
): Promise<Contact[]> {
  const cacheKey = companyName.toLowerCase().trim();
  const cached = cache.get(cacheKey);
  if (cached) return cached;

  const withFallback = (): Contact[] => getFallbackContacts(companyName) ?? [];

  // Free-tier path: no PDL key means use the fallback chain.
  const apiKey = process.env.PDL_API_KEY;
  if (!apiKey) {
    const contacts = await withFallbackChain(companyName, titleKeywords);
    cache.set(cacheKey, contacts);
    return contacts;
  }

  // Filter keywords <4 chars to prevent accidental over-broad SQL matches.
  const rawKeywords = (titleKeywords && titleKeywords.length > 0)
    ? titleKeywords
    : DEFAULT_TITLE_KEYWORDS;
  const activeKeywords = rawKeywords.filter((k) => k.length >= 4);
  const effectiveKeywords = activeKeywords.length > 0
    ? activeKeywords
    : DEFAULT_TITLE_KEYWORDS;

  // Display priority: keywords earlier in the list rank higher.
  const titleRank = (title: string): number => {
    const lower = title.toLowerCase();
    const i = effectiveKeywords.findIndex((k) => lower.includes(k));
    return i === -1 ? effectiveKeywords.length : i;
  };

  // LIKE with wildcards: PDL company names rarely match job-board names exactly
  // (e.g. Adzuna "Turner Construction" vs PDL "turner construction company")
  const normalized = companyName.toLowerCase().replace(/[%_]/g, "").trim();
  const safeName = normalized.replace(/'/g, "''");
  const titleClause = effectiveKeywords
    .map((k) => `job_title LIKE '%${k.replace(/'/g, "''")}%'`)
    .join(" OR ");
  const sql = `SELECT * FROM person WHERE job_company_name LIKE '%${safeName}%' AND (${titleClause}) AND job_title_levels IN ('vp', 'director')`;

  const res = await fetch(PDL_BASE_URL, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-api-key": apiKey,
    },
    body: JSON.stringify({ sql, size: CONTACTS_PER_COMPANY }),
    signal: AbortSignal.timeout(8000),
  });

  if (res.status === 404) {
    const contacts = await withFallbackChain(companyName, titleKeywords);
    cache.set(cacheKey, contacts);
    return contacts;
  }
  if (res.status === 429) {
    console.warn(`PDL rate limited for: ${companyName}`);
    const contacts = await withFallbackChain(companyName, titleKeywords);
    cache.set(cacheKey, contacts);
    return contacts;
  }
  if (res.status === 402) {
    console.error("PDL quota exhausted (402) — using fallback chain");
    const contacts = await withFallbackChain(companyName, titleKeywords);
    cache.set(cacheKey, contacts);
    return contacts;
  }
  if (!res.ok) {
    console.error(`PDL error ${res.status} for: ${companyName}`);
    const contacts = await withFallbackChain(companyName, titleKeywords);
    cache.set(cacheKey, contacts);
    return contacts;
  }

  const data = await res.json();
  const people: PdlPerson[] = data.data ?? [];

  // Substring LIKE can match unrelated companies for short names ("twenty");
  // require the query name as a whole word in the person's employer name.
  const nameRe = new RegExp(
    `\\b${normalized.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`,
    "i"
  );

  const contacts = people
    .filter((p) => nameRe.test((p.job_company_name as string) ?? ""))
    .map((p): Contact => ({
      name: titleCase(
        p.full_name ?? [p.first_name, p.last_name].filter(Boolean).join(" ")
      ),
      title: titleCase(p.job_title ?? ""),
      email: p.work_email ?? p.emails?.[0]?.address,
      phone: p.mobile_phone ?? p.phone_numbers?.[0],
    }))
    .sort((a, b) => titleRank(a.title) - titleRank(b.title));

  if (contacts.length > 0) {
    cache.set(cacheKey, contacts);
    return contacts;
  }

  // PDL returned no results after filtering; try fallback chain
  const fallbackContacts = await withFallbackChain(companyName, titleKeywords);
  cache.set(cacheKey, fallbackContacts);
  return fallbackContacts;
}
