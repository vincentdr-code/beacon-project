import type { Contact } from "@/types";

const PDL_BASE_URL = "https://api.peopledatalabs.com/v5/person/search";

const LEADERSHIP_TITLES = [
  "VP Business Development",
  "VP Engineering",
  "Director of MEP",
  "Director of Preconstruction",
];

export async function findLeadership(companyName: string): Promise<Contact[]> {
  const apiKey = process.env.PDL_API_KEY;
  if (!apiKey) throw new Error("PDL_API_KEY not set");

  const titleList = LEADERSHIP_TITLES.map((t) => `'${t}'`).join(", ");
  const safeName = companyName.replace(/'/g, "''");
  const sql = `SELECT * FROM person WHERE job_company_name='${safeName}' AND job_title IN (${titleList}) LIMIT 2`;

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
    name: p.full_name ?? [p.first_name, p.last_name].filter(Boolean).join(" "),
    title: p.job_title ?? "",
    email: p.work_email ?? p.emails?.[0]?.address,
    phone: p.mobile_phone ?? p.phone_numbers?.[0],
  }));
}
