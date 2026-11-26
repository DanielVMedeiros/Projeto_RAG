import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { afterEach, describe, expect, it } from "vitest";
import { App } from "./App";
import { API_URL } from "./api/cliente";
import { servidor } from "./mocks/servidor";

function abrir(caminho: string) {
  window.history.pushState({}, "", caminho);
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>,
  );
}

describe("App contra o mock do contrato", () => {
  afterEach(() => {
    window.history.pushState({}, "", "/");
  });

  it("R01.1 abre uma URL com parâmetros, executa a busca e preenche os controles", async () => {
    abrir("/?q=merenda&tipo=licitacao");
    expect(await screen.findByRole("heading", { name: "1 ato encontrado" })).toBeInTheDocument();
    expect(screen.getByText("para “merenda”")).toBeInTheDocument();
    expect(screen.getByRole("searchbox")).toHaveValue("merenda");
    expect(screen.getByRole("button", { name: "Licitação" })).toHaveAttribute("aria-pressed", "true");
  });

  it("R01.1 filtros mudam a URL e a busca", async () => {
    abrir("/?q=merenda");
    await screen.findByRole("heading", { name: "3 atos encontrados" });
    fireEvent.click(screen.getByRole("button", { name: "Contrato" }));
    expect(await screen.findByRole("heading", { name: "1 ato encontrado" })).toBeInTheDocument();
    expect(window.location.search).toBe("?q=merenda&tipo=contrato");
  });

  it("R01.9 sem resultados sugere remover filtros e reformular", async () => {
    abrir("/?q=inexistente&tipo=decreto");
    expect(await screen.findByText("Nenhum ato encontrado para “inexistente”")).toBeInTheDocument();
    expect(screen.getByText(/Remova um dos filtros/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Limpar filtros" }));
    await waitFor(() => {
      expect(window.location.search).toBe("?q=inexistente");
    });
  });

  it("R01.9 erro 429 pede para aguardar o Retry-After", async () => {
    abrir("/?q=erro429");
    const alerta = await screen.findByRole("alert");
    expect(alerta).toHaveTextContent("liberada em 30 s");
    expect(within(alerta).getByRole("button", { name: /Tentar de novo em/ })).toBeDisabled();
  });

  it("R01.9 erro de rede oferece tentar de novo", async () => {
    servidor.use(http.get(`${API_URL}/search`, () => HttpResponse.error()));
    abrir("/?q=merenda");
    const alerta = await screen.findByRole("alert");
    expect(alerta).toHaveTextContent("Sem conexão com a API");
    expect(within(alerta).getByRole("button", { name: "Tentar de novo" })).toBeInTheDocument();
  });

  it("R01.8 o modo avançado mostra a latência por estágio", async () => {
    abrir("/?q=merenda&modo=bm25");
    expect(await screen.findByText(/Latência por estágio/)).toBeInTheDocument();
    const painel = screen.getByRole("region", { name: "Como esta busca foi feita" });
    expect(within(painel).getByRole("button", { name: "BM25" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Modo avançado" })).toHaveAttribute("aria-expanded", "true");
  });

  it("R01.10 a tela de ato mostra texto, campos, edição e o PDF na página certa", async () => {
    abrir("/ato/3f9a1c0b7d2e4a61");
    expect(await screen.findByRole("heading", { level: 1 })).toHaveTextContent("PREGÃO ELETRÔNICO");
    expect(screen.getByText(/aquisição de gêneros alimentícios/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Campos extraídos" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /PDF original/ }).getAttribute("href")).toMatch(/#page=4$/);
  });

  it("R01.10 ato inexistente mostra erro útil", async () => {
    abrir("/ato/nao-existe");
    expect(await screen.findByRole("alert")).toHaveTextContent("Não encontrado");
  });

  it("R01.11 a tela de alertas lista os temas, o canal e os atos recentes", async () => {
    abrir("/alertas");
    expect(await screen.findByRole("heading", { name: "Merenda escolar" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Entrar no canal/ })).toHaveAttribute(
      "href",
      "https://t.me/exemplo_canal_merenda",
    );
    expect(screen.getByText("Canal ainda não criado.")).toBeInTheDocument();
  });

  it("R01.12 a tela de avaliação mostra tabela com IC, gráfico e a nota de metodologia", async () => {
    abrir("/avaliacao");
    const tabela = await screen.findByRole("table");
    expect(within(tabela).getByText("[0,40–0,60]")).toBeInTheDocument();
    expect(screen.getByText(/recall@10 por configuração/)).toBeInTheDocument();
    expect(screen.getByText("parcialmente sintético")).toBeInTheDocument();
  });

  it("R01.2 chama GET /health ao carregar", async () => {
    let chamadas = 0;
    servidor.use(
      http.get(`${API_URL}/health`, () => {
        chamadas += 1;
        return HttpResponse.json({
          status: "ok",
          indice_versao: "x",
          indice_gerado_em: "2026-01-01T00:00:00Z",
          n_atos: 0,
          modelos: {},
        });
      }),
    );
    abrir("/alertas");
    await waitFor(() => {
      expect(chamadas).toBe(1);
    });
  });
});
