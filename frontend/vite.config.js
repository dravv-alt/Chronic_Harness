import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [tailwindcss()],
  resolve: {
    alias: {
      "@": fileURLToPath(new URL("./src", import.meta.url)),
    },
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/api": process.env.API_ORIGIN || "http://127.0.0.1:8000",
    },
  },
  build: {
    rollupOptions: {
      output: {
        manualChunks(id) {
          const normalized = id.replace(/\\/g, "/");
          if (!normalized.includes("/node_modules/")) return;
          if (
            normalized.includes("/node_modules/react/") ||
            normalized.includes("/node_modules/react-dom/") ||
            normalized.includes("/node_modules/scheduler/")
          ) {
            return "react-vendor";
          }
          if (
            normalized.includes("/node_modules/lucide-react/") ||
            normalized.includes("/node_modules/clsx/") ||
            normalized.includes("/node_modules/tailwind-merge/") ||
            normalized.includes("/node_modules/class-variance-authority/") ||
            normalized.includes("/node_modules/@radix-ui/") ||
            normalized.includes("/node_modules/@floating-ui/") ||
            normalized.includes("/node_modules/react-remove-scroll") ||
            normalized.includes("/node_modules/aria-hidden/") ||
            normalized.includes("/node_modules/use-sidecar/") ||
            normalized.includes("/node_modules/use-callback-ref/") ||
            normalized.includes("/node_modules/get-nonce/") ||
            normalized.includes("/node_modules/detect-node-es/")
          ) {
            return "ui-vendor";
          }
          if (
            normalized.includes("/node_modules/recharts/") ||
            normalized.includes("/node_modules/victory-vendor/") ||
            normalized.includes("/node_modules/d3-") ||
            normalized.includes("/node_modules/es-toolkit/") ||
            normalized.includes("/node_modules/decimal.js-light/") ||
            normalized.includes("/node_modules/eventemitter3/") ||
            normalized.includes("/node_modules/tiny-invariant/") ||
            normalized.includes("/node_modules/@reduxjs/") ||
            normalized.includes("/node_modules/react-redux/") ||
            normalized.includes("/node_modules/redux") ||
            normalized.includes("/node_modules/reselect/") ||
            normalized.includes("/node_modules/immer/") ||
            normalized.includes("/node_modules/use-sync-external-store/") ||
            normalized.includes("/node_modules/react-is/")
          ) {
            return "charts-vendor";
          }
        },
      },
    },
  },
});
