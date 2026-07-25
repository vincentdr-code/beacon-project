const ACRONYMS = new Set([
  "mep", "vp", "svp", "evp", "hvac", "llc", "inc", "usa", "dc", "va", "md",
  "bim", "ceo", "coo", "cfo", "gc", "pe", "hr", "it",
]);

const LOWERCASE_WORDS = new Set(["of", "and", "the", "for", "at", "in", "on", "de"]);

function capitalizeWord(word: string, isFirst: boolean): string {
  const lower = word.toLowerCase();
  if (word.includes("&")) return word.toUpperCase(); // AT&T, S&P
  if (ACRONYMS.has(lower)) return lower.toUpperCase();
  if (!isFirst && LOWERCASE_WORDS.has(lower)) return lower;
  return lower.charAt(0).toUpperCase() + lower.slice(1);
}

export function titleCase(text: string): string {
  return text
    .split(/\s+/)
    .filter(Boolean)
    .map((word, i) =>
      word
        .split("-")
        .map((part, j) => capitalizeWord(part, i === 0 && j === 0))
        .join("-")
    )
    .join(" ");
}

// Mixed-case names are trusted as intentional (e.g. "HITT Contracting", "McKinstry");
// only all-caps or all-lowercase names get normalized.
export function formatCompanyName(name: string): string {
  const hasLower = /[a-z]/.test(name);
  const hasUpper = /[A-Z]/.test(name);
  if (hasLower && hasUpper) return name;
  // Short single-word all-caps names are usually acronym brands (EYA, HITT, IBM)
  if (!hasLower && !name.includes(" ") && name.length <= 5) return name;
  return titleCase(name);
}

// Repairs acronyms that job boards down-case ("Qa Inspector Iv - Mep" -> "QA Inspector IV - MEP")
// without disturbing the rest of the string.
export function fixAcronyms(text: string): string {
  return text.replace(
    /\b(mep|hvac|qa|qc|ii|iii|iv|dot|bim|vp|evp|svp|gc|pe)\b/gi,
    (m) => m.toUpperCase()
  );
}
