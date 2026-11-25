import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./estilos/tokens.css";
import "./estilos/global.css";

const queryClient = new QueryClient();

async function ligarMock(): Promise<void> {
  if (!import.meta.env.DEV || import.meta.env.VITE_API_MOCK !== "true") return;
  // Import dinâmico: o MSW e os exemplos ficam fora do bundle de produção.
  const { worker } = await import("./mocks/navegador");
  await worker.start({ onUnhandledFrame: "bypass" });
}

const raiz = document.getElementById("root");
if (!raiz) throw new Error("Elemento #root não encontrado");

void ligarMock().then(() => {
  createRoot(raiz).render(
    <StrictMode>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </StrictMode>,
  );
});
