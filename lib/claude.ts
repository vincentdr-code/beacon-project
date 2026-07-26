import Anthropic from "@anthropic-ai/sdk";
import type { ICPFilters } from "@/types";

const client = new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY });

export async function parseICP(prompt: string): Promise<ICPFilters> {
  const message = await client.messages.create({
    model: "claude-haiku-4-5-20251001",
    max_tokens: 400,
    messages: [
      {
        role: "user",
        content: `Extract structured search filters from this ideal customer profile description for a B2B sales team prospecting for new clients. Return ONLY valid JSON with no markdown fences.

ICP: "${prompt}"

Return this exact JSON shape:
{
  "keywords": ["keyword1", "keyword2"],
  "location": "City, State or State name",
  "employeeMin": 50,
  "employeeMax": 500,
  "companyType": "any",
  "industry": "construction_management",
  "titleKeywords": ["business development", "preconstruction"]
}

Rules:
- keywords: 2-4 job-relevant search terms from the ICP (e.g. "MEP", "preconstruction", "mechanical engineer", "capture manager", "plant manager")
- location: a real, geocodable US place — a "City, ST" or a state name. Convert colloquial regions to the nearest major city or state (e.g. "Northern Virginia" -> "Arlington, VA"; "Bay Area" -> "San Francisco, CA"; "DMV" -> "Washington, DC"). Never output region nicknames.
- employeeMin/employeeMax: integer headcount bounds from the ICP (use 0 and 10000 if not specified)
- companyType: "subcontractor" if the ICP mentions subcontractor/sub/specialty contractor/trade contractor; "general_contractor" if it mentions GC/prime/general contractor/construction manager; else "any"
- industry: short slug for the dominant vertical. Choose from: "construction_management", "mep", "transmission_distribution", "architecture", "civil_engineering", "manufacturing", "sciences_systems", "aerospace_defense", or "general" if unclear
- titleKeywords: 3-5 decision-maker title keywords relevant to the industry. Examples:
  * construction_management -> ["business development", "preconstruction", "project executive"]
  * mep -> ["business development", "preconstruction", "mep", "mechanical"]
  * transmission_distribution -> ["business development", "project development", "transmission", "substation"]
  * architecture -> ["business development", "principal", "design director"]
  * civil_engineering -> ["business development", "project manager", "transportation", "infrastructure"]
  * manufacturing -> ["business development", "operations", "plant manager", "supply chain"]
  * sciences_systems -> ["business development", "program manager", "solutions", "capture"]
  * aerospace_defense -> ["business development", "capture manager", "program manager", "contracts"]
- Focus on these target verticals: Construction Management (CM/GC), Architecture/Engineering/Civil (MEP, T&D, Architecture, Civil), Manufacturing, Sciences & Systems, Aerospace & Defense`,
      },
    ],
  });

  const text =
    message.content[0].type === "text" ? message.content[0].text.trim() : "{}";
  // Strip markdown fences if present
  const cleanedText = text.replace(/^```(json)?\s*|\s*```$/g, "");

  let parsed: ICPFilters;
  try {
    parsed = JSON.parse(cleanedText) as ICPFilters;
  } catch {
    throw new Error(`Claude returned non-JSON: ${cleanedText.slice(0, 100)}`);
  }

  parsed.companyType = parsed.companyType ?? "any";
  parsed.titleKeywords = parsed.titleKeywords?.slice(0, 5) ?? [];
  parsed.industry = parsed.industry ?? "general";

  return parsed;
}
