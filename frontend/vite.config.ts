import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// PAGES_BASE is set by the GitHub Pages workflow so assets resolve under /<repo>/.
export default defineConfig({
  base: process.env.PAGES_BASE ?? "/",
  plugins: [react()],
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
  test: { environment: "node" },
});
