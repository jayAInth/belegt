import path from "node:path";
import type { NextConfig } from "next";

const config: NextConfig = {
  // Prompts, rules and saved results live beside this folder and are read at build time.
  turbopack: { root: path.join(import.meta.dirname, "..") },
  experimental: { globalNotFound: true },
  poweredByHeader: false,
  agentRules: false,
  headers: async () => [
    {
      source: "/:path*",
      headers: [
        { key: "Content-Security-Policy", value: "base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'" },
        { key: "X-Content-Type-Options", value: "nosniff" },
        { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
      ],
    },
  ],
  // Addresses of the earlier static site.
  redirects: async () => [
    { source: "/comparison", destination: "/en/how-it-works#comparison", permanent: false },
    { source: "/reports/:topic", destination: "/en/examples/study-:topic", permanent: false },
  ],
};

export default config;
