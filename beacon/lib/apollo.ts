import type { Contact } from "@/types";
import { titleCase } from "@/lib/format";

const APOLLO_BASE = "https://api.apollo.io/v1";

export async function findContactsApollo(companyName: string): Promise<Contact[]> {
  const apiKey = process.env.APOLLO_API_KEY;
  if (!apiKey) return [];

  try {
    const res = await fetch(`${APOLLO_BASE}/mixed_people/search`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Cache-Control": "no-cache",
        "x-api-key": apiKey,
      },
      body: JSON.stringify({
        q_organization_name: companyName,
        person_titles: ["VP", "Vice President", "Director"],
        per_page: 5,
      }),
      signal: AbortSignal.timeout(8000),
    });

    if (!res.ok) return [];

    const data: { people?: Array<{ name?: string; first_name?: string; last_name?: string; title?: string; email?: string }> } = await res.json();
    const people = data?.people ?? [];

    return people
      .slice(0, 3)
      .map((p): Contact => ({
        name: titleCase(
          p.name ?? [p.first_name, p.last_name].filter(Boolean).join(" ")
        ),
        title: titleCase(p.title ?? ""),
        email: p.email ?? undefined,
      }))
      .filter((c) => c.name); // filter out empty names
  } catch {
    return [];
  }
}
