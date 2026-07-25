import Anthropic from "@anthropic-ai/sdk";
import type { ICPFilters } from "@/types";

const client = new Anthropic({ apiKey: process.env.ANTHROPIC_API_KEY });

export async function parseICP(prompt: string): Promise<ICPFilters> {
  const message = await client.messages.create({
    model: "claude-haiku-4-5-20251001",
    max_tokens: 256,
    messages: [
      {
        role: "user",
        content: `Extract structured search filters from this ideal customer profile description for a construction/engineering staffing firm. Return ONLY valid JSON with no markdown fences.

ICP: "${prompt}"

Return this exact JSON shape:
{
  "keywords": ["keyword1", "keyword2"],
  "location": "City, State or State name",
  "employeeMin": 50,
  "employeeMax": 500
}

Rules:
- keywords: 2-4 job-relevant search terms from the ICP (e.g. "MEP", "preconstruction", "mechanical engineer", "mission critical", "multifamily")
- location: a real, geocodable US place — a "City, ST" or a state name. Convert colloquial regions to the nearest major city or state (e.g. "Northern Virginia" -> "Arlington, VA"; "Bay Area" -> "San Francisco, CA"; "DMV" -> "Washington, DC"). Never output region nicknames.
- employeeMin/employeeMax: integer headcount bounds from the ICP (use 0 and 10000 if not specified)
- Focus on commercial, government, mission-critical, education, and multifamily construction sectors`,
      },
    ],
  });

  const text =
    message.content[0].type === "text" ? message.content[0].text.trim() : "{}";
  // Strip markdown fences if present
  const cleanedText = text.replace(/^```(json)?\s*|\s*```$/g, "");
  return JSON.parse(cleanedText) as ICPFilters;
}
