// Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// dev: `npm run dev` on :5203, API proxied to the Python backend on :8795
// (InSAR Studio 5173/8765, psfest 5183/8775, so both can run at once)
// build: output goes into the Python package so `irx serve` serves it
export default defineConfig({
  plugins: [react()],
  worker: { format: "es" },
  server: { port: 5203, strictPort: true, proxy: { "/api": { target: "http://127.0.0.1:8795", ws: true } } },
  build: { outDir: "../irx/ui/static", emptyOutDir: true, chunkSizeWarningLimit: 6000 },
});
