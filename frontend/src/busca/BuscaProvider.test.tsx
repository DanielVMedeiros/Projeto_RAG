import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { DEBOUNCE_MS, MemoriaBuscaProvider, useBusca } from "./BuscaProvider";
import { FormBusca } from "./FormBusca";

function Form() {
  return <FormBusca avancado={false} aoAlternarAvancado={() => undefined} />;
}

function comConsultas(children: ReactNode) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>;
}

function Espiao() {
  const { estado, meta } = useBusca();
  return (
    <output data-testid="estado">
      {JSON.stringify({ q: estado.q, tipos: estado.tipos, pendente: meta.debounceAtivo })}
    </output>
  );
}

function Botoes() {
  const { acoes } = useBusca();
  return (
    <>
      <button
        type="button"
        onClick={() => {
          acoes.alternarTipo("licitacao");
          acoes.alternarTipo("contrato");
        }}
      >
        dois tipos
      </button>
      <button type="button" onClick={acoes.limparFiltros}>
        limpar
      </button>
    </>
  );
}

const lido = () => JSON.parse(screen.getByTestId("estado").textContent) as Record<string, unknown>;

describe("BuscaProvider", () => {
  afterEach(() => {
    vi.useRealTimers();
  });

  it("R01.7 aplica a consulta só depois de 300 ms sem digitar", () => {
    vi.useFakeTimers();
    render(
      comConsultas(
      <MemoriaBuscaProvider>
        <Form />
        <Espiao />
      </MemoriaBuscaProvider>,
      ),
    );
    const campo = screen.getByRole("searchbox");
    fireEvent.change(campo, { target: { value: "mer" } });
    act(() => {
      vi.advanceTimersByTime(DEBOUNCE_MS - 50);
    });
    fireEvent.change(campo, { target: { value: "merenda" } });
    expect(lido()).toMatchObject({ q: "", pendente: true });
    act(() => {
      vi.advanceTimersByTime(DEBOUNCE_MS - 1);
    });
    expect(lido()).toMatchObject({ q: "" });
    act(() => {
      vi.advanceTimersByTime(1);
    });
    expect(lido()).toMatchObject({ q: "merenda", pendente: false });
  });

  it("R01.7 Enter envia na hora, sem esperar o debounce", () => {
    render(
      comConsultas(
      <MemoriaBuscaProvider>
        <Form />
        <Espiao />
      </MemoriaBuscaProvider>,
      ),
    );
    const campo = screen.getByRole("searchbox");
    fireEvent.change(campo, { target: { value: "contrato" } });
    fireEvent.submit(campo);
    expect(lido()).toMatchObject({ q: "contrato", pendente: false });
  });

  it("R01.1 ações seguidas não perdem estado e limparFiltros zera os filtros", () => {
    render(
      <MemoriaBuscaProvider>
        <Botoes />
        <Espiao />
      </MemoriaBuscaProvider>,
    );
    fireEvent.click(screen.getByText("dois tipos"));
    expect(lido()).toMatchObject({ tipos: ["licitacao", "contrato"] });
    fireEvent.click(screen.getByText("limpar"));
    expect(lido()).toMatchObject({ tipos: [] });
  });
});
