import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  server: {
    host: true,
    allowedHosts: [".replit.dev", ".repl.co"],
  },
  preview: {
    host: true,
    allowedHosts: [".replit.dev", ".repl.co"],
  },
  test: {
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
