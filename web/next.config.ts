import path from "node:path";
import type { NextConfig } from "next";

const config: NextConfig = {
  output: "export",
  trailingSlash: true,
  // Reports are read from ../evals at build time.
  turbopack: { root: path.join(import.meta.dirname, "..") },
};

export default config;
