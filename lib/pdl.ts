import type { Contact } from "@/types";
import { titleCase } from "@/lib/format";
import { getFallbackContacts } from "@/lib/fallback-contacts";

const PDL_BASE_URL = "https://api.peopledatalabs.com/v5/person/search";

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

export async function findLeadership(
  companyName: string,
  titleKeywords?: string[]
): Promise<Contact[]> {
  const cacheKey = companyName.toLowerCase().trim();
  const cached = cache.get(cacheKey);
  if (cached) return cached;

  const withFallback = (): Contact[] => getFallbackContacts(companyName) ?? [];

  // Free-tier path: no PDL key means the app runs on static fallback only.
  const apiKey = process.env.PDL_API_KEY;
  if (!apiKey) {
    const contacts = withFallback();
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
    const contacts = withFallback();
    cache.set(cacheKey, contacts);
    return contacts;
  }
  if (res.status === 429) {
    console.warn(`PDL rate limited for: ${companyName}`);
    return withFallback();
  }
  if (res.status === 402) {
    console.error("PDL quota exhausted (402) — using fallback directory");
    return withFallback();
  }
  if (!res.ok) {
    console.error(`PDL error ${res.status} for: ${companyName}`);
    return withFallback();
  }

  const data = await res.json();
  const people: Record<string, any>[] = data.data ?? [];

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

  const finalContacts = contacts.length > 0 ? contacts : withFallback();
  cache.set(cacheKey, finalContacts);
  return finalContacts;
}
