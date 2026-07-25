import type { Contact } from "@/types";
import { titleCase } from "@/lib/format";

const PDL_BASE_URL = "https://api.peopledatalabs.com/v5/person/search";

// PDL stores text fields lowercase-normalized; titles must be lowercase to match
const LEADERSHIP_TITLES = [
  "vp business development",
  "vp engineering",
  "director of mep",
  "director of preconstruction",
];

export async function findLeadership(companyName: string): Promise<Contact[]> {
  const apiKey = process.env.PDL_API_KEY;
  if (!apiKey) throw new Error("PDL_API_KEY not set");

  const titleList = LEADERSHIP_TITLES.map((t) => `'${t}'`).join(", ");
  // LIKE with wildcards: PDL company names rarely match job-board names exactly
  // (e.g. Adzuna "Turner Construction" vs PDL "turner construction company")
  const safeName = companyName
    .toLowerCase()
    .replace(/'/g, "''")
    .replace(/[%_]/g, "");
  const sql = `SELECT * FROM person WHERE job_company_name LIKE '%${safeName}%' AND job_title IN (${titleList})`;

  const res = await fetch(PDL_BASE_URL, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-api-key": apiKey,
    },
    body: JSON.stringify({ sql, size: 2 }),
    signal: AbortSignal.timeout(8000),
  });

  if (res.status === 404) return [];
  if (!res.ok) {
    console.error(`PDL error ${res.status} for: ${companyName}`);
    return [];
  }

  const data = await res.json();
  const people: Record<string, any>[] = data.data ?? [];

  return people.map((p): Contact => ({
    name: titleCase(
      p.full_name ?? [p.first_name, p.last_name].filter(Boolean).join(" ")
    ),
    title: titleCase(p.job_title ?? ""),
    email: p.work_email ?? p.emails?.[0]?.address,
    phone: p.mobile_phone ?? p.phone_numbers?.[0],
  }));
}
