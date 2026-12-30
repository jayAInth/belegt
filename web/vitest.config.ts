import { defineConfig } from "vitest/config";

const at = (path: string) => new URL(path, import.meta.url).pathname;

export default defineConfig({
  test: { include: ["tests/*.test.ts"] },
  resolve: { alias: { "@shared": at("../src/belegt/shared"), "@": at("./src"), "server-only": at("./tests/empty.ts") } },
});
