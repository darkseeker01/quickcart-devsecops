import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, mirror the nginx routing so the same relative /api/* paths work.
const target = (port: number) => ({
  target: `http://localhost:${port}`,
  changeOrigin: true,
});

export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: {
      "/api/users": { ...target(8001), rewrite: (p: string) => p.replace(/^\/api\/users/, "") },
      "/api/products": { ...target(8002), rewrite: (p: string) => p.replace(/^\/api\/products/, "") },
      "/api/orders": { ...target(8003), rewrite: (p: string) => p.replace(/^\/api\/orders/, "") },
      "/api/payments": { ...target(8004), rewrite: (p: string) => p.replace(/^\/api\/payments/, "") },
      "/api/notifications": { ...target(8005), rewrite: (p: string) => p.replace(/^\/api\/notifications/, "") },
    },
  },
});
