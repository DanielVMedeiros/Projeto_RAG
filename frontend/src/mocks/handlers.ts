import { delay, http, HttpResponse } from "msw";
import { API_URL } from "../api/cliente";
import type { components } from "../api/schema";
// Os mocks usam SOMENTE os exemplos de contract/exemplos/, validados contra Pydantic no core (R00.6).
import alertasTemasJson from "../../../contract/exemplos/alertas_temas.json";
import atoDetalheJson from "../../../contract/exemplos/ato_detalhe.json";
import erroApiJson from "../../../contract/exemplos/erro_api.json";
import municipiosJson from "../../../contract/exemplos/municipios.json";
import respostaBuscaJson from "../../../contract/exemplos/resposta_busca.json";
import resumoAvaliacaoJson from "../../../contract/exemplos/resumo_avaliacao.json";
import saudeJson from "../../../contract/exemplos/saude.json";

type Schemas = components["schemas"];

/**
 * Converte um JSON importado no tipo do schema gerado.
 *
 * O TypeScript infere `string` para literais de JSON, então `satisfies` não aceita
 * enums e uniões literais. A garantia de forma vem do teste Pydantic do core (R00.6),
 * que valida estes mesmos arquivos; aqui só se fixa o tipo, sem `any`.
 */
function exemplo<K extends keyof Schemas>(_schema: K, dado: unknown): Schemas[K] {
  return dado as Schemas[K];
}

function lista<K extends keyof Schemas>(schema: K, dado: unknown[]): Schemas[K][] {
  return dado.map((item) => exemplo(schema, item));
}

export const exemplos = {
  respostaBusca: exemplo("RespostaBusca", respostaBuscaJson),
  atoDetalhe: exemplo("AtoDetalhe", atoDetalheJson),
  municipios: lista("MunicipioCobertura", municipiosJson),
  alertasTemas: lista("TemaAlerta", alertasTemasJson),
  resumoAvaliacao: exemplo("ResumoAvaliacao", resumoAvaliacaoJson),
  saude: exemplo("Saude", saudeJson),
  erroApi: exemplo("ErroAPI", erroApiJson),
} as const;

const url = (caminho: string): string => `${API_URL}${caminho}`;

/** Latência simulada só no navegador (modo mock); os testes rodam sem espera. */
const latencia = async (ms = 250): Promise<void> => {
  if (import.meta.env.MODE !== "test") await delay(ms);
};

function semAcento(texto: string): string {
  return texto.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();
}

type Resultado = Schemas["ResultadoItem"];

/**
 * Filtra os resultados de exemplo como a API faria: algum termo da consulta no título
 * ou no snippet, e os filtros de tipo, município e período. Os dados continuam sendo
 * só os de contract/exemplos/.
 */
export function filtrarExemplos(params: URLSearchParams): Resultado[] {
  const termos = semAcento(params.get("q") ?? "")
    .split(/\s+/)
    .filter((t) => t.length > 2);
  const tipos = params.getAll("tipo");
  const municipios = params.getAll("municipio_id");
  const de = params.get("data_inicio");
  const ate = params.get("data_fim");
  return exemplos.respostaBusca.resultados.filter((r) => {
    const texto = semAcento([r.titulo ?? "", ...r.snippet.map((t) => t.texto)].join(" "));
    if (termos.length > 0 && !termos.some((t) => texto.includes(t))) return false;
    if (tipos.length > 0 && !tipos.includes(r.tipo)) return false;
    if (municipios.length > 0 && !municipios.includes(r.municipio.id)) return false;
    if (de && r.data < de) return false;
    if (ate && r.data > ate) return false;
    return true;
  });
}

/**
 * Detalhe de um ato. O exemplo do contrato tem um só ato; para os demais resultados de
 * exemplo, o detalhe é montado a partir do próprio resultado e da edição de exemplo.
 */
function atoDeExemplo(id: string): Schemas["AtoDetalhe"] | null {
  if (id === exemplos.atoDetalhe.ato_id) return exemplos.atoDetalhe;
  const r = exemplos.respostaBusca.resultados.find((x) => x.ato_id === id);
  if (!r) return null;
  return {
    ato_id: r.ato_id,
    titulo: r.titulo,
    tipo: r.tipo,
    municipio: r.municipio,
    pagina_inicio: r.pagina_inicio,
    pagina_fim: r.pagina_inicio,
    texto: [r.titulo ?? "", r.snippet.map((t) => t.texto).join("")].join("\n\n"),
    campos: r.campos,
    edicao: { ...exemplos.atoDetalhe.edicao, data: r.data, url_pdf: r.url_pdf },
  };
}

// Consultas especiais para ver os estados no modo mock: "lento" demora 5 s (servidor
// acordando, R01.3) e "erro429" responde limite de taxa (R01.9).
export const handlers = [
  http.get(url("/search"), async ({ request }) => {
    const params = new URL(request.url).searchParams;
    const q = semAcento(params.get("q") ?? "");
    if (q.includes("erro429")) {
      return HttpResponse.json(
        { codigo: "limite_de_taxa", mensagem: "Muitas requisições." } satisfies Schemas["ErroAPI"],
        { status: 429, headers: { "Retry-After": "30" } },
      );
    }
    await latencia(q.includes("lento") ? 5_000 : 250);
    const resultados = filtrarExemplos(params);
    const debug = params.get("debug") === "true" ? exemplos.respostaBusca.debug : null;
    return HttpResponse.json({
      ...exemplos.respostaBusca,
      consulta: params.get("q") ?? "",
      modo: (params.get("modo") as Schemas["ModoBusca"] | null) ?? "hibrido",
      rerank_aplicado: false,
      resultados,
      debug,
    });
  }),
  http.get(url("/atos/:id"), async ({ params }) => {
    await latencia();
    const ato = atoDeExemplo(String(params.id));
    return ato
      ? HttpResponse.json(ato)
      : HttpResponse.json(exemplos.erroApi, { status: 404 });
  }),
  http.get(url("/municipios"), () => HttpResponse.json(exemplos.municipios)),
  http.get(url("/alertas/temas"), async () => {
    await latencia();
    return HttpResponse.json(exemplos.alertasTemas);
  }),
  http.get(url("/eval/summary"), async () => {
    await latencia();
    return HttpResponse.json(exemplos.resumoAvaliacao);
  }),
  http.get(url("/health"), () => HttpResponse.json(exemplos.saude)),
];
