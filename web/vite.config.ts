import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// Minimal Node typing for this config file (the app tsconfig has no
// @types/node and we are not adding dependencies): we only read one
// environment variable.
declare const process: { env: Record<string, string | undefined> };

// C2 Q1+Q2 answered (Kayden): the dashboard talks to the API through the Vite
// dev/preview proxy so dev and prod both use plain /api/... paths (same-site,
// no CORS, no client.ts change). The server address lives ONLY here, in the
// SPROUT_API_TARGET environment variable — never in app code. Live server
// https://sprout.<domain> until 18 Dec, then https://test.sprout.<domain>
// (hostname not recorded in the repo yet; Kayden will post it).
// With SPROUT_API_TARGET unset (or VITE_USE_MOCKS not "0") the app runs on
// mock data and no proxy is added.
const apiTarget = process.env.SPROUT_API_TARGET;
const apiProxy = apiTarget ? { "/api": { target: apiTarget, changeOrigin: true } } : undefined;

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    allowedHosts: [".replit.dev", ".repl.co"],
    proxy: apiProxy,
  },
  preview: {
    host: true,
    allowedHosts: [".replit.dev", ".repl.co"],
    proxy: apiProxy,
  },
  test: {
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
