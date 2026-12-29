import { readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const outIndex = fileURLToPath(new URL("./dist-ipa/index.html", import.meta.url));
const nestedIndex = fileURLToPath(new URL("./dist-ipa/ipa/index.html", import.meta.url));

/** Static bundle for the iOS shell. The preview app stays on TanStack Start. */
export default defineConfig({
  base: "./",
  plugins: [
    tailwindcss(),
    react(),
    {
      name: "ipa-index-at-root",
      apply: "build",
      closeBundle() {
        const html = readFileSync(nestedIndex, "utf8").replaceAll("../assets/", "./assets/");
        writeFileSync(outIndex, html);
        rmSync(nestedIndex);
      },
    },
  ],
  resolve: {
    alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
  },
  build: {
    outDir: "dist-ipa",
    emptyOutDir: true,
    rollupOptions: { input: "ipa/index.html" },
  },
});
