import type { NextConfig } from "next";
import { securityHeaders } from "./lib/security-headers";

const nextConfig: NextConfig = {
  async headers() {
    // NPS_ORIGIN (e.g. https://nps-production-3724.up.railway.app) lets the NPS demo console frame Beacon.
    return [{ source: "/(.*)", headers: securityHeaders(process.env.NPS_ORIGIN) }];
  },
};

export default nextConfig;
