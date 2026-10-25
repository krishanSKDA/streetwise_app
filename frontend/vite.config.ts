import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In dev, API calls go to the backend Worker (`wrangler dev` on port 8787).
// In production the same Worker serves this build, so /api is same-origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8787",
    },
  },
});
