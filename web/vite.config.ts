import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";

// base "./" so the built site works from any folder (GitHub Pages project URL, previews).
export default defineConfig({
  base: "./",
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  build: {
    outDir: "dist",
    chunkSizeWarningLimit: 900,
    // Fonts stay as files: the page's security policy (font-src 'self') blocks inlined data: fonts.
    assetsInlineLimit: (file: string) => (file.endsWith(".woff2") ? false : undefined),
    rollupOptions: {
      output: {
        // Vendor groups by priority. Recharts and its helpers stay in "charts", which only the
        // day pages and the history charts load, so the home page doesn't download it up front.
        advancedChunks: {
          groups: [
            { name: "react", test: /node_modules[\\/](react|react-dom|scheduler|react-router|react-router-dom|use-sync-external-store)[\\/]/, priority: 30 },
            { name: "motion", test: /node_modules[\\/](motion|framer-motion|motion-dom|motion-utils)[\\/]/, priority: 20 },
            { name: "charts", test: /node_modules[\\/](recharts|d3-[^\\/]+|victory-vendor|internmap|decimal\.js-light|redux|redux-thunk|@reduxjs|reselect|immer|react-redux|react-is|es-toolkit|eventemitter3|tiny-invariant)[\\/]/, priority: 10 },
          ],
        },
      },
    },
  },
});
