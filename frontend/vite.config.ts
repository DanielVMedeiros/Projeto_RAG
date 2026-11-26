/// <reference types="vitest/config" />
import { fileURLToPath } from "node:url";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const raizWeb = fileURLToPath(new URL(".", import.meta.url));
// Os mocks importam os exemplos do contrato, que ficam fora de frontend/ (R00.6).
const exemplosContrato = fileURLToPath(new URL("../contract/exemplos", import.meta.url));

export default defineConfig({
  plugins: [react()],
  server: {
    fs: {
      allow: [raizWeb, exemplosContrato],
    },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/testes/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}"],
    // Processa CSS nos testes: a regra de cores (R01.20) lê os CSS Modules como texto.
    css: { include: /.+/ },
    env: {
      VITE_API_URL: "http://api.teste",
    },
  },
});
