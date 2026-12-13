import { defineConfig } from "@playwright/test";

// Tests unitaires (sans navigateur ni serveur) : fichiers lib/*.test.ts.
export default defineConfig({ testDir: "./lib", testMatch: "*.test.ts", reporter: "list" });
