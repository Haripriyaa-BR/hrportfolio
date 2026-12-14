import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In `npm run dev` the API is proxied to a locally running FastAPI.
export default defineConfig({
  plugins: [react()],
  build: { sourcemap: false },
  server: { proxy: { "/api": "http://localhost:8000" } },
});
