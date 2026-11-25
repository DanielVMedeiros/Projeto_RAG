import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import saude from "../../contract/exemplos/saude.json";
import { App } from "./App";

describe("App", () => {
  // R00.6: o front roda contra o mock MSW servido só pelos exemplos de contract/exemplos/.
  it("R00.6 mostra o status do /health vindo do exemplo do contrato", async () => {
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>,
    );

    expect(await screen.findByText(new RegExp(`API: ${saude.status}`))).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent(saude.indice_versao);
  });
});
