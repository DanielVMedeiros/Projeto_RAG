import { describe, expect, it } from "vitest";
import { ESTADO_VAZIO, escreverEstado, lerEstado, paraParametrosBusca } from "./estadoUrl";

describe("estado da busca na URL", () => {
  it("R01.1 lê todos os parâmetros", () => {
    const estado = lerEstado(
      new URLSearchParams(
        "q=merenda+escolar&mun=2408102&mun=3304557&tipo=licitacao&tipo=contrato&de=2026-01-01&ate=2026-03-31&modo=bm25&rerank=1",
      ),
    );
    expect(estado).toEqual({
      q: "merenda escolar",
      municipios: ["2408102", "3304557"],
      tipos: ["licitacao", "contrato"],
      de: "2026-01-01",
      ate: "2026-03-31",
      modo: "bm25",
      rerank: true,
    });
  });

  it("R01.1 ignora valores inválidos em vez de propagá-los", () => {
    const estado = lerEstado(
      new URLSearchParams("tipo=inexistente&mun=123&de=ontem&modo=magico&rerank=sim&tipo=portaria"),
    );
    expect(estado).toEqual({ ...ESTADO_VAZIO, tipos: ["portaria"] });
  });

  it("R01.1 ida e volta reproduz a mesma busca, sem padrões na URL", () => {
    const original = new URLSearchParams("q=contrato&tipo=contrato&mun=2408102&modo=vetorial");
    const reescrita = escreverEstado(lerEstado(original));
    expect(lerEstado(reescrita)).toEqual(lerEstado(original));
    expect(escreverEstado(ESTADO_VAZIO).toString()).toBe("");
  });

  it("R01.1 traduz para os parâmetros de GET /search", () => {
    const estado = lerEstado(new URLSearchParams("q=merenda&tipo=licitacao&de=2026-01-01"));
    expect(paraParametrosBusca(estado, true)).toEqual({
      q: "merenda",
      modo: "hibrido",
      rerank: false,
      tipo: ["licitacao"],
      data_inicio: "2026-01-01",
      debug: true,
    });
  });
});
