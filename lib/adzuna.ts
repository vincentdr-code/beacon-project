import type { ICPFilters, JobPosting } from "@/types";
import { fixAcronyms, formatCompanyName } from "@/lib/format";

const ADZUNA_BASE = "https://api.adzuna.com/v1/api/jobs/us/search/1";

// Staffing/recruiting firms post jobs on behalf of clients — they are noise for
// prospecting, since the real hiring company is hidden behind the agency.
const RECRUITER_BLOCKLIST = [
  // General staffing
  "actalent", "jobot", "michael page", "aerotek", "insight global", "robert half",
  "randstad", "adecco", "kforce", "teksystems", "cybercoders", "gpac", "hays",
  "manpower", "kelly services", "apex systems", "motion recruitment", "beacon hill",
  "addison group", "lasalle network", "express employment", "system one", "lhh",
  "spencer ogden", "judge group", "brooksource", "collabera", "diversant",
  // Defense / Aerospace / Sciences staffing
  "bradley-morris", "recruitmilitary", "orion talent", "clearancejobs",
  "leapfrog staffing", "atlas mps",
  // Manufacturing staffing
  "staffmark", "spherion", "volt information", "talentburst",
  "workforce solutions", "elwood staffing",
  // Sciences / IT staffing
  "modis", "experis", "softworld", "infosys bpm",
  "ciber", "igate", "genesis10",
];

const RECRUITER_PATTERNS =
  /staffing|recruit|talent|personnel|headhunt|employment|search group|search partners|jobs via|clearance jobs|military transition|veteran hiring/i;

function isRecruiter(company: string): boolean {
  const lower = company.toLowerCase();
  return (
    RECRUITER_BLOCKLIST.some((r) => lower.includes(r)) ||
    RECRUITER_PATTERNS.test(company)
  );
}

// General contractors / construction managers — filtered out when the user
// explicitly asks for subcontractors, since GCs will show up on any MEP or
// preconstruction keyword search but aren't the target.
const GC_BLOCKLIST = [
  "hitt contracting", "hitt", "gilbane", "turner construction", "skanska",
  "clark construction", "dpr construction", "whiting-turner", "mccarthy",
  "suffolk construction", "hensel phelps", "mortenson", "balfour beatty",
  "brasfield & gorrie", "walsh group", "barton malow", "webcor builders",
  "gray construction", "kitchell", "pepper construction", "arrreno",
  "james g. davis", "davis construction", "manhattan construction",
  "harkins builders", "grunley construction", "rand construction",
];

function isGeneralContractor(company: string): boolean {
  const lower = company.toLowerCase();
  return GC_BLOCKLIST.some((r) => lower.includes(r));
}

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
  // Fetch extra postings since recruiter filtering and dedup thin the list
  url.searchParams.set("results_per_page", "50");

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
    const rawCompany =
      (r.company as Record<string, unknown> | undefined)?.display_name as
        | string
        | undefined;
    if (!rawCompany || isRecruiter(rawCompany)) continue;
    if (filters.companyType === "subcontractor" && isGeneralContractor(rawCompany)) continue;
    const company = formatCompanyName(rawCompany);
    if (seen.has(company)) continue;
    seen.add(company);
    const location: string =
      ((r.location as Record<string, unknown> | undefined)?.display_name as
        | string
        | undefined) ?? filters.location;
    postings.push({
      id: String(r.id),
      title: fixAcronyms((r.title as string) ?? ""),
      company,
      location,
      url: (r.redirect_url as string) ?? "",
    });
  }

  // Cap at 8 companies: PDL trial allows 10 lookups/min, so 8 leaves headroom
  return postings.slice(0, 8);
}
