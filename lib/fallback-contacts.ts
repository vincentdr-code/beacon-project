import type { Contact } from "@/types";

// Real leadership contacts sourced from ZoomInfo (accuracy 88-99) on 2026-07-24.
// Served when the live PDL lookup returns nothing (e.g. trial quota exhausted).
// Name + title only — email/phone intentionally omitted rather than fabricated.
const FALLBACK: Record<string, Contact[]> = {
  "hitt contracting": [
    { name: "Gail Suson", title: "VP, Preconstruction Services" },
    { name: "Gary Stewart", title: "VP, Business Development" },
    { name: "Jackie Ryan", title: "Director, Business Development" },
  ],
  kiewit: [
    { name: "Glenn Higgins", title: "Senior VP, Business Development" },
    { name: "Gerardo Leclair", title: "VP, Business Development" },
    { name: "John Aherne", title: "VP, Business Development" },
  ],
  "black & veatch": [
    { name: "Patrick Gallen", title: "Associate VP & Business Development Leader" },
    { name: "Allan Gilson", title: "Associate VP & Discipline Chief Engineer" },
  ],
  stantec: [{ name: "Anna Kozicky", title: "Director, Business Development" }],
  "emcor group": [
    { name: "Jeff Margolis", title: "VP, Preconstruction Services" },
    { name: "Chikezie Nzewi", title: "Director, Energy Engineering" },
  ],
  "coakley & williams construction": [
    { name: "Corey Murphy", title: "Director, Preconstruction" },
  ],
  "turner & townsend": [
    { name: "Charlotte Nichols", title: "Director, MEP Cost Management" },
    { name: "Paul Piotrowski", title: "Business Development Director" },
  ],
  "kci technologies": [
    { name: "George Peck", title: "VP & Regional Practice Leader, MEP" },
    { name: "Karim Hemraj", title: "Director, Business Development" },
    { name: "Nadia Pimentel", title: "VP, Clean Energy Engineering" },
  ],
  skanska: [
    { name: "Curt Burks", title: "Senior VP, Preconstruction Services" },
    { name: "Shannan Plogsted", title: "VP, Preconstruction" },
    { name: "Abdul Chahim", title: "Director, Structural Preconstruction" },
  ],
  eya: [
    { name: "Robin Bettarel", title: "Head of Multifamily Land Acquisition & Development" },
    { name: "Genevieve Jordan", title: "Director, Engineering" },
  ],
  "turner construction": [
    { name: "Nidal Sawalha", title: "MEP Director" },
    { name: "Diane Schless", title: "Director, Business Development" },
  ],
  "dpr construction": [
    { name: "Barbara Lambing", title: "Director, Business Development" },
    { name: "Kristina Davis", title: "Director, Business Development" },
  ],
};

export function getFallbackContacts(companyName: string): Contact[] | undefined {
  const norm = companyName.toLowerCase().trim();
  for (const [key, contacts] of Object.entries(FALLBACK)) {
    if (norm.includes(key) || key.includes(norm)) return contacts;
  }
  return undefined;
}
