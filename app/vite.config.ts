import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Tauri expects a fixed dev port and exposes the frontend through the local
// WebView2 WebView; the Rust shell communicates with the Python sidecar.
export default defineConfig({
  plugins: [react()],
  clearScreen: false,
  server: {
    port: 1420,
    strictPort: true,
    watch: {
      ignore: ["**/src-tauri/target/**", "**/node_modules/**"],
    },
  },
  build: {
    target: "es2020",
  },
});
