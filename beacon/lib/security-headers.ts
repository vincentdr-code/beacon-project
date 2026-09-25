// Response headers for every Beacon page. Pure so it can be unit-tested.
// Only the NPS demo console (NPS_ORIGIN) may frame Beacon; everything else is blocked.

const ORIGIN_RE = /^https?:\/\/[A-Za-z0-9.-]+(:\d{1,5})?$/;

export interface Header {
  key: string;
  value: string;
}

export function securityHeaders(npsOrigin: string | undefined): Header[] {
  const origin = (npsOrigin ?? "").trim().replace(/\/+$/, "");
  const ancestors = ORIGIN_RE.test(origin) ? `'self' ${origin}` : "'self'";
  return [
    { key: "Content-Security-Policy", value: `frame-ancestors ${ancestors}` },
    { key: "Strict-Transport-Security", value: "max-age=31536000; includeSubDomains" },
    { key: "X-Content-Type-Options", value: "nosniff" },
    { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  ];
}
