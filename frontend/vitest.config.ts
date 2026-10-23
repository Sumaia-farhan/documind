import { defineConfig } from "vitest/config";

// Unit tests only; the Playwright suite in e2e/ runs separately against a live stack.
export default defineConfig({ test: { include: ["tests/**/*.test.ts"] } });
