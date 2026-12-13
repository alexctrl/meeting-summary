import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev mode (`python launch.py --dev`) the backend port is passed via BACKEND_PORT.
const backend = `http://127.0.0.1:${process.env.BACKEND_PORT ?? "8765"}`;

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    proxy: { "/api": { target: backend, changeOrigin: false } },
  },
});
