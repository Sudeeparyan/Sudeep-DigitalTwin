import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  build: {
    target: "es2022",
    // No manualChunks: a hand-made "r3f" chunk swallowed React, so every page (even /hub) pulled in three.js.
    // The lazy imports in App.tsx already split the world from the hub; the world chunk holds three.js.
    chunkSizeWarningLimit: 1300,
  },
  server: { fs: { allow: ["../.."] } }, // the generated contracts live in packages/world-data
  test: {
    environment: "node",
    include: ["tests/**/*.test.ts", "tests/**/*.spec.ts"],
    alias: {
      "@react-three/fiber": "@react-three/fiber/dist/react-three-fiber.esm.js",
    },
    server: { deps: { inline: ["@react-three/fiber"] } },
  },
});
