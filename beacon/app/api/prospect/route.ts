import { NextRequest, NextResponse } from "next/server";
import { parseICP } from "@/lib/claude";
import { searchJobs } from "@/lib/adzuna";
import { findLeadership } from "@/lib/pdl";
import type { ProspectResponse } from "@/types";

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    const prompt: string = (body.prompt ?? "").trim();

    if (!prompt) {
      return NextResponse.json(
        { results: [], error: "Prompt is required" },
        { status: 400 }
      );
    }

    // Step 1: Parse ICP with Claude
    let filters;
    try {
      filters = await parseICP(prompt);
    } catch (err) {
      console.error("Claude parse error:", err);
      return NextResponse.json(
        { results: [], error: "Failed to parse your ICP description. Please try again." },
        { status: 502 }
      );
    }

    // Step 2: Search Adzuna for job postings (hiring signal)
    let jobPostings;
    try {
      jobPostings = await searchJobs(filters);
    } catch (err) {
      console.error("Adzuna error:", err);
      return NextResponse.json(
        { results: [], error: "Job search failed. Please try again." },
        { status: 502 }
      );
    }

    const parsed = { industry: filters.industry, location: filters.location };

    if (jobPostings.length === 0) {
      return NextResponse.json({ results: [], error: null, filters: parsed });
    }

    // Step 3: Look up leadership contacts for each company in parallel
    // PDL errors per-company are caught individually — one bad lookup won't kill the response
    const results = await Promise.all(
      jobPostings.map(async (posting) => {
        const contacts = await findLeadership(posting.company, filters.titleKeywords).catch(() => []);
        return {
          company: posting.company,
          jobPosting: posting,
          contacts,
        };
      })
    );

    const response: ProspectResponse = { results, error: null, filters: parsed };
    return NextResponse.json(response);
  } catch (err) {
    console.error("Prospect orchestrator error:", err);
    return NextResponse.json(
      { results: [], error: "An unexpected error occurred." },
      { status: 500 }
    );
  }
}
