import type { ICPFilters, JobPosting } from "@/types";

const ADZUNA_BASE = "https://api.adzuna.com/v1/api/jobs/us/search/1";

export async function searchJobs(filters: ICPFilters): Promise<JobPosting[]> {
  const appId = process.env.ADZUNA_APP_ID;
  const appKey = process.env.ADZUNA_APP_KEY;
  if (!appId || !appKey) throw new Error("Adzuna credentials not set");

  const url = new URL(ADZUNA_BASE);
  url.searchParams.set("app_id", appId);
  url.searchParams.set("app_key", appKey);
  // what_or matches ANY keyword; "what" ANDs them and often returns zero
  url.searchParams.set("what_or", filters.keywords.join(" "));
  url.searchParams.set("where", filters.location);
  url.searchParams.set("results_per_page", "20");

  const res = await fetch(url.toString(), {
    headers: { Accept: "application/json" },
    signal: AbortSignal.timeout(10000),
  });

  if (!res.ok) {
    console.error(`Adzuna error ${res.status}`);
    return [];
  }

  const data = await res.json();
  const raw: Record<string, unknown>[] = data.results ?? [];

  // Deduplicate by company — keep first posting per company name
  const seen = new Set<string>();
  const postings: JobPosting[] = [];

  for (const r of raw) {
    const company: string =
      ((r.company as Record<string, unknown> | undefined)?.display_name as
        | string
        | undefined) ?? "Unknown";
    if (seen.has(company)) continue;
    seen.add(company);
    const location: string =
      ((r.location as Record<string, unknown> | undefined)?.display_name as
        | string
        | undefined) ?? filters.location;
    postings.push({
      id: String(r.id),
      title: (r.title as string) ?? "",
      company,
      location,
      url: (r.redirect_url as string) ?? "",
    });
  }

  return postings.slice(0, 10); // Cap at 10 companies for demo pacing
}
