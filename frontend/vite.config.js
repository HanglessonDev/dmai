import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

// O FastAPI serve `dist/` em produção; em dev o Vite faz proxy para o backend.
export default defineConfig({
  plugins: [svelte()],
  build: {
    outDir: "dist",
    emptyOutDir: true,
    sourcemap: true,
  },
  server: {
    port: 5173,
    proxy: {
      "/api": { target: "http://127.0.0.1:8000", changeOrigin: true },
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
