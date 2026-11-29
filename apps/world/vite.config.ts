import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  build: {
    target: "es2022",
    chunkSizeWarningLimit: 1200,
    rollupOptions: {
      output: {
        manualChunks: { three: ["three"], r3f: ["@react-three/fiber"], vrm: ["@pixiv/three-vrm"] },
      },
    },
  },
  server: { fs: { allow: ["../.."] } }, // the generated contracts live in packages/world-data
  test: { environment: "node", include: ["tests/**/*.test.ts"] },
});
