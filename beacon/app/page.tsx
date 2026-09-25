"use client";

import { useRef, useState } from "react";
import { searchOutcome } from "@/lib/nps-context";
import type { Contact, ProspectResponse, ProspectResult } from "@/types";

const NPS_DELAY_MS = 8000;

export default function Home() {
  const [prompt, setPrompt] = useState("");
  const [loading, setLoading] = useState(false);
  const [response, setResponse] = useState<ProspectResponse | null>(null);
  const npsTimer = useRef<number | null>(null);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!prompt.trim() || loading) return;

    setLoading(true);
    setResponse(null);
    // A newer search replaces any survey still waiting from an earlier one.
    if (npsTimer.current !== null) window.clearTimeout(npsTimer.current);
    npsTimer.current = null;

    try {
      const res = await fetch("/api/prospect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt }),
      });
      const data: ProspectResponse = await res.json();
      setResponse(data);
      // Tell the NPS widget what this search returned, then ask once they've seen it.
      const context = searchOutcome(data, prompt);
      if (context) {
        window.BeaconNPS?.setContext?.(context); // ?. : an older cached widget may lack it
        npsTimer.current = window.setTimeout(() => window.BeaconNPS?.show(), NPS_DELAY_MS);
      }
    } catch {
      setResponse({ results: [], error: "Network error — please try again." });
    } finally {
      setLoading(false);
    }
  }

  const results = response?.results ?? [];

  return (
    <main className="max-w-2xl mx-auto px-5 py-12 sm:py-16">
      {/* Hero */}
      <header className="mb-10">
        <h1 className="font-serif text-5xl sm:text-6xl tracking-tight mb-3">
          Beacon
        </h1>
        <p className="text-neutral-500 text-base sm:text-lg leading-relaxed max-w-md">
          Describe your ideal client.{" "}
          <span className="font-serif italic text-neutral-700">
            Find who&rsquo;s hiring
          </span>{" "}
          — and who to call.
        </p>
      </header>

      {/* Search */}
      <form
        onSubmit={handleSearch}
        className="bg-white border border-neutral-200 rounded-2xl shadow-sm focus-within:border-neutral-400 transition-colors mb-10"
      >
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder='e.g. "MEP subcontractors in Northern Virginia, 50-300 employees" or "aerospace & defense firms in Huntsville" or "civil engineering companies in Atlanta"'
          className="w-full bg-transparent px-5 pt-5 pb-2 text-[15px] leading-relaxed placeholder-neutral-400 resize-none focus:outline-none"
          rows={3}
        />
        <div className="flex items-center justify-between px-5 pb-4">
          <span className="text-xs text-neutral-400 hidden sm:block">
            Plain English works best
          </span>
          <button
            type="submit"
            disabled={loading || !prompt.trim()}
            className="bg-neutral-900 hover:bg-neutral-700 disabled:bg-neutral-200 disabled:text-neutral-400 text-white text-sm font-medium px-6 py-2.5 rounded-full transition-colors w-full sm:w-auto"
          >
            {loading ? "Searching…" : "Find prospects"}
          </button>
        </div>
      </form>

      {/* Loading */}
      {loading && (
        <div className="text-center py-16">
          <div className="inline-block w-7 h-7 border-2 border-neutral-300 border-t-neutral-900 rounded-full animate-spin mb-5" />
          <p className="text-neutral-500 text-sm">
            Parsing your profile · scanning job boards · matching contacts
          </p>
          <p className="text-neutral-400 text-xs mt-1.5">
            This usually takes about 30 seconds
          </p>
        </div>
      )}

      {/* Error */}
      {response?.error && (
        <div className="bg-white border border-red-200 rounded-xl px-5 py-4 text-red-700 text-sm mb-8 card-enter">
          {response.error}
        </div>
      )}

      {/* Empty */}
      {response && !response.error && results.length === 0 && (
        <div className="text-center py-16 card-enter">
          <p className="text-neutral-700 text-sm font-medium mb-1">
            No matching companies found
          </p>
          <p className="text-neutral-400 text-sm">
            Try broader keywords or a different location.
          </p>
        </div>
      )}

      {/* Results */}
      {results.length > 0 && (
        <>
          <p className="text-xs uppercase tracking-widest text-neutral-400 mb-5">
            {results.length} {results.length === 1 ? "company" : "companies"}{" "}
            hiring now
          </p>
          <div className="space-y-4">
            {results.map((result, i) => (
              <ResultCard
                key={result.jobPosting.id}
                result={result}
                delay={i * 70}
              />
            ))}
          </div>
        </>
      )}
    </main>
  );
}

function ResultCard({
  result,
  delay,
}: {
  result: ProspectResult;
  delay: number;
}) {
  return (
    <article
      className="bg-white border border-neutral-200 rounded-2xl p-6 shadow-sm hover:shadow-md hover:border-neutral-300 transition-all card-enter"
      style={{ animationDelay: `${delay}ms` }}
    >
      {/* Company + signal */}
      <div className="flex items-start justify-between gap-3 mb-1.5">
        <h2 className="font-semibold text-lg leading-snug">{result.company}</h2>
        <span className="flex items-center gap-1.5 shrink-0 mt-1">
          <span className="signal-dot w-1.5 h-1.5 rounded-full bg-emerald-500" />
          <span className="text-[11px] font-medium text-emerald-700 uppercase tracking-wide">
            Hiring
          </span>
        </span>
      </div>

      {/* Posting + chips */}
      <a
        href={result.jobPosting.url}
        target="_blank"
        rel="noopener noreferrer"
        className="text-sm text-neutral-600 hover:text-neutral-900 hover:underline underline-offset-2 transition-colors"
      >
        {result.jobPosting.title} ↗
      </a>
      <div className="flex flex-wrap gap-1.5 mt-3">
        <span className="text-xs bg-neutral-100 text-neutral-600 rounded-full px-2.5 py-1">
          {result.jobPosting.location}
        </span>
        <span className="text-xs bg-neutral-100 text-neutral-600 rounded-full px-2.5 py-1">
          Active posting
        </span>
      </div>

      {/* Contacts */}
      <div className="mt-5 pt-4 border-t border-neutral-100">
        {result.contacts.length === 0 ? (
          <p className="text-neutral-400 text-sm font-serif italic">
            No leadership contacts in directory yet
          </p>
        ) : (
          <div className="space-y-4">
            {result.contacts.map((contact, i) => (
              <ContactRow key={i} contact={contact} />
            ))}
          </div>
        )}
      </div>
    </article>
  );
}

function ContactRow({ contact }: { contact: Contact }) {
  const initials = contact.name
    .split(" ")
    .map((w) => w[0])
    .filter(Boolean)
    .slice(0, 2)
    .join("")
    .toUpperCase();

  return (
    <div className="flex items-start gap-3">
      <div className="w-9 h-9 rounded-full bg-neutral-100 text-neutral-600 text-xs font-semibold flex items-center justify-center shrink-0">
        {initials}
      </div>
      <div className="min-w-0">
        <p className="font-medium text-sm leading-tight">{contact.name}</p>
        <p className="text-neutral-500 text-xs mt-0.5">{contact.title}</p>
        <div className="flex flex-wrap gap-x-4 gap-y-1 mt-1.5">
          {contact.email && (
            <a
              href={`mailto:${contact.email}`}
              className="text-xs text-neutral-900 underline underline-offset-2 decoration-neutral-300 hover:decoration-neutral-900 transition-colors break-all"
            >
              {contact.email}
            </a>
          )}
          {contact.phone && (
            <a
              href={`tel:${contact.phone}`}
              className="text-xs text-neutral-900 underline underline-offset-2 decoration-neutral-300 hover:decoration-neutral-900 transition-colors"
            >
              {contact.phone}
            </a>
          )}
        </div>
      </div>
    </div>
  );
}
