import { cloudflare } from "@cloudflare/vite-plugin";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// `vite --mode offline` skips remote bindings (Workers AI), so dev works without a
// Cloudflare login. Triage then falls back to the rules, which is also how the
// fallback is tried by hand.
export default defineConfig(({ mode }) => ({
  plugins: [react(), cloudflare({ remoteBindings: mode !== "offline" })],
}));
