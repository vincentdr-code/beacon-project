"use client";

import { useState } from "react";
import type { ProspectResponse, ProspectResult } from "@/types";

export default function Home() {
  const [prompt, setPrompt] = useState("");
  const [loading, setLoading] = useState(false);
  const [response, setResponse] = useState<ProspectResponse | null>(null);

  async function handleSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!prompt.trim() || loading) return;

    setLoading(true);
    setResponse(null);

    try {
      const res = await fetch("/api/prospect", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ prompt }),
      });
      const data: ProspectResponse = await res.json();
      setResponse(data);
    } catch {
      setResponse({ results: [], error: "Network error — please try again." });
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="max-w-2xl mx-auto px-4 py-8">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-white mb-1">Beacon</h1>
        <p className="text-slate-400 text-sm">
          Describe your ideal client — find companies hiring now and their decision makers
        </p>
      </div>

      <form onSubmit={handleSearch} className="mb-8">
        <textarea
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          placeholder='e.g. "MEP subcontractors in Northern Virginia doing government, mission-critical, or multifamily preconstruction work, 50-300 employees"'
          className="w-full bg-slate-800 border border-slate-700 rounded-lg px-4 py-3 text-sm text-white placeholder-slate-500 resize-none focus:outline-none focus:border-blue-500 mb-3"
          rows={3}
        />
        <button
          type="submit"
          disabled={loading || !prompt.trim()}
          className="w-full bg-blue-600 hover:bg-blue-500 disabled:bg-slate-700 disabled:text-slate-500 text-white font-medium py-3 rounded-lg transition-colors text-sm"
        >
          {loading ? "Searching…" : "Find Prospects"}
        </button>
      </form>

      {loading && (
        <div className="text-center py-12">
          <div className="inline-block w-8 h-8 border-2 border-blue-500 border-t-transparent rounded-full animate-spin mb-4" />
          <p className="text-slate-400 text-sm">
            Parsing ICP → searching job boards → finding contacts…
          </p>
        </div>
      )}

      {response?.error && (
        <div className="bg-red-950 border border-red-800 rounded-lg px-4 py-3 text-red-300 text-sm mb-6">
          {response.error}
        </div>
      )}

      {response && !response.error && response.results.length === 0 && (
        <div className="text-center py-12 text-slate-400 text-sm">
          No matching companies found. Try broader keywords or a different location.
        </div>
      )}

      {response?.results.map((result) => (
        <ResultCard key={result.jobPosting.id} result={result} />
      ))}
    </main>
  );
}

function ResultCard({ result }: { result: ProspectResult }) {
  return (
    <div className="bg-slate-900 border border-slate-800 rounded-xl p-5 mb-4">
      <div className="mb-3">
        <h2 className="font-semibold text-white text-base">{result.company}</h2>
        <a
          href={result.jobPosting.url}
          target="_blank"
          rel="noopener noreferrer"
          className="text-blue-400 text-xs hover:underline"
        >
          {result.jobPosting.title} · {result.jobPosting.location} ↗
        </a>
      </div>

      <div className="pt-3 border-t border-slate-800">
        {result.contacts.length === 0 ? (
          <p className="text-slate-500 text-xs">No contacts found in directory for this company.</p>
        ) : (
          <div className="space-y-3">
            {result.contacts.map((contact, i) => (
              <div key={i}>
                <p className="font-medium text-slate-200 text-sm">{contact.name}</p>
                <p className="text-slate-400 text-xs">{contact.title}</p>
                {contact.email && (
                  <a
                    href={`mailto:${contact.email}`}
                    className="text-blue-400 text-xs hover:underline block"
                  >
                    {contact.email}
                  </a>
                )}
                {contact.phone && (
                  <p className="text-slate-400 text-xs">{contact.phone}</p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
