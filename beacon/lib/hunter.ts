import type { Contact } from "@/types";
import { titleCase } from "@/lib/format";

const HUNTER_BASE = "https://api.hunter.io/v2";
const CLEARBIT_AUTOCOMPLETE = "https://autocomplete.clearbit.com/v1/companies/suggest";

async function resolveDomain(companyName: string): Promise<string | null> {
  try {
    const res = await fetch(
      `${CLEARBIT_AUTOCOMPLETE}?query=${encodeURIComponent(companyName)}`,
      { signal: AbortSignal.timeout(4000) }
    );
    if (!res.ok) return null;
    const results: { domain?: string }[] = await res.json();
    return results?.[0]?.domain ?? null;
  } catch {
    return null;
  }
}

export async function findContactsHunter(companyName: string): Promise<Contact[]> {
  const apiKey = process.env.HUNTER_API_KEY;
  if (!apiKey) return [];

  const domain = await resolveDomain(companyName);
  if (!domain) return [];

  try {
    const url = `${HUNTER_BASE}/domain-search?domain=${domain}&limit=5&api_key=${apiKey}`;
    const res = await fetch(url, { signal: AbortSignal.timeout(6000) });
    if (!res.ok) return [];

    const data: { data?: { emails?: Array<{ first?: string; last?: string; value?: string; seniority?: string; position?: string }> } } = await res.json();
    const emails = data?.data?.emails ?? [];

    return emails
      .filter((e) => e.seniority === "senior" || e.seniority === "executive")
      .slice(0, 3)
      .map((e): Contact => ({
        name: titleCase([e.first, e.last].filter(Boolean).join(" ")) || "Unknown",
        title: titleCase(e.position ?? ""),
        email: e.value,
      }));
  } catch {
    return [];
  }
}
