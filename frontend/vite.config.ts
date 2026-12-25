import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  // In development the API runs separately on port 8000.
  server: { proxy: { "/api": "http://localhost:8000" } },
});
