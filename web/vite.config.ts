import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Default: the synthetic demo in public/. `--mode grid`: the local bundle built from licensed data.
export default defineConfig(({ mode }) => ({
  base: "./",
  plugins: [react()],
  ...(mode === "grid" ? { publicDir: "public-grid", build: { outDir: "dist-grid" } } : {}),
}));
