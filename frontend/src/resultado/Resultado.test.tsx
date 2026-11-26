import { render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { describe, expect, it } from "vitest";
import { exemplos } from "../mocks/handlers";
import { CamposExtraidos } from "./CamposExtraidos";
import { Resultado } from "./Resultado";
import fonteResultado from "./Resultado.tsx?raw";

const [licitacao, contrato] = exemplos.respostaBusca.resultados;

function renderizar(item = licitacao) {
  if (!item) throw new Error("exemplo ausente");
  return render(
    <MemoryRouter>
      <ol>
        <Resultado.Raiz>
          <Resultado.Meta tipo={item.tipo} municipio={item.municipio} data={item.data} />
          <Resultado.Titulo atoId={item.ato_id} titulo={item.titulo} />
          <Resultado.Snippet trechos={item.snippet} />
          <Resultado.Campos campos={item.campos} />
          <Resultado.Scores scores={item.scores} />
          <Resultado.Links atoId={item.ato_id} urlPdf={item.url_pdf} pagina={item.pagina_inicio} />
        </Resultado.Raiz>
      </ol>
    </MemoryRouter>,
  );
}

describe("Resultado", () => {
  it("R01.4 mostra tipo, município, UF, data, título e link do PDF em nova aba", () => {
    renderizar();
    expect(screen.getByText("Licitação")).toBeInTheDocument();
    expect(screen.getByText("Natal – RN")).toBeInTheDocument();
    expect(screen.getByText("10 mar. 2026")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /PREGÃO ELETRÔNICO/ })).toHaveAttribute(
      "href",
      "/ato/3f9a1c0b7d2e4a61",
    );
    const pdf = screen.getByRole("link", { name: /PDF original/ });
    expect(pdf).toHaveAttribute("target", "_blank");
    expect(pdf).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("R01.5 destaca o snippet com elementos React, sem HTML cru", () => {
    const { container } = renderizar();
    expect(within(container).getByText("merenda escolar").tagName).toBe("MARK");
    expect(fonteResultado).not.toContain("dangerouslySetInnerHTML");
  });

  it("R01.4 R01.6 mostra os campos pertinentes ao tipo, com moeda formatada", () => {
    renderizar();
    expect(screen.getByText("Pregão eletrônico")).toBeInTheDocument();
    expect(screen.getByText(/R\$\s1\.250\.000,00/)).toBeInTheDocument();
    renderizar(contrato);
    expect(screen.getByText("Empresa Exemplo de Alimentos Ltda")).toBeInTheDocument();
  });

  it("R01.8 R01.21 mostra a posição em cada retriever, sempre com rótulo em texto", () => {
    renderizar();
    expect(screen.getByText(/BM25/)).toHaveTextContent("BM25 #1");
    expect(screen.getByText(/Vetorial/)).toHaveTextContent("Vetorial #3");
    expect(screen.getByText(/RRF/)).toHaveTextContent("RRF 0,0323");
  });

  it("CamposExtraidos escolhe o componente pelo tipo", () => {
    if (!contrato?.campos) throw new Error("exemplo ausente");
    render(<CamposExtraidos campos={contrato.campos} />);
    expect(screen.getByText("Contratada")).toBeInTheDocument();
    expect(screen.getByText("11.222.333/0001-81")).toBeInTheDocument();
  });
});
