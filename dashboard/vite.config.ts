/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: {
    // Dashboard calls the FastAPI backend through /api during development. DESK_API changes the
    // backend address, for when port 8000 is taken.
    proxy: {
      "/api": {
        target: process.env.DESK_API ?? "http://localhost:8000",
        rewrite: (p) => p.replace(/^\/api/, ""),
      },
    },
  },
  test: {
    environment: "jsdom",
  },
});
