import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: {
    alias: {
      // next/server's edge-runtime exports are available at this CJS path
      // in the installed Next.js package. Without the alias, Vitest's
      // Node resolver can't find the bare specifier "next/server" in ESM mode.
      "next/server": "next/dist/server/web/exports/index",
    },
  },
  test: {
    environment: "node",
    include: ["tests/**/*.test.ts"],
    globals: false,
  },
});
