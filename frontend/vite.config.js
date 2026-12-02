import { defineConfig } from "vite";
import { nodePolyfills } from "vite-plugin-node-polyfills";

export default defineConfig({
  base: "./",
  plugins: [
    // ketcher-core / ketcher-standalone use Node builtins (events, util, ...)
    // that must be polyfilled for the browser.
    nodePolyfills({ include: ["events", "util", "process", "buffer", "path", "stream"] }),
  ],
  build: {
    outDir: "dist",
    target: "es2020",
    chunkSizeWarningLimit: 30000,
  },
  optimizeDeps: {
    exclude: ["ketcher-react", "ketcher-standalone", "ketcher-core"],
  },
});
